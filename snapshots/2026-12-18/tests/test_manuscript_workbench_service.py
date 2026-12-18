"""书稿工坊批1：core.manuscript_workbench_service 纯逻辑服务层回归。

覆盖（设计_书稿工坊_阅读编辑窗口_20261218.md 第 4/5/9 节验收）：
- 列作品 / 列目录树（含白名单逃逸拒绝）/ 读文件分类路由
- 章节正文保存走 ChapterStateStore 三段式且 accepted_by="user"（source_status=accepted_user）
- 保存成功后挂载 projection_impact 派生失效清单（落账 state.derived_invalidations）
- 大纲/笔记/设定版本历史：写前快照、只增不改、列表、恢复
- CAS/租约冲突结构化透传（LeaseHeldError / ExternalModificationError）
- 04_正文镜像与 .json 结构化文件只读拒绝写
- rebuild_mirror 调 store.install_projections
- 03_设定写后 SettingSyncAdapter 同步钩子被调用

全部用临时目录构造 ProjectLayout 工程，不依赖真实 LLM。
"""

from __future__ import annotations

import json
from pathlib import Path

from core import manuscript_workbench_service as mws
from core.chapter_lifecycle import content_sha256
from core.chapter_state_store import (
    ChapterStateStore,
    ExternalModificationError,
    LeaseHeldError,
)
from core.manuscript_workbench_service import ManuscriptWorkbenchService
from core.project_layout import ProjectLayout

CHAPTER_REL = "02_章节/第001章/正文.md"
OUTLINE_REL = "01_大纲/章纲总表.md"
SETTING_REL = "03_设定/势力设定.md"
NOTES_REL = "05_笔记/灵感笔记.md"
MIRROR_REL = "04_正文/第001章.md"


class FakeSettingSync:
    """记录 SettingSyncAdapter 调用的假实现（验证保存路径强制调用同步链）。"""

    def __init__(self) -> None:
        self.calls: list[tuple[str, str, str]] = []

    def after_save(self, project_path: Path, rel_path: str, content: str) -> dict:
        self.calls.append((str(project_path), rel_path, content))
        return {"version_tracked": True, "identity_synced": True, "warnings": []}


class FakeCacheInvalidator:
    """记录上下文缓存失效钩子调用的假实现。"""

    def __init__(self) -> None:
        self.calls: list[str] = []

    def __call__(self, project_path: Path, rel_path: str) -> dict:
        self.calls.append(rel_path)
        return {"cleared": 1}


def _make_service() -> ManuscriptWorkbenchService:
    return ManuscriptWorkbenchService(
        setting_sync_adapter=FakeSettingSync(),
        context_cache_invalidator=FakeCacheInvalidator(),
    )


def _make_project(root: Path) -> Path:
    """构造标准工程目录（含第 001 章正文/镜像/大纲/设定/笔记存量文件）。"""
    project = root / "作品甲"
    layout = ProjectLayout(str(project))
    layout.ensure_full_tree()
    layout.ensure_chapter_workspace(1)
    Path(layout.chapter_text_path(1)).write_text("旧正文第一版", encoding="utf-8")
    Path(layout.outline_dir, "章纲总表.md").write_text("旧大纲", encoding="utf-8")
    Path(layout.setting_dir, "势力设定.md").write_text("旧设定", encoding="utf-8")
    Path(layout.notes_dir, "灵感笔记.md").write_text("旧笔记", encoding="utf-8")
    Path(layout.manuscript_dir, "第001章.md").write_text("旧镜像", encoding="utf-8")
    return project


def test_list_workbooks_复用作品注册表(tmp_path):
    """列作品必须复用 writing_project_service.list_projects 的注册表。"""
    projects_root = tmp_path / "projects"
    project = _make_project(projects_root)
    (project / "system" / "project_state.json").write_text(
        json.dumps({"title": "作品甲"}), encoding="utf-8",
    )
    (projects_root / "不是作品.txt").write_text("垃圾文件", encoding="utf-8")

    svc = ManuscriptWorkbenchService(projects_root=projects_root)
    workbooks = svc.list_workbooks()

    assert isinstance(workbooks, list) and len(workbooks) == 1
    assert workbooks[0]["name"] == "作品甲"
    assert Path(workbooks[0]["path"]).resolve() == project.resolve()


