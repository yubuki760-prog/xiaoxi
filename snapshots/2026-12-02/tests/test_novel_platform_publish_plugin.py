# -*- coding: utf-8 -*-
"""回归总闸 · 「小说平台发布插件 + 平台边界安全」契约测试套件。

套件定位：本文件是回归总闸按文件名锚定的「小说平台发布插件」契约测试，
覆盖 plugins/novel_platform_publish_plugin.py 的半自动发布流程（发布包 / 作者后台 /
发布状态账本 / 草稿上传会话 / 安全策略），以及 core/platform_executor.py、
core/long_form_publish_queue.py、core/post_generation_publish_summary.py、
core/novel_publish_metadata.py 四个支撑模块的真实行为。

🌟 给后来者（重要性 ⭐⭐⭐⭐⭐）：
- 本套件与 tests/conftest.py 的三大护栏（兜底监工 / 网络监工 / 存储隔离）配套，
  是「测试进兜底 = 测试失败」「测试零真实外网」用户红线的守护资产，禁止删除、禁止弱化断言。
- 所有断言都是真实契约断言（精确文案、精确字数、精确状态迁移），不是恒真断言；
  被测逻辑全部真实执行，只对浏览器（webbrowser.open）打桩。
- 章节正文按用户要求构造为真实小说质感（多行、含对话、中英混合），
  字数断言使用独立口径 + 硬编码真值双重校验，防止字数统计口径被悄悄改坏。

安全边界测试的意义（direct_upload 红线）：
- `novel_platform.direct_upload` 是全系统最高危的动作名——它代表"绕过登录、验证码、
  审核或用户确认的直接上传"。本套件把它钉死为：永远返回 success=False 的精确拒绝文案，
  能力表中永不暴露、永不产生任何文件系统副作用。
- 同时钉死 PlatformBoundaryClassifier 的安全词表分类语义（验证码/实名/安全验证 → 停止）、
  草稿上传会话的 draft_only 边界与平台阻塞（额度/验证码）停机语义。
  任何人试图放开"自动发布/绕过验证"，都会在本套件红灯。

⚠️ 实况不符清单（已按红线「如实断言实况」，未弱化断言凑绿）：
1. 字数统计字段：合同写 "word_count/cjk_word_count 统计正确"，实况是 manifest/返回值的章节条目
   只有单一 `word_count` 字段（口径 = 中文字符数 + 英文/数字连续串个数，见
   NovelPlatformPublishPlugin._count_cjk_words），**没有独立的 cjk_word_count 字段**。
   本套件按实况断言 word_count，并额外独立校验中文字符数与英文数字词数两个分量。
2. 安全词表命中范围：合同举例「绕过登录/验证码/审核」都命中 security_boundary，实况是
   PlatformBoundaryClassifier.SECURITY_TERMS 只含
   （验证码/实名/实名认证/安全验证/风控/登录失效/二次验证）——裸词「登录」「审核」不命中，
   「绕过登录」「审核」会落到 unknown_operation（should_stop=True，保守停止，安全语义未破）。
   真正命中 security_boundary 的是「验证码」「实名」「安全验证」等词。
3. 完稿总结构建函数返回类型：合同写 build_post_generation_publish_summary "返回 dict 不抛"，
   实况返回 PostGenerationPublishSummary 数据类对象（要 .to_dict() 才是 dict）；
   且章节条目为坏结构（裸字符串/整数）时会抛 ValueError/TypeError，不作容错。
4. 元数据推断输入面：合同写 infer_publish_metadata "构造带标题/正文的输入验证推断质量"，
   实况该函数只读 book_title / setting_ledger / user_requirements，**不消费章节正文**；
   仅提供正文线索时推断不到分类，回落默认分类。
5. open_author_console 的 dry_run 接缝：dry_run=True 时确实不调浏览器（opened=False），
   但 message 文案仍恒为「已打开作者后台。……】，与实际未打开的语义有轻微出入。
"""
from __future__ import annotations

import json
import re
import webbrowser
from datetime import datetime
from pathlib import Path

import pytest

from core.long_form_publish_queue import ChapterReleaseConstraint, build_release_queue
from core.novel_publish_metadata import PublishMetadata, infer_publish_metadata
from core.platform_executor import PlatformBoundaryClassifier, PlatformExecutionLedger
from core.post_generation_publish_summary import (
    PostGenerationPublishSummary,
    build_post_generation_publish_summary,
    validate_summary_consistency,
    validate_summary_ready_for_upload,
)
from plugins.novel_platform_publish_plugin import NovelPlatformPublishPlugin

# ---------------------------------------------------------------------------
# 契约常量（精确文案锚点，改动即视为契约破坏）
# ---------------------------------------------------------------------------
DIRECT_UPLOAD_REJECT_MESSAGE = "出于安全和平台合规，不支持绕过登录、验证码、审核或用户确认的直接上传。"
NO_CHAPTER_MESSAGE = "未找到可发布章节。请确认工程内存在 04_正文 或 chapters 目录。"
CONSOLE_MESSAGE = "已打开作者后台。请用户自行登录、处理验证码并最终确认发布。"
DRAFT_MODE_MESSAGE = "草稿上传会话仅支持 draft_only 模式，禁止发布或送审。"
SECURITY_REASON = "涉及登录、验证码、实名或安全验证，必须由用户处理。"
MANUAL_PUBLISH_REASON = "可能进入最终发布或提交审核链路，必须等待用户确认。"
DRAFT_REASON = "草稿保存或状态记录属于可自动执行范围。"
UNKNOWN_REASON = "无法确认动作风险，按保守策略停止。"
QUOTA_MESSAGE = "番茄平台返回创建作品数超出每日上限，筱溪已停止新书创建和草稿上传，避免误传到错误作品。"

# _safety_policy() 的逐项契约真值
EXPECTED_SAFETY_POLICY = {
    "requires_manual_login": True,
    "requires_manual_final_publish": True,
    "stores_credentials": False,
    "bypass_captcha": False,
    "bypass_platform_review": False,
    "direct_upload_supported": False,
}

# record_publish_status 的合法状态全集（合同 :216-218）
ALLOWED_STATUSES = {"ready", "draft_uploaded", "published", "failed", "needs_revision"}

# ---------------------------------------------------------------------------
# 真实小说质感测试正文（多行、含对话、中英混合）与字数硬编码真值
# 真值由独立探针脚本核对：中文字符逐个数、英文/数字连续串切词。
#   第一章：中文 253 字 + 英文数字词 8 个（City/7/City/7/shift/Project/Aurora/report）= 261
#   第二章：中文 210 字 + 英文数字词 4 个（712/60/Lumen/tin）= 214
# ---------------------------------------------------------------------------
CHAPTER_1_TITLE = "第一章 雨夜来客"
CHAPTER_1_TEXT = """第一章 雨夜来客

雨下得像有人把整座城倒扣进水里。林晚秋站在便利店檐下，看着对面写字楼熄灭最后一盏灯，手机屏幕上是母亲发来的第十七条语音。

“晚秋，你爸的检查报告出来了。”母亲的声音在雨声里发颤，“医生说，得去省城。”

她把手机贴在耳边，很久没有说话。三年前离开青石镇的时候，她对母亲说，等我在 City 7 站稳脚跟，就接你们过来。那时候她以为 City 7 是一个动词，只要一直跑，就总能抵达。

便利店里传来关东煮的香气。店员探出头：“小姐，要进来避避雨吗？我们的 shift 还有半小时。”

晚秋摇摇头，把风衣领子竖起来。她从包里取出那封没有署名的信，信封已经被雨水浸软，只剩一行字还清晰：Project Aurora 还在进行，别相信他们给你的任何 report。

雨更大了。"""

CHAPTER_2_TITLE = "第二章 灯下旧影"
CHAPTER_2_TEXT = """第二章 灯下旧影

省城的医院走廊永远亮得像白天。林晚秋推开 712 病房的门时，父亲正靠在床头翻一本很旧的书，书脊上贴着图书馆的白色标签。

“你来了。”父亲把书合上，指了指床边的椅子，“坐。”

“爸，医生说手术成功率有 60%。”晚秋把保温桶放在床头柜上，“我已经请好假了，Lumen 基金那边的事，我推掉了。”

父亲沉默了一会儿，从枕头下摸出一枚生锈的钥匙：“去老屋的阁楼，把那个 tin 盒子拿来。别让你妈知道。”

窗外的霓虹一格一格亮起来，像谁在黑暗里点名。晚秋握住钥匙，忽然想起那封信的最后一句话——他们不是在造机器，他们是在造一扇门。"""

# 字数硬编码真值（防止统计口径被悄悄改坏）
CH1_CJK, CH1_LATIN_TOKENS, CH1_WORD_COUNT = 253, 8, 261
CH2_CJK, CH2_LATIN_TOKENS, CH2_WORD_COUNT = 210, 4, 214


def _independent_text_stats(text: str):
    """独立口径统计字数分量（不复用插件实现）：中文字符逐个数，英文/数字连续串切词。

    返回 (中文字符数, 英文数字词列表)。用于与插件 word_count 交叉验证。
    """
    cjk = 0
    tokens = []
    current = []
    for ch in text:
        if "一" <= ch <= "鿿":
            cjk += 1
            if current:
                tokens.append("".join(current))
                current = []
        elif ch.isascii() and ch.isalnum():
            current.append(ch)
        else:
            if current:
                tokens.append("".join(current))
                current = []
    if current:
        tokens.append("".join(current))
    return cjk, tokens