def test_build_tree_目录树与白名单逃逸拒绝(tmp_path):
    """目录树按 ProjectLayout 白名单展开；任何逃逸路径一律结构化拒绝。"""
    project = _make_project(tmp_path)
    svc = _make_service()

    result = svc.build_tree(project)
    assert result["ok"] is True
    top_names = {node["name"]: node for node in result["nodes"]}
    # 六个业务目录必须在树内且分类正确
    assert {"01_大纲", "02_章节", "03_设定", "04_正文", "05_笔记", "06_导出"} <= set(top_names)
    assert top_names["04_正文"]["readonly"] is True
    assert top_names["system"]["readonly"] is True
    chapters_node = top_names["02_章节"]
    chapter_file = None
    for ch in chapters_node["children"]:
        if ch["name"] != "第001章":
            continue
        for item in ch["children"]:
            if item["name"] == "正文.md":
                chapter_file = item
    assert chapter_file is not None
    assert chapter_file["category"] == "chapter_body"
    assert chapter_file["readonly"] is False

    # 逃逸/绝对路径/白名单外路径必须拒绝（不抛裸异常）
    for bad in ("../外逃.md", "02_章节/../../外逃.md", str(tmp_path / "外逃.md"), "外挂目录/x.md", "02_章节/../../../etc/passwd"):
        assert svc.build_tree(project, bad)["error"] == "path_rejected"
        assert svc.read_file(project, bad)["error"] == "path_rejected"
        assert svc.save_file(project, bad, "x", base_hash="")["error"] == "path_rejected"


def test_read_file_分类路由(tmp_path):
    """读文件按 5 类分类路由：章节正文/章节附属/大纲/设定/笔记/只读/json 预览。"""
    project = _make_project(tmp_path)
    (Path(project, "02_章节/第001章/meta.md")).write_text("章meta", encoding="utf-8")
    (Path(project, "01_大纲/master_outline.json")).write_text(
        json.dumps({"chapters": 3}), encoding="utf-8",
    )
    svc = _make_service()

    chapter = svc.read_file(project, CHAPTER_REL)
    assert chapter["category"] == "chapter_body"
    assert chapter["readonly"] is False
    assert chapter["content"] == "旧正文第一版"
    assert chapter["base_hash"] == content_sha256("旧正文第一版")

    assert svc.read_file(project, "02_章节/第001章/meta.md")["category"] == "chapter_meta"
    assert svc.read_file(project, OUTLINE_REL)["category"] == "outline"
    assert svc.read_file(project, SETTING_REL)["category"] == "setting"
    assert svc.read_file(project, NOTES_REL)["category"] == "notes"

    mirror = svc.read_file(project, MIRROR_REL)
    assert mirror["category"] == "readonly"
    assert mirror["readonly"] is True

    json_entry = svc.read_file(project, "01_大纲/master_outline.json")
    assert json_entry["category"] == "json_preview"
    assert json_entry["readonly"] is True
    assert json_entry["json"] == {"chapters": 3}

    # 打开章节时 load_checked 登记 legacy 基线：首次 version>=1，保存后 version 严格递增
    first_version = chapter["expected_version"]
    assert first_version >= 1


def test_章节保存走三段式且用户接受(tmp_path):
    """章节正文保存必须走 start_run→write_candidate→commit_candidate(accepted_by="user")。"""
    project = _make_project(tmp_path)
    svc = _make_service()
    opened = svc.read_file(project, CHAPTER_REL)

    res = svc.save_file(
        project, CHAPTER_REL, "手工修订后的正文",
        base_hash=opened["base_hash"], expected_version=opened["expected_version"],
    )

    assert res["ok"] is True
    store = ChapterStateStore(project)
    state = store.load(1)
    # accepted_by="user" 的可观测效果：来源轴 accepted_user + 历史记录 actor=user
    assert state.source_status == "accepted_user"
    assert any(h.get("actor") == "user" and h.get("to") == "accepted_user" for h in state.history)
    assert state.accepted_hash == content_sha256("手工修订后的正文")
    assert state.quality_status == "needs_review"
    assert res["accepted_hash"] == content_sha256("手工修订后的正文")

    # 正文与 04 镜像同步落盘（install_projections）
    assert Path(project, "02_章节/第001章/正文.md").read_text(encoding="utf-8") == "手工修订后的正文"
    assert Path(project, "04_正文/第001章.md").read_text(encoding="utf-8") == "手工修订后的正文"

    # expected_version 严格比对：陈旧版本 → 结构化 version_mismatch 冲突
    stale = svc.save_file(
        project, CHAPTER_REL, "陈旧版本草稿",
        base_hash=content_sha256("手工修订后的正文"), expected_version=opened["expected_version"],
    )
    assert stale["ok"] is False
    assert stale["conflict"]["kind"] == "version_mismatch"
    assert stale["conflict"]["suggestions"] == ["reload", "overwrite", "discard"]