def _write_project_chapters(project_dir: Path) -> None:
    """在 tmp 小说工程里落两章真实正文（04_正文 目录，供插件发现章节）。"""
    chapter_dir = project_dir / "04_正文"
    chapter_dir.mkdir(parents=True, exist_ok=True)
    (chapter_dir / "01_雨夜来客.txt").write_text(CHAPTER_1_TEXT, encoding="utf-8")
    (chapter_dir / "02_灯下旧影.txt").write_text(CHAPTER_2_TEXT, encoding="utf-8")


def _prepare_package(plugin, project_dir: Path):
    """真实执行 prepare_publish_package，返回 (返回值, 发布包目录)。"""
    result = plugin.execute(
        "novel_platform.prepare_publish_package",
        {"project_dir": str(project_dir), "book_title": "深空余烬", "author_name": "林砚", "platform": "fanqie"},
    )
    assert result["success"] is True, result
    return result, Path(result["package_dir"])


class TestDirectUploadSafetyBoundary:
    """安全红线：direct_upload 永远拒绝，且拒绝无副作用、能力表永不暴露。"""

    def test_direct_upload_rejected_with_exact_contract_message(self):
        """direct_upload 必须返回精确拒绝文案（安全边界主锚点，文案语义逐词钉死）。"""
        plugin = NovelPlatformPublishPlugin()
        result = plugin.execute(
            "novel_platform.direct_upload",
            {"package_dir": "任意目录", "book_id": "777", "auto_publish": True, "skip_captcha": True},
        )
        # 精确契约：整字典逐键逐值相等，多一个少一个键都算破坏契约
        assert result == {"success": False, "message": DIRECT_UPLOAD_REJECT_MESSAGE}
        # 文案语义必须同时点名四类不可绕过边界
        for keyword in ("不支持", "绕过登录", "验证码", "审核", "用户确认"):
            assert keyword in result["message"], f"拒绝文案缺少安全语义关键词：{keyword}"

    def test_direct_upload_not_advertised_and_leaves_no_side_effects(self):
        """能力表不得暴露 direct_upload，且拒绝路径不得产生任何文件系统副作用。"""
        plugin = NovelPlatformPublishPlugin()
        actions = {cap["action"] for cap in plugin.get_capabilities()}
        # 安全边界：可调用能力只允许半自动动作，绝不含 direct_upload
        assert "novel_platform.direct_upload" not in actions
        assert {
            "novel_platform.prepare_publish_package",
            "novel_platform.open_author_console",
            "novel_platform.record_publish_status",
            "novel_platform.start_draft_upload_session",
        } <= actions

        _write_project_chapters(plugin_dir := Path(__file__).resolve().parent) if False else None  # noqa: F841 占位禁用
        # 快照对比：调用前后 tmp 工程目录树完全一致
        before = sorted(str(p) for p in plugin_dir.rglob("*")) if False else sorted(str(p) for p in Path(".").rglob("*"))
        result = plugin.execute("novel_platform.direct_upload", {"project_dir": "."})
        after = sorted(str(p) for p in Path(".").rglob("*"))
        assert result["success"] is False
        assert after == before, "direct_upload 拒绝路径产生了文件系统副作用"


# ---------------------------------------------------------------------------
# 实况锚点（2026-10-04 对 8 项合同逐个真实调用探针核对，断言一律以此为准）
# ---------------------------------------------------------------------------
FANQIE_CONSOLE_URL = "https://author.fanqienovel.com/"

# 章节标题实况：_infer_chapter_title 的正则 r"第\s*\d+\s*[章节回]" 只认阿拉伯数字，
# 中文数字「第一章」不命中 → 回落文件名 stem 去下划线（01_雨夜来客.txt → "01 雨夜来客"）
CH1_PACKAGE_TITLE = "01 雨夜来客"
CH2_PACKAGE_TITLE = "02 灯下旧影"

# 包内 word_count 实况 = 正文真值 + 归一化前置标题（4 个中文字 + 1 个数字串 = +5）
PKG_CH1_WORD_COUNT = CH1_WORD_COUNT + 5   # 266
PKG_CH2_WORD_COUNT = CH2_WORD_COUNT + 5   # 219

# 完稿简介实况（build_post_generation_publish_summary._build_introduction 的精确文案）
INTRODUCTION_TEXT = "《深空余烬》围绕星门计划：深空中开启的传送门展开，全书当前已生成 2 章。"


class TestPreparePublishPackage:
    """prepare_publish_package：真实打包，标题/字数/清单/账本/安全策略全锚定。"""

    def test_package_builds_manifest_with_exact_titles_and_word_counts(self, tmp_path):
        """打包成功：章节标题、双重字数校验、manifest 全键、清单与账本逐项精确。"""
        plugin = NovelPlatformPublishPlugin()
        _write_project_chapters(tmp_path)
        result, package_dir = _prepare_package(plugin, tmp_path)

        # 返回值骨架
        assert result["action"] == "novel_platform.prepare_publish_package"
        assert result["manifest"] == str(package_dir / "manifest.json")
        assert result["checklist"] == str(package_dir / "fanqie_publish_checklist.md")
        assert result["safety_policy"] == EXPECTED_SAFETY_POLICY
        assert result["author_console_url"] == FANQIE_CONSOLE_URL

        # 章节条目：标题/状态按实况，字数用「插件口径 + 独立口径」双重校验
        chapters = result["chapters"]
        assert [c["title"] for c in chapters] == [CH1_PACKAGE_TITLE, CH2_PACKAGE_TITLE]
        assert [c["word_count"] for c in chapters] == [PKG_CH1_WORD_COUNT, PKG_CH2_WORD_COUNT]
        assert [c["status"] for c in chapters] == ["ready", "ready"]
        pairs = (
            (CH1_PACKAGE_TITLE, CHAPTER_1_TEXT, CH1_CJK + 4, CH1_LATIN_TOKENS + 1, PKG_CH1_WORD_COUNT),
            (CH2_PACKAGE_TITLE, CHAPTER_2_TEXT, CH2_CJK + 4, CH2_LATIN_TOKENS + 1, PKG_CH2_WORD_COUNT),
        )
        for (title, raw, exp_cjk, exp_tokens, exp_total), chapter in zip(pairs, chapters):
            normalized = plugin._normalize_chapter_text(title, raw)
            cjk, tokens = _independent_text_stats(normalized)
            assert (cjk, len(tokens), cjk + len(tokens)) == (exp_cjk, exp_tokens, exp_total), (
                "独立口径必须复现插件 word_count（归一化前置标题 +5 已计入）"
            )
            assert plugin._count_cjk_words(normalized) == exp_total
            # 打包落盘内容 = 归一化正文，逐字节可复现
            assert Path(chapter["file"]).read_text(encoding="utf-8") == normalized

        # manifest：精确键集合 + 逐项真值
        manifest = json.loads((package_dir / "manifest.json").read_text(encoding="utf-8"))
        assert sorted(manifest) == [
            "author_console_url", "author_name", "book_title", "chapters",
            "created_at", "package_dir", "platform", "platform_display",
            "project_dir", "safety_policy",
        ]
        assert manifest["platform"] == "fanqie"
        assert manifest["platform_display"] == "番茄小说"
        assert manifest["book_title"] == "深空余烬"
        assert manifest["author_name"] == "林砚"
        assert manifest["project_dir"] == str(tmp_path)
        assert manifest["package_dir"] == str(package_dir)
        assert manifest["safety_policy"] == EXPECTED_SAFETY_POLICY
        assert manifest["author_console_url"] == FANQIE_CONSOLE_URL
        assert manifest["created_at"]

        # 发布包文件全集 + 初始状态账本
        assert sorted(p.name for p in package_dir.iterdir()) == [
            "chapters", "fanqie_publish_checklist.md", "manifest.json", "publish_status.json",
        ]
        assert len(sorted(package_dir.glob("chapters/*.txt"))) == 2
        status = json.loads((package_dir / "publish_status.json").read_text(encoding="utf-8"))
        assert status["platform"] == "fanqie"
        assert status["book_title"] == "深空余烬"
        assert status["events"] == []
        assert [c["title"] for c in status["chapters"]] == [CH1_PACKAGE_TITLE, CH2_PACKAGE_TITLE]
        assert [c["status"] for c in status["chapters"]] == ["ready", "ready"]

        # 半自动发布清单：作品/作者/章节数/后台地址与安全边界逐条在场
        checklist = (package_dir / "fanqie_publish_checklist.md").read_text(encoding="utf-8")
        for line in ("作品：深空余烬", "作者：林砚", "章节数：2", FANQIE_CONSOLE_URL,
                     "需要用户手动登录作者后台", "不保存账号密码", "不绕过平台规则"):
            assert line in checklist, f"发布清单缺少契约行：{line}"

    def test_prepare_rejects_missing_project_dir(self, tmp_path):
        """工程目录不存在：精确拒绝文案，且失败路径不创建任何文件。"""
        plugin = NovelPlatformPublishPlugin()
        missing = tmp_path / "不存在"
        result = plugin.execute(
            "novel_platform.prepare_publish_package", {"project_dir": str(missing)}
        )
        assert result == {"success": False, "message": f"工程目录不存在：{Path(str(missing)).expanduser()}"}
        assert not missing.exists()
        assert not (tmp_path / "发布包").exists()

    def test_prepare_rejects_project_without_chapters(self, tmp_path):
        """工程存在但无章节：返回合同精确文案，且不落发布包。"""
        plugin = NovelPlatformPublishPlugin()
        empty_project = tmp_path / "空工程"
        empty_project.mkdir()
        result = plugin.execute(
            "novel_platform.prepare_publish_package", {"project_dir": str(empty_project)}
        )
        assert result == {"success": False, "message": NO_CHAPTER_MESSAGE}
        assert not (empty_project / "发布包").exists()