def test_章节保存挂载派生失效清单(tmp_path):
    """保存成功必须落账派生失效清单：state.derived_invalidations + 返回 derived_impact 提示。"""
    project = _make_project(tmp_path)
    svc = _make_service()
    opened = svc.read_file(project, CHAPTER_REL)

    res = svc.save_file(
        project, CHAPTER_REL, "触发派生失效的正文",
        base_hash=opened["base_hash"], expected_version=opened["expected_version"],
    )

    assert res["ok"] is True
    # ① 提示：仿 prose_revision_core 把 projection_impact 7 类清单挂进保存结果
    items = res["derived_impact"]["items"]
    assert {item["target"] for item in items} == set(mws.PROJECTION_IMPACT_TARGETS)
    assert len(items) == 7
    for item in items:
        assert item["required_action"], "派生清单必须带重建动作提示"
        assert item["status_after_adopt"] == "pending"

    # ② 落账（不是只提示）：state.derived_invalidations 必须挂上派生失效目标且全部 pending
    state = ChapterStateStore(project).load(1)
    mounted = state.derived_invalidations
    assert isinstance(mounted, list) and len(mounted) == 7
    assert {entry["target"] for entry in mounted} == set(mws.PROJECTION_IMPACT_TARGETS)
    for entry in mounted:
        assert entry["status"] == "pending"


def test_大纲版本历史与上下文缓存失效钩子(tmp_path):
    """01_大纲：写前旧版入大纲版本历史（只增）、写后触发上下文缓存失效钩子，支持列表/恢复。"""
    project = _make_project(tmp_path)
    svc = _make_service()
    first = svc.read_file(project, OUTLINE_REL)

    save1 = svc.save_file(project, OUTLINE_REL, "新大纲v2", base_hash=first["base_hash"])
    assert save1["ok"] is True
    assert OUTLINE_REL in svc.context_cache_invalidator.calls

    versions = svc.list_versions(project, OUTLINE_REL)
    assert versions["ok"] is True
    assert len(versions["versions"]) == 1
    assert versions["versions"][0]["content_hash"] == content_sha256("旧大纲")

    save2 = svc.save_file(project, OUTLINE_REL, "新大纲v3", base_hash=content_sha256("新大纲v2"))
    assert save2["ok"] is True
    versions2 = svc.list_versions(project, OUTLINE_REL)
    assert {v["content_hash"] for v in versions2["versions"]} == {
        content_sha256("旧大纲"), content_sha256("新大纲v2"),
    }

    # 恢复旧版：走保存路径（写前仍先快照），快照只增不改
    snap_dir = Path(project, "01_大纲/大纲版本历史")
    before = {p.name: p.read_bytes() for p in snap_dir.glob("*.json")}
    target = next(v for v in versions["versions"] if v["content_hash"] == content_sha256("旧大纲"))
    restore = svc.restore_version(project, OUTLINE_REL, target["version_id"])
    assert restore["ok"] is True
    assert Path(project, "01_大纲/章纲总表.md").read_text(encoding="utf-8") == "旧大纲"
    after = {p.name: p.read_bytes() for p in snap_dir.glob("*.json")}
    assert set(before) <= set(after), "版本快照只增不改"
    for name, data in before.items():
        assert after[name] == data


def test_笔记版本快照只增不改并可恢复(tmp_path):
    """05_笔记：保存前旧版复制到「版本快照」子目录（只增），列表/恢复可用。"""
    project = _make_project(tmp_path)
    svc = _make_service()
    first = svc.read_file(project, NOTES_REL)

    svc.save_file(project, NOTES_REL, "笔记v2", base_hash=first["base_hash"])
    svc.save_file(project, NOTES_REL, "笔记v3", base_hash=content_sha256("笔记v2"))

    snap_dir = Path(project, "05_笔记/版本快照")
    assert snap_dir.is_dir()
    files_v3 = sorted(p.name for p in snap_dir.glob("*.json"))
    assert len(files_v3) == 2, "每次覆盖前都必须留快照（只增）"

    versions = svc.list_versions(project, NOTES_REL)
    hashes = {v["content_hash"] for v in versions["versions"]}
    assert hashes == {content_sha256("旧笔记"), content_sha256("笔记v2")}

    before_bytes = {p.name: p.read_bytes() for p in snap_dir.glob("*.json")}
    old = next(v for v in versions["versions"] if v["content_hash"] == content_sha256("旧笔记"))
    restore = svc.restore_version(project, NOTES_REL, old["version_id"])
    assert restore["ok"] is True
    assert Path(project, "05_笔记/灵感笔记.md").read_text(encoding="utf-8") == "旧笔记"
    after_bytes = {p.name: p.read_bytes() for p in snap_dir.glob("*.json")}
    for name, data in before_bytes.items():
        assert after_bytes[name] == data, "历史快照禁止被改写"