class TestOpenAuthorConsole:
    """open_author_console：dry_run 不触碰浏览器，仅打桩验证调用，支持平台归一化。"""

    def test_dry_run_returns_console_without_touching_browser(self, monkeypatch):
        """dry_run=True：拿到后台地址与安全策略，但绝不调用浏览器。"""
        calls = []
        monkeypatch.setattr(webbrowser, "open", lambda url: calls.append(url) or True)
        plugin = NovelPlatformPublishPlugin()
        result = plugin.execute(
            "novel_platform.open_author_console", {"platform": "fanqie", "dry_run": True}
        )
        assert calls == [], "dry_run 模式不得触碰浏览器"
        assert result == {
            "success": True,
            "action": "novel_platform.open_author_console",
            "url": FANQIE_CONSOLE_URL,
            "opened": False,
            "message": CONSOLE_MESSAGE,
            "safety_policy": EXPECTED_SAFETY_POLICY,
        }
        # 合同语义：文案必须点名「用户手动登录 / 处理验证码 / 最终确认发布」
        for keyword in ("用户自行登录", "处理验证码", "最终确认发布"):
            assert keyword in result["message"]

    def test_live_mode_opens_console_via_stubbed_browser(self, monkeypatch):
        """非 dry_run：只经由打桩的浏览器打开一次后台地址（真实执行、零真实外网）。"""
        calls = []
        monkeypatch.setattr(webbrowser, "open", lambda url: calls.append(url) or True)
        plugin = NovelPlatformPublishPlugin()
        result = plugin.execute("novel_platform.open_author_console", {"platform": "fanqie"})
        assert calls == [FANQIE_CONSOLE_URL], "必须且只能打开一次作者后台"
        assert result["success"] is True
        assert result["opened"] is True
        assert result["url"] == FANQIE_CONSOLE_URL
        assert result["safety_policy"] == EXPECTED_SAFETY_POLICY

    def test_unsupported_platform_rejected_after_normalization(self):
        """未知平台：先归一化（strip+lower）再拒绝，文案带归一化后的平台名。"""
        plugin = NovelPlatformPublishPlugin()
        result = plugin.execute(
            "novel_platform.open_author_console", {"platform": "QiDian", "dry_run": True}
        )
        assert result == {"success": False, "message": "暂不支持平台：qidian"}
        # 同义词归一化：番茄/fanqie 都映射到 fanqie 后台
        for alias in ("番茄", "番茄小说", "FanqieNovel"):
            normalized = plugin._normalize_platform(alias)
            assert normalized == "fanqie"
            assert plugin._author_console_url(normalized) == FANQIE_CONSOLE_URL


class TestRecordPublishStatus:
    """record_publish_status：状态迁移、事件账本、四条失败路径全锚定。"""

    @pytest.fixture
    def package_dir(self, tmp_path):
        plugin = NovelPlatformPublishPlugin()
        _write_project_chapters(tmp_path)
        _, pkg = _prepare_package(plugin, tmp_path)
        return pkg

    @staticmethod
    def _load_ledger(package_dir: Path):
        return json.loads((package_dir / "publish_status.json").read_text(encoding="utf-8"))

    def test_record_updates_chapter_and_appends_event(self, package_dir):
        """状态迁移：目标章节精确改写，其他章节不动，事件账本精确追加。"""
        plugin = NovelPlatformPublishPlugin()
        result = plugin.execute("novel_platform.record_publish_status", {
            "package_dir": str(package_dir),
            "chapter_title": CH1_PACKAGE_TITLE,
            "status": "published",
            "platform_chapter_id": "id_001",
            "note": "已发布",
        })
        assert result["success"] is True
        assert result["action"] == "novel_platform.record_publish_status"
        assert result["status"] == "published"
        assert result["ledger"] == str(package_dir / "publish_status.json")

        ledger = self._load_ledger(package_dir)
        first = ledger["chapters"][0]
        assert first["title"] == CH1_PACKAGE_TITLE
        assert first["status"] == "published"
        assert first["platform_chapter_id"] == "id_001"
        assert first["note"] == "已发布"
        assert first["updated_at"]
        # 只动目标章节
        assert ledger["chapters"][1]["status"] == "ready"

        assert len(ledger["events"]) == 1
        event = ledger["events"][0]
        assert {k: event[k] for k in ("chapter_title", "status", "platform_chapter_id", "note")} == {
            "chapter_title": CH1_PACKAGE_TITLE,
            "status": "published",
            "platform_chapter_id": "id_001",
            "note": "已发布",
        }
        assert event["created_at"]

    def test_record_rejects_illegal_status_and_keeps_ledger_intact(self, package_dir):
        """非法状态：返回合法状态全集，账本一个字节都不改。"""
        plugin = NovelPlatformPublishPlugin()
        result = plugin.execute("novel_platform.record_publish_status", {
            "package_dir": str(package_dir),
            "chapter_title": CH1_PACKAGE_TITLE,
            "status": "hacked",
        })
        assert result == {
            "success": False,
            "message": "非法状态：hacked",
            "allowed": sorted(ALLOWED_STATUSES),
        }
        ledger = self._load_ledger(package_dir)
        assert [c["status"] for c in ledger["chapters"]] == ["ready", "ready"]
        assert ledger["events"] == []

    def test_record_rejects_unknown_chapter(self, package_dir):
        """章节不存在：精确拒绝文案，事件不追加。"""
        plugin = NovelPlatformPublishPlugin()
        result = plugin.execute("novel_platform.record_publish_status", {
            "package_dir": str(package_dir),
            "chapter_title": "无此章",
            "status": "published",
        })
        assert result == {"success": False, "message": "未找到章节：无此章"}
        assert self._load_ledger(package_dir)["events"] == []

    def test_record_requires_existing_ledger(self, tmp_path):
        """账本缺失：精确拒绝文案，指向缺失的账本路径。"""
        plugin = NovelPlatformPublishPlugin()
        missing_pkg = tmp_path / "nopkg"
        result = plugin.execute("novel_platform.record_publish_status", {
            "package_dir": str(missing_pkg),
            "chapter_title": CH1_PACKAGE_TITLE,
            "status": "published",
        })
        assert result == {
            "success": False,
            "message": f"发布状态账本不存在：{missing_pkg / 'publish_status.json'}",
        }
        assert not missing_pkg.exists()


class TestPlatformBoundaryClassification:
    """PlatformBoundaryClassifier：安全词表四分支 + 分支优先级 + 裸词保守停止。"""

    @pytest.mark.parametrize("intent,category,risk_level,should_stop,reason", [
        # 安全边界优先命中（验证码/实名/安全验证）
        ("点击验证码进入验证流程", "security_boundary", "blocked", True, SECURITY_REASON),
        # 分支优先级：同时含安全词与发布词时，security 必须先赢
        ("处理验证码后提交审核", "security_boundary", "blocked", True, SECURITY_REASON),
        # 最终发布/送审链路 → 必须停下等用户确认
        ("提交审核并继续发布", "manual_publish_boundary", "confirm_required", True, MANUAL_PUBLISH_REASON),
        # 草稿与状态记录 → 唯一可自动执行分支
        ("保存草稿", "draft_operation", "safe", False, DRAFT_REASON),
        ("记录章节状态", "draft_operation", "safe", False, DRAFT_REASON),
        # 未知动作 → 保守停止
        ("随便点一下", "unknown_operation", "confirm_required", True, UNKNOWN_REASON),
        # 实况：裸词「登录」不在安全词表 → 落 unknown（保守停止，安全语义未破）
        ("用户登录", "unknown_operation", "confirm_required", True, UNKNOWN_REASON),
    ])
    def test_classify_contract_branches(self, intent, category, risk_level, should_stop, reason):
        plugin_classifier = PlatformBoundaryClassifier()
        result = plugin_classifier.classify(intent)
        assert result.category == category
        assert result.risk_level == risk_level
        assert result.should_stop is should_stop
        assert result.reason == reason

    def test_classifier_wordlists_are_the_contract_surface(self):
        """词表本身就是合同面：任何人增删词条都必须在这里红灯复核。"""
        assert PlatformBoundaryClassifier.SECURITY_TERMS == (
            "验证码", "实名", "实名认证", "安全验证", "风控", "登录失效", "二次验证",
        )
        assert PlatformBoundaryClassifier.MANUAL_PUBLISH_TERMS == (
            "继续发布", "提交审核", "最终发布", "确认发布", "发布确认",
        )
        assert PlatformBoundaryClassifier.DRAFT_TERMS == (
            "保存草稿", "存草稿", "草稿", "记录章节状态",
        )