def test_设定写后同步钩子与版本历史(tmp_path):
    """03_设定：写后强制调用 SettingSyncAdapter 同步链，且写前旧版入设定版本历史。"""
    project = _make_project(tmp_path)
    svc = _make_service()
    opened = svc.read_file(project, SETTING_REL)

    res = svc.save_file(project, SETTING_REL, "新设定", base_hash=opened["base_hash"])

    assert res["ok"] is True
    assert len(svc.setting_sync_adapter.calls) == 1
    _, rel_path, content = svc.setting_sync_adapter.calls[0]
    assert rel_path == SETTING_REL
    assert content == "新设定"
    assert res["setting_sync"]["identity_synced"] is True

    history_dir = Path(project, "system/设定版本历史")
    assert history_dir.is_dir()
    versions = svc.list_versions(project, SETTING_REL)
    assert [v["content_hash"] for v in versions["versions"]] == [content_sha256("旧设定")]
    assert SETTING_REL in svc.context_cache_invalidator.calls


def test_CAS与租约冲突结构化透传(tmp_path):
    """CAS 不一致→cas_mismatch；租约/外部修改的原异常必须透传进结构化冲突结果。"""
    project = _make_project(tmp_path)
    svc = _make_service()
    opened = svc.read_file(project, CHAPTER_REL)

    # ① base_hash 不一致：结构化 cas_mismatch + 三建议动作
    cas = svc.save_file(project, CHAPTER_REL, "冲突稿", base_hash="stale-hash")
    assert cas["ok"] is False
    assert cas["conflict"]["kind"] == "cas_mismatch"
    assert cas["conflict"]["suggestions"] == ["reload", "overwrite", "discard"]
    assert cas["conflict"]["current_base_hash"] == content_sha256("旧正文第一版")

    # overwrite=True 可覆盖（合法显式授权必须能通过）
    forced = svc.save_file(project, CHAPTER_REL, "强制覆盖稿", base_hash="stale-hash", overwrite=True)
    assert forced["ok"] is True

    # ② 他方租约持有：LeaseHeldError 原异常透传
    store = ChapterStateStore(project)
    state = store.load(1)
    store.start_run(1, expected_version=state.version, run_id="other-run", fencing_token="other-token", lease_seconds=600)
    lease_state = store.load(1)
    lease = svc.save_file(
        project, CHAPTER_REL, "租约冲突稿",
        base_hash=content_sha256("强制覆盖稿"), expected_version=lease_state.version,
    )
    assert lease["ok"] is False
    assert lease["conflict"]["kind"] == "lease_held"
    assert lease["conflict"]["error_type"] == "LeaseHeldError"
    assert isinstance(lease["conflict"]["error"], LeaseHeldError)
    assert lease["conflict"]["suggestions"] == ["reload", "overwrite", "discard"]

    # ③ 磁盘正文被外部改动：ExternalModificationError 原异常透传
    other = ChapterStateStore(project)
    released = other.load(1)
    other.release_lease(1, expected_version=released.version, run_id="other-run", fencing_token="other-token")
    Path(project, CHAPTER_REL).write_text("外部改动", encoding="utf-8")
    after_release = other.load(1)
    external = svc.save_file(
        project, CHAPTER_REL, "外部冲突稿",
        base_hash=content_sha256("外部改动"), expected_version=after_release.version,
    )
    assert external["ok"] is False
    assert external["conflict"]["kind"] == "external_modification"
    assert external["conflict"]["error_type"] == "ExternalModificationError"
    assert isinstance(external["conflict"]["error"], ExternalModificationError)