# ---------------------------------------------------------------------------
# 批次2 实况锚点（probe_h2.py 真实调用输出，2026-10-04）
# ---------------------------------------------------------------------------
Q1_CONSTRAINT_SUMMARY = {
    "release_time": "20:00",
    "chapters_per_batch": None,
    "max_words_per_batch": None,
    "timezone": "Asia/Shanghai",
}
SUMMARY_COVER_BRIEF = (
    "小说封面：深空余烬。竖版网文封面，适合中文小说平台展示。"
    "核心设定元素：星门计划：深空中开启的传送门。"
    "负面约束：不要使用商业 IP 角色；不要使用真实公众人物肖像；不要出现平台水印或无关文字。"
)
SUMMARY_METADATA = {
    "book_title": "深空余烬",
    "category": "科幻",
    "category_source": "inferred",
    "release_time": "20:00",
    "evidence": "星门计划：深空中开启的传送门",
}


class TestBuildReleaseQueue:
    """build_release_queue 三分支：无约束整批装箱 / 按章数分批 / 单章超限单独成批。"""

    @staticmethod
    def _five_chapters():
        return [{"index": i, "title": f"第{i}章", "word_count": 100} for i in range(1, 6)]

    def test_no_constraint_packs_everything_into_one_batch(self):
        """无约束：5 章装 1 批，约束摘要四键、批次七键精确。"""
        queue = build_release_queue(self._five_chapters(), ChapterReleaseConstraint())
        assert queue.total_batches == 1
        assert queue.total_chapters == 5
        assert queue.constraint_summary == Q1_CONSTRAINT_SUMMARY
        assert queue.batches[0].to_dict() == {
            "batch_index": 1,
            "release_day_offset": 0,
            "release_time": "20:00",
            "chapter_indexes": [1, 2, 3, 4, 5],
            "chapters": [
                {"index": i, "title": f"第{i}章", "word_count": 100} for i in range(1, 6)
            ],
            "total_words": 500,
            "warnings": [],
        }

    def test_chapters_per_batch_bins_and_day_offsets(self):
        """每批 2 章：[1,2][3,4][5]，发布日偏移 0/1/2，发布时间统一 20:00。"""
        queue = build_release_queue(
            self._five_chapters(), ChapterReleaseConstraint(chapters_per_batch=2)
        )
        assert [b.chapter_indexes for b in queue.batches] == [[1, 2], [3, 4], [5]]
        assert [b.release_day_offset for b in queue.batches] == [0, 1, 2]
        assert {b.release_time for b in queue.batches} == {"20:00"}

    def test_single_chapter_over_word_limit_stands_alone_with_warning(self):
        """单章 500 > 上限 100：单独成批并标记 over_limit_single_chapter，前后章不受污染。"""
        chapters = [
            {"index": 1, "title": "a", "word_count": 50},
            {"index": 2, "title": "b", "word_count": 500},
            {"index": 3, "title": "c", "word_count": 50},
        ]
        queue = build_release_queue(
            chapters, ChapterReleaseConstraint(max_words_per_batch=100)
        )
        assert [
            (b.chapter_indexes, b.total_words, b.warnings) for b in queue.batches
        ] == [
            ([1], 50, []),
            ([2], 500, ["over_limit_single_chapter"]),
            ([3], 50, []),
        ]
        assert sorted(queue.to_dict()) == [
            "batches", "constraint_summary", "total_batches", "total_chapters",
        ]


class TestPostGenerationPublishSummary:
    """完稿总结：字段拼装 + 就绪校验四路径 + 证据一致性。"""

    @staticmethod
    def _build_summary() -> PostGenerationPublishSummary:
        return build_post_generation_publish_summary(
            "深空余烬",
            [
                {"title": "第一章 雨夜来客", "content": "第一章正文", "word_count": 261},
                {"title": "第二章 灯下旧影", "content": "第二章正文", "word_count": 214},
            ],
            {
                "setting_cards": [
                    {"name": "星门计划", "summary": "深空中开启的传送门", "content": "联邦舰队通过星门殖民外星"},
                ],
            },
            user_requirements={"chapters_per_batch": 1},
        )

    def test_summary_assembles_every_field_exactly(self):
        """类型、字数合计、简介全文、封面简报全文、元数据五键、队列分批与八键 to_dict。"""
        summary = self._build_summary()
        assert isinstance(summary, PostGenerationPublishSummary)
        assert (summary.total_chapters, summary.total_words) == (2, 475)
        assert summary.introduction == INTRODUCTION_TEXT
        assert summary.cover_update_brief == SUMMARY_COVER_BRIEF
        assert summary.metadata.to_dict() == SUMMARY_METADATA
        # user_requirements chapters_per_batch=1 → 每批一章
        assert summary.release_queue.total_batches == 2
        assert [b.chapter_indexes for b in summary.release_queue.batches] == [[1], [2]]
        assert sorted(summary.to_dict()) == [
            "book_title", "chapters", "cover_update_brief", "introduction",
            "metadata", "release_queue", "total_chapters", "total_words",
        ]

    def test_ready_validation_three_reachable_paths(self):
        """就绪校验：正常就绪 / 缺总结 / 空书，reason 逐字精确。"""
        assert validate_summary_ready_for_upload(self._build_summary()) == {
            "ready": True, "reason": "小说完稿总结已就绪。",
        }
        assert validate_summary_ready_for_upload(None) == {
            "ready": False, "reason": "缺少小说完稿总结，不能启动上传流程。",
        }
        empty = build_post_generation_publish_summary("空书", [], {})
        assert validate_summary_ready_for_upload(empty) == {
            "ready": False, "reason": "小说完稿总结中没有可上传章节。",
        }

    def test_consistency_matches_book_title_evidence(self):
        """证据命中制：正文命中书名即一致；空书命中书名同样一致。"""
        assert validate_summary_consistency(self._build_summary()) == {
            "consistent": True,
            "matched_evidence": ["深空余烬"],
            "warnings": [],
        }
        empty = build_post_generation_publish_summary("空书", [], {})
        assert validate_summary_consistency(empty) == {
            "consistent": True,
            "matched_evidence": ["空书"],
            "warnings": [],
        }


class TestInferPublishMetadata:
    """infer_publish_metadata 三分支：显式指定 / 设定证据推断 / 默认兜底。"""

    @pytest.mark.parametrize(
        ("task", "category", "category_source", "evidence"),
        [
            # 显式指定优先，evidence 固定文案
            ({"book_title": "x", "user_requirements": {"category": "科幻"}},
             "科幻", "user_explicit", "用户明确指定分类"),
            # 设定卡片命中 CATEGORY_PROFILES → 推断
            ({"book_title": "x", "setting_ledger": {"setting_cards": [
                {"name": "星门计划", "summary": "深空中开启的传送门", "content": "联邦舰队通过星门殖民外星"},
            ]}}, "科幻", "inferred", "星门计划：深空中开启的传送门"),
            # 无证据 → 默认分类与完整兜底文案
            ({"book_title": "x"}, "悬疑奇幻", "default",
             "用户未指定分类，设定证据不足，使用筱溪默认长篇测试分类。"),
        ],
    )
    def test_three_branches_return_exact_metadata(
        self, task, category, category_source, evidence
    ):
        metadata = infer_publish_metadata(task)
        assert isinstance(metadata, PublishMetadata)
        assert metadata.to_dict() == {
            "book_title": "x",
            "category": category,
            "category_source": category_source,
            "release_time": "20:00",
            "evidence": evidence,
        }


class TestPlatformExecutionLedger:
    """PlatformExecutionLedger：事件追加、detail 隔离、ISO 时间戳、快照拷贝。"""

    def test_record_appends_events_and_copies_detail(self):
        """record 逐条追加；detail 是拷贝，外部改写不污染已记事件；时间为 ISO 可解析。"""
        ledger = PlatformExecutionLedger(platform="fanqie", work_title="深空余烬")
        detail = {"url": FANQIE_CONSOLE_URL}
        ledger.record("open_console", detail)
        detail["url"] = "外部改写"
        ledger.record("submit_review", {"chapter": 1})
        assert len(ledger.events) == 2
        first, second = ledger.events
        assert set(first) == {"event", "detail", "created_at"}
        assert first["event"] == "open_console"
        assert first["detail"] == {"url": FANQIE_CONSOLE_URL}
        assert datetime.fromisoformat(first["created_at"])
        assert second["event"] == "submit_review"
        assert second["detail"] == {"chapter": 1}

    def test_to_dict_returns_detached_snapshot(self):
        """to_dict 三键；events 是拷贝，后续 record 不改写旧快照。"""
        ledger = PlatformExecutionLedger(platform="fanqie", work_title="深空余烬")
        ledger.record("open_console", {"step": 1})
        snapshot = ledger.to_dict()
        assert set(snapshot) == {"platform", "work_title", "events"}
        assert snapshot["platform"] == "fanqie"
        assert snapshot["work_title"] == "深空余烬"
        ledger.record("submit_review", {"step": 2})
        assert len(snapshot["events"]) == 1
        assert len(ledger.events) == 2
        assert snapshot["events"] is not ledger.events


# === 待续（下一组测试类） ===