def test_04镜像与json只读拒绝写(tmp_path):
    """04_正文镜像/06_导出/99_备份/system/logs/.json：save_file 结构化拒绝，不抛裸异常、不落盘。"""
    project = _make_project(tmp_path)
    (Path(project, "01_大纲/master_outline.json")).write_text("{}", encoding="utf-8")
    svc = _make_service()

    for rel in (MIRROR_REL, "06_导出/成品.txt", "99_备份/章节归档/第001章/a.md", "system/project_state.json", "logs/run.log", "01_大纲/master_outline.json"):
        res = svc.save_file(project, rel, "越权写入", base_hash="")
        assert res["ok"] is False
        assert res["error"] == "readonly"
        assert res["readonly"] is True

    # 镜像内容保持不变
    assert Path(project, MIRROR_REL).read_text(encoding="utf-8") == "旧镜像"


def test_rebuild_mirror_调用install_projections(tmp_path):
    """rebuild_mirror 必须走 store.install_projections 重建 04 镜像，禁另写投影逻辑。"""
    project = _make_project(tmp_path)
    svc = _make_service()
    opened = svc.read_file(project, CHAPTER_REL)
    svc.save_file(
        project, CHAPTER_REL, "镜像验证稿",
        base_hash=opened["base_hash"], expected_version=opened["expected_version"],
    )

    calls: list[tuple[int, str]] = []
    original = ChapterStateStore.install_projections

    def spy(self, chapter_num, *, content_hash, expected_version=None):
        calls.append((chapter_num, content_hash))
        return original(self, chapter_num, content_hash=content_hash, expected_version=expected_version)

    ChapterStateStore.install_projections = spy
    try:
        Path(project, MIRROR_REL).unlink()
        res = svc.rebuild_mirror(project, 1)
    finally:
        ChapterStateStore.install_projections = original

    assert res["ok"] is True
    assert calls and calls[0] == (1, content_sha256("镜像验证稿"))
    assert Path(project, MIRROR_REL).read_text(encoding="utf-8") == "镜像验证稿"


# ── 功能指示与引导（指引批）：每个功能在界面必须有一句可见说明 ──


def test_action_hint_覆盖全部动作按钮():
    from core.gui_manuscript_workbench_editor import _ACTION_HINTS, action_hint

    # 登记表即契约：缺 key / 文案过短都算指引缺失
    expected = {
        "apply", "restore", "versions", "reading",
        "rebuild_mirror", "continuous",
        "refresh", "close_tab", "reading_mode",
    }
    assert set(_ACTION_HINTS) == expected, "动作指引登记表与界面动作不一致"
    for action_id in expected:
        hint = action_hint(action_id)
        assert hint, f"动作 {action_id} 缺少界面指引文案"
        assert len(hint) >= 6, f"动作 {action_id} 指引过短无法说明功能"
    assert action_hint("不存在的动作") == ""


def test_action_hint_与界面按钮接线契约():
    """界面用到的 hint_id 必须全部登记（防新增按钮漏指引 / 指引悬空）。"""
    import re
    from pathlib import Path

    from core.gui_manuscript_workbench_editor import _ACTION_HINTS

    src_path = Path(__file__).resolve().parents[1] / "core" / "gui_manuscript_workbench.py"
    src = src_path.read_text(encoding="utf-8")
    used = set(re.findall(r'''action_hint\(["']([a-z_]+)["']\)''', src))
    used |= set(re.findall(r'self\.\w+, "([a-z_]+)"\)', src))  # action_defs 第三元素
    assert used, "未能从界面源码提取任何动作 id，契约失效"
    missing = used - set(_ACTION_HINTS)
    assert not missing, f"界面动作未登记指引文案: {sorted(missing)}"


def test_feature_badge_一眼可辨可编辑与只读():
    from core.gui_manuscript_workbench_editor import feature_badge

    assert feature_badge("chapter_body", readonly=False).startswith("可编辑")
    assert feature_badge("outline", readonly=False).startswith("可编辑")
    assert feature_badge("readonly", readonly=True, readonly_reason="镜像只读").startswith("只读")
    assert feature_badge("json_preview", readonly=True, readonly_reason="结构化预览").startswith("只读")
    # 读失败/无原因的只读文件不得误标可编辑
    assert feature_badge("chapter_body", readonly=True, readonly_reason="").startswith("只读")
    assert feature_badge("chapter_body", readonly=True, readonly_reason="").endswith("只读文件")
    assert feature_badge("readonly", readonly=True, readonly_reason="").startswith("只读")
    # 未知类别默认只读，不虚标可编辑
    assert feature_badge("unknown", readonly=False).startswith("只读")


def test_workflow_guide_包含完整上手三步():
    from core.gui_manuscript_workbench_editor import workflow_guide

    guide = workflow_guide()
    assert "选" in guide and "打开" in guide and "应用修改" in guide
