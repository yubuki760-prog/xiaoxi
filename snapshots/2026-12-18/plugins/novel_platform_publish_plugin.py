"""小说平台发布助手插件。

当前支持安全合规的半自动发布流程：

- 生成平台发布包；
- 整理章节标题、正文、字数、清单；
- 打开作者后台；
- 记录发布状态；
- 明确不支持绕过登录、验证码、审核或平台规则的直接上传。
"""
from __future__ import annotations

import json
import re
import shutil
import webbrowser
from datetime import datetime
from pathlib import Path
from typing import Any

from core.cover_generation_job import CoverGenerationJob
from core.long_form_publish_queue import ChapterReleaseConstraint
from core.platform_executor import PlatformBoundaryClassifier, PlatformExecutionLedger, PlatformVisibilityPolicy
from core.plugin_manager import Plugin
from core.post_generation_publish_summary import (
    build_post_generation_publish_summary,
    validate_summary_ready_for_upload,
)


class NovelPlatformPublishPlugin(Plugin):
    name = "novel_platform_publish"
    description = "小说平台半自动发布助手，支持番茄发布包、作者后台打开、发布状态账本。"
    version = "1.0.0"
    author = "xiaoxi"
    plugin_api_version = "2.0"

    FANQIE_AUTHOR_URL = "https://author.fanqienovel.com/"

    def get_capabilities(self):
        return [
            {
                "action": "novel_platform.prepare_publish_package",
                "description": "生成小说平台发布包，支持 fanqie/番茄小说半自动上传准备。",
                "params_schema": {
                    "platform": "fanqie",
                    "project_dir": "小说工程目录",
                    "book_title": "作品名",
                    "author_name": "作者名",
                },
                "semantic_context": {"supports_task_plan": True, "supports_setting_ledger": False, "risk_level": "safe"},
            },
            {
                "action": "novel_platform.open_author_console",
                "description": "打开平台作者后台，由用户手动登录和最终确认。",
                "params_schema": {"platform": "fanqie"},
                "semantic_context": {"requires_manual_login": True, "risk_level": "manual_confirmation"},
            },
            {
                "action": "novel_platform.record_publish_status",
                "description": "记录章节在平台上的发布/草稿状态。",
                "params_schema": {
                    "package_dir": "发布包目录",
                    "chapter_title": "章节标题",
                    "status": "draft_uploaded/published/failed",
                    "platform_chapter_id": "平台章节ID",
                },
                "semantic_context": {"supports_task_plan": True, "risk_level": "safe"},
            },
            {
                "action": "novel_platform.prepare_long_form_publish_package",
                "description": "生成长篇小说发布包，包含完稿总结、封面生成任务、隐藏模式策略和章节发布队列。",
                "params_schema": {
                    "platform": "fanqie",
                    "project_dir": "小说工程目录",
                    "book_title": "作品名",
                    "visibility": "hidden/default/public",
                    "setting_ledger": "设定账本",
                    "release_constraint": {"release_time": "20:00", "chapters_per_batch": 2, "max_words_per_batch": None},
                },
                "semantic_context": {
                    "supports_task_plan": True,
                    "requires_post_generation_summary": True,
                    "requires_manual_final_publish": True,
                    "risk_level": "manual_confirmation",
                },
            },
            {
                "action": "novel_platform.start_draft_upload_session",
                "description": "从发布包启动由筱溪程序持有的番茄草稿上传会话，只允许保存草稿和验证云端保存。",
                "params_schema": {
                    "package_dir": "发布包目录",
                    "book_id": "平台作品ID，可为空；为空时会先进入新书/选书阶段",
                    "mode": "draft_only",
                    "executor": "xiaoxi_browser_driver",
                    "platform_state": "平台页面或接口状态，用于识别额度、验证码、发布边界等阻塞",
                },
                "semantic_context": {
                    "supports_task_plan": True,
                    "requires_manual_login": True,
                    "requires_manual_final_publish": True,
                    "risk_level": "draft_only_automation",
                },
            },
        ]

    def execute(self, action, params):
        params = params or {}
        if action == "novel_platform.prepare_publish_package":
            return self.prepare_publish_package(params)
        if action == "novel_platform.open_author_console":
            return self.open_author_console(params)
        if action == "novel_platform.record_publish_status":
            return self.record_publish_status(params)
        if action == "novel_platform.prepare_long_form_publish_package":
            return self.prepare_long_form_publish_package(params)
        if action == "novel_platform.start_draft_upload_session":
            return self.start_draft_upload_session(params)
        if action == "novel_platform.direct_upload":
            return {
                "success": False,
                "message": "出于安全和平台合规，不支持绕过登录、验证码、审核或用户确认的直接上传。",
            }
        return {"success": False, "message": f"未知动作：{action}"}

    def prepare_publish_package(self, params: dict[str, Any]) -> dict[str, Any]:
        platform = self._normalize_platform(params.get("platform", "fanqie"))
        project_dir = Path(str(params.get("project_dir") or "")).expanduser()
        if not project_dir.exists():
            return {"success": False, "message": f"工程目录不存在：{project_dir}"}

        book_title = str(params.get("book_title") or self._infer_book_title(project_dir)).strip() or "未命名作品"
        author_name = str(params.get("author_name") or "").strip()
        chapters = self._discover_chapters(project_dir)
        if not chapters:
            return {"success": False, "message": "未找到可发布章节。请确认工程内存在 04_正文 或 chapters 目录。"}

        package_root = project_dir / "发布包"
        package_dir = package_root / f"{platform}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        chapters_dir = package_dir / "chapters"
        chapters_dir.mkdir(parents=True, exist_ok=True)

        packaged_chapters = []
        for idx, chapter in enumerate(chapters, start=1):
            title = chapter["title"]
            content = chapter["content"]
            safe_name = self._safe_name(f"{idx:04d}_{title}") + ".txt"
            out_path = chapters_dir / safe_name
            normalized_content = self._normalize_chapter_text(title, content)
            out_path.write_text(normalized_content, encoding="utf-8")
            packaged_chapters.append({
                "index": idx,
                "title": title,
                "source_path": str(chapter["path"]),
                "file": str(out_path),
                "word_count": self._count_cjk_words(normalized_content),
                "status": "ready",
            })

        manifest = {
            "platform": platform,
            "platform_display": self._platform_display(platform),
            "book_title": book_title,
            "author_name": author_name,
            "project_dir": str(project_dir),
            "package_dir": str(package_dir),
            "created_at": datetime.now().isoformat(),
            "chapters": packaged_chapters,
            "safety_policy": self._safety_policy(),
            "author_console_url": self._author_console_url(platform),
        }
        (package_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        (package_dir / "publish_status.json").write_text(
            json.dumps({"platform": platform, "book_title": book_title, "chapters": packaged_chapters, "events": []}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        (package_dir / "fanqie_publish_checklist.md").write_text(
            self._build_checklist(manifest),
            encoding="utf-8",
        )
        return {
            "success": True,
            "action": "novel_platform.prepare_publish_package",
            "package_dir": str(package_dir),
            "manifest": str(package_dir / "manifest.json"),
            "checklist": str(package_dir / "fanqie_publish_checklist.md"),
            "chapters": packaged_chapters,
            "safety_policy": self._safety_policy(),
            "author_console_url": self._author_console_url(platform),
        }

    def open_author_console(self, params: dict[str, Any]) -> dict[str, Any]:
        platform = self._normalize_platform(params.get("platform", "fanqie"))
        url = self._author_console_url(platform)
        if not url:
            return {"success": False, "message": f"暂不支持平台：{platform}"}
        opened = False if params.get("dry_run") else webbrowser.open(url)
        return {
            "success": True,
            "action": "novel_platform.open_author_console",
            "url": url,
            "opened": bool(opened),
            "message": "已打开作者后台。请用户自行登录、处理验证码并最终确认发布。",
            "safety_policy": self._safety_policy(),
        }

    def record_publish_status(self, params: dict[str, Any]) -> dict[str, Any]:
        package_dir = Path(str(params.get("package_dir") or ""))
        ledger_path = package_dir / "publish_status.json"
        if not ledger_path.exists():
            return {"success": False, "message": f"发布状态账本不存在：{ledger_path}"}
        ledger = json.loads(ledger_path.read_text(encoding="utf-8"))
        chapter_title = str(params.get("chapter_title") or "")
        status = str(params.get("status") or "")
        allowed = {"ready", "draft_uploaded", "published", "failed", "needs_revision"}
        if status not in allowed:
            return {"success": False, "message": f"非法状态：{status}", "allowed": sorted(allowed)}

        updated = False
        for chapter in ledger.get("chapters", []):
            if chapter.get("title") == chapter_title:
                chapter["status"] = status
                chapter["platform_chapter_id"] = params.get("platform_chapter_id", "")
                chapter["note"] = params.get("note", "")
                chapter["updated_at"] = datetime.now().isoformat()
                updated = True
                break
        if not updated:
            return {"success": False, "message": f"未找到章节：{chapter_title}"}

        ledger.setdefault("events", []).append({
            "chapter_title": chapter_title,
            "status": status,
            "platform_chapter_id": params.get("platform_chapter_id", ""),
            "note": params.get("note", ""),
            "created_at": datetime.now().isoformat(),
        })
        tmp = ledger_path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(ledger, ensure_ascii=False, indent=2), encoding="utf-8")
        shutil.move(str(tmp), str(ledger_path))
        return {"success": True, "action": "novel_platform.record_publish_status", "ledger": str(ledger_path), "status": status}

    def start_draft_upload_session(self, params: dict[str, Any]) -> dict[str, Any]:
        """创建由筱溪程序持有的草稿上传会话。

        该方法不保存账号密码、不绕过登录/验证码/实名，也不会点击发布或提交审核。
        它把发布包转成可由浏览器驱动逐步执行的草稿步骤，并把平台阻塞原因写回账本。
        """
        package_dir = Path(str(params.get("package_dir") or ""))
        manifest_path = package_dir / "manifest.json"
        ledger_path = package_dir / "publish_status.json"
        if not package_dir.exists():
            return {"success": False, "message": f"发布包目录不存在：{package_dir}"}
        if not manifest_path.exists():
            return {"success": False, "message": f"发布包清单不存在：{manifest_path}"}
        if not ledger_path.exists():
            return {"success": False, "message": f"发布状态账本不存在：{ledger_path}"}

        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        ledger = json.loads(ledger_path.read_text(encoding="utf-8"))
        platform_state = params.get("platform_state") or {}
        blocker = self._classify_platform_state_blocker(platform_state)
        if blocker:
            self._record_session_blocker(ledger_path, ledger, blocker, platform_state)
            return {
                "success": False,
                "action": "novel_platform.start_draft_upload_session",
                "stop_reason": blocker["stop_reason"],
                "message": blocker["message"],
                "ledger": str(ledger_path),
            }

        mode = str(params.get("mode") or "draft_only")
        if mode != "draft_only":
            return {"success": False, "message": "草稿上传会话仅支持 draft_only 模式，禁止发布或送审。"}

        chapters = list(manifest.get("chapters") or [])
        if not chapters:
            return {"success": False, "message": "发布包内没有可上传章节。"}

        book_id = str(params.get("book_id") or "").strip()
        executor = str(params.get("executor") or "xiaoxi_browser_driver").strip() or "xiaoxi_browser_driver"
        boundary = PlatformBoundaryClassifier().classify("保存草稿并记录章节状态")
        if boundary.should_stop:
            return {"success": False, "message": boundary.reason, "boundary": boundary.to_dict()}

        session = {
            "platform": manifest.get("platform", "fanqie"),
            "book_title": manifest.get("book_title", ""),
            "book_id": book_id,
            "mode": mode,
            "executor": executor,
            "created_at": datetime.now().isoformat(),
            "total_chapters": len(chapters),
            "entry_url": self._build_fanqie_chapter_entry_url(book_id),
            "safety_policy": self._draft_upload_safety_policy(),
            "boundary": boundary.to_dict(),
            "steps": [self._build_draft_upload_step(chapter, book_id) for chapter in chapters],
        }
        session_path = package_dir / "draft_upload_session.json"
        session_path.write_text(json.dumps(session, ensure_ascii=False, indent=2), encoding="utf-8")

        program_ledger = PlatformExecutionLedger(
            platform=str(session["platform"]),
            work_title=str(session["book_title"]),
        )
        program_ledger.record(
            "draft_upload_session_ready",
            {
                "session_file": str(session_path),
                "executor": executor,
                "mode": mode,
                "total_chapters": len(chapters),
                "allowed_operations": session["safety_policy"]["allowed_operations"],
                "blocked_operations": session["safety_policy"]["blocked_operations"],
            },
        )
        ledger["overall_status"] = "draft_upload_session_ready"
        ledger["active_session_file"] = str(session_path)
        ledger["program_execution_ledger"] = program_ledger.to_dict()
        ledger.setdefault("events", []).append(
            {
                "event": "draft_upload_session_ready",
                "status": "ready",
                "session_file": str(session_path),
                "created_at": datetime.now().isoformat(),
            }
        )
        self._write_json_atomic(ledger_path, ledger)

        return {
            "success": True,
            "action": "novel_platform.start_draft_upload_session",
            "session_file": str(session_path),
            "session": session,
            "ledger": str(ledger_path),
        }

    def prepare_long_form_publish_package(self, params: dict[str, Any]) -> dict[str, Any]:
        platform = self._normalize_platform(params.get("platform", "fanqie"))
        project_dir = Path(str(params.get("project_dir") or "")).expanduser()
        if not project_dir.exists():
            return {"success": False, "message": f"工程目录不存在：{project_dir}"}

        book_title = str(params.get("book_title") or self._infer_book_title(project_dir)).strip() or "未命名作品"
        author_name = str(params.get("author_name") or "").strip()
        chapters = self._discover_chapters(project_dir)
        if not chapters:
            return {"success": False, "message": "未找到可发布章节。请确认工程内存在 04_正文 或 chapters 目录。"}

        try:
            release_constraint = self._build_release_constraint(
                params.get("release_constraint") or params
            )
            release_constraint.validate()
        except (TypeError, ValueError) as exc:
            return {"success": False, "message": f"发布约束无效：{exc}"}
        setting_ledger = params.get("setting_ledger") or {}
        user_requirements = params.get("user_requirements") or {}
        if params.get("category"):
            user_requirements["category"] = params.get("category")
        if params.get("cover"):
            user_requirements["cover"] = params.get("cover")
        user_requirements.setdefault("release_time", release_constraint.release_time)

        publish_summary = build_post_generation_publish_summary(
            book_title=book_title,
            chapters=chapters,
            setting_ledger=setting_ledger,
            release_constraint=release_constraint,
            user_requirements=user_requirements,
        )
        readiness = validate_summary_ready_for_upload(publish_summary)
        if not readiness.get("ready"):
            return {"success": False, "message": readiness.get("reason", "完稿总结未就绪"), "readiness": readiness}

        visibility_policy = PlatformVisibilityPolicy(
            mode=str(params.get("visibility") or "default"),
            reason=str(params.get("visibility_reason") or "用户或默认发布策略要求"),
        )

        package_root = project_dir / "发布包"
        package_dir = package_root / f"{platform}_long_form_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        chapters_dir = package_dir / "chapters"
        assets_dir = package_dir / "assets"
        chapters_dir.mkdir(parents=True, exist_ok=True)
        assets_dir.mkdir(parents=True, exist_ok=True)

        packaged_chapters = []
        for chapter in chapters:
            idx = int(chapter.get("index") or len(packaged_chapters) + 1)
            title = chapter["title"]
            content = chapter["content"]
            safe_name = self._safe_name(f"{idx:04d}_{title}") + ".txt"
            out_path = chapters_dir / safe_name
            normalized_content = self._normalize_chapter_text(title, content)
            out_path.write_text(normalized_content, encoding="utf-8")
            packaged_chapters.append({
                "index": idx,
                "title": title,
                "source_path": str(chapter["path"]),
                "file": str(out_path),
                "word_count": self._count_cjk_words(normalized_content),
                "status": "ready",
            })

        cover_job = CoverGenerationJob(
            book_title=book_title,
            setting_ledger=setting_ledger,
            output_stem=str(assets_dir / "cover"),
            user_cover_requirements=user_requirements.get("cover"),
        ).run()
        if params.get("cover_image_path"):
            cover_path = Path(str(params["cover_image_path"])).expanduser()
            if cover_path.is_file() and cover_path.stat().st_size > 0:
                cover_job.success = True
                cover_job.status = "generated"
                cover_job.image_path = str(cover_path)
                cover_job.error = ""
            else:
                cover_job.success = False
                cover_job.status = "failed"
                cover_job.error = "指定的封面文件不存在、不是文件或内容为空"

        manifest = {
            "platform": platform,
            "platform_display": self._platform_display(platform),
            "work_type": "long_form",
            "book_title": book_title,
            "author_name": author_name,
            "project_dir": str(project_dir),
            "package_dir": str(package_dir),
            "created_at": datetime.now().isoformat(),
            "chapters": packaged_chapters,
            "publish_summary": publish_summary.to_dict(),
            "release_queue": publish_summary.release_queue.to_dict(),
            "cover_job": cover_job.to_dict(),
            "visibility_policy": visibility_policy.to_dict(),
            "safety_policy": self._safety_policy(),
            "author_console_url": self._author_console_url(platform),
            "trigger_policy": {
                "requires_generation_completed": True,
                "upload_trigger_command_required": True,
                "manual_final_publish_required": True,
            },
        }
        manifest_path = package_dir / "manifest.json"
        manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        (package_dir / "publish_status.json").write_text(
            json.dumps(
                {
                    "platform": platform,
                    "book_title": book_title,
                    "work_type": "long_form",
                    "overall_status": "package_ready_waiting_upload_trigger",
                    "visibility_policy": visibility_policy.to_dict(),
                    "release_queue": publish_summary.release_queue.to_dict(),
                    "chapters": packaged_chapters,
                    "events": [],
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
        (package_dir / "fanqie_long_form_publish_checklist.md").write_text(
            self._build_long_form_checklist(manifest),
            encoding="utf-8",
        )

        return {
            "success": True,
            "action": "novel_platform.prepare_long_form_publish_package",
            "package_dir": str(package_dir),
            "manifest": str(manifest_path),
            "chapters": packaged_chapters,
            "publish_summary": publish_summary.to_dict(),
            "release_queue": publish_summary.release_queue.to_dict(),
            "cover_job": cover_job.to_dict(),
            "visibility_policy": visibility_policy.to_dict(),
            "safety_policy": self._safety_policy(),
        }

    def _discover_chapters(self, project_dir: Path) -> list[dict[str, Any]]:
        candidates = [
            project_dir / "04_正文",
            project_dir / "chapters",
            project_dir / "正文",
        ]
        files: list[Path] = []
        for directory in candidates:
            if directory.exists():
                files.extend(sorted(directory.glob("*.txt")))
                files.extend(sorted(directory.glob("*.md")))
        chapters = []
        seen = set()
        for path in files:
            if path in seen:
                continue
            seen.add(path)
            content = path.read_text(encoding="utf-8", errors="ignore").strip()
            if not content:
                continue
            title = self._infer_chapter_title(path, content)
            chapters.append({
                "index": len(chapters) + 1,
                "title": title,
                "content": content,
                "path": path,
                "word_count": self._count_cjk_words(self._normalize_chapter_text(title, content)),
            })
        chapters.sort(key=lambda item: self._chapter_sort_key(Path(str(item["path"])).name))
        for sequence, chapter in enumerate(chapters, start=1):
            chapter["index"] = sequence
        return chapters

    def _infer_chapter_title(self, path: Path, content: str) -> str:
        first = next((line.strip("# \t") for line in content.splitlines() if line.strip()), "")
        if re.search(r"第\s*\d+\s*[章节回]", first):
            return first[:80]
        return path.stem.replace("_", " ")[:80]

    def _normalize_chapter_text(self, title: str, content: str) -> str:
        lines = [line.rstrip() for line in content.replace("\r\n", "\n").replace("\r", "\n").split("\n")]
        body = "\n".join(lines).strip()
        if title and not body.startswith(title):
            body = f"{title}\n\n{body}"
        return body + "\n"

    def _build_checklist(self, manifest: dict[str, Any]) -> str:
        return f"""# 番茄小说半自动发布清单

作品：{manifest['book_title']}
作者：{manifest.get('author_name') or '未填写'}
章节数：{len(manifest['chapters'])}
作者后台：{manifest['author_console_url']}

## 安全边界

- 需要用户手动登录作者后台。
- 需要用户自行处理验证码、二次验证和平台审核。
- 不保存账号密码。
- 不绕过平台规则。
- 发布前请人工检查章节标题、正文、敏感词和排版。

## 操作步骤

1. 打开作者后台并登录。
2. 新建或选择作品《{manifest['book_title']}》。
3. 按 `chapters` 目录中的顺序复制章节标题和正文。
4. 保存为草稿或由用户确认发布。
5. 每章完成后调用 `novel_platform.record_publish_status` 记录状态。
"""

    def _build_long_form_checklist(self, manifest: dict[str, Any]) -> str:
        queue = manifest.get("release_queue", {})
        metadata = manifest.get("publish_summary", {}).get("metadata", {})
        return f"""# 番茄长篇发布清单

作品：{manifest['book_title']}
分类建议：{metadata.get('category', '未推断')}
章节数：{len(manifest['chapters'])}
发布批次数：{queue.get('total_batches', 0)}
可见性策略：{manifest.get('visibility_policy', {}).get('mode', 'default')}

## 执行边界

- 上传动作必须在小说生成完成并形成完稿总结后触发。
- 隐藏模式必须在平台页面状态中验证，不能只凭点击动作判断成功。
- 封面提示词来自完稿总结和设定账本，生成失败时停止。
- 最终发布、提交审核、验证码、实名、安全验证必须由用户确认。
"""

    def _build_release_constraint(self, raw: dict[str, Any]) -> ChapterReleaseConstraint:
        raw = raw or {}
        return ChapterReleaseConstraint(
            release_time=str(raw.get("release_time") or "20:00"),
            chapters_per_batch=self._optional_int(raw.get("chapters_per_batch")),
            max_words_per_batch=self._optional_int(raw.get("max_words_per_batch")),
            timezone=str(raw.get("timezone") or "Asia/Shanghai"),
        )

    def _safety_policy(self) -> dict[str, Any]:
        return {
            "requires_manual_login": True,
            "requires_manual_final_publish": True,
            "stores_credentials": False,
            "bypass_captcha": False,
            "bypass_platform_review": False,
            "direct_upload_supported": False,
        }

    def _draft_upload_safety_policy(self) -> dict[str, Any]:
        return {
            "requires_manual_login": True,
            "requires_manual_final_publish": True,
            "stores_credentials": False,
            "draft_only": True,
            "allowed_operations": [
                "create_or_open_chapter",
                "fill_title",
                "fill_body",
                "save_draft",
                "verify_cloud_saved",
                "record_status",
            ],
            "blocked_operations": [
                "submit_review",
                "publish",
                "bypass_captcha",
                "bypass_login",
                "bypass_real_name_verification",
            ],
        }

    def _classify_platform_state_blocker(self, platform_state: dict[str, Any]):
        text = json.dumps(platform_state or {}, ensure_ascii=False)
        if "-1018" in text or "创建作品数超出每日上限" in text:
            return {
                "stop_reason": "platform_create_quota_exceeded",
                "ledger_status": "blocked_by_platform_create_quota",
                "message": "番茄平台返回创建作品数超出每日上限，筱溪已停止新书创建和草稿上传，避免误传到错误作品。",
            }
        boundary = PlatformBoundaryClassifier().classify(text)
        if boundary.should_stop and boundary.category in {"security_boundary", "manual_publish_boundary"}:
            return {
                "stop_reason": boundary.category,
                "ledger_status": f"blocked_by_{boundary.category}",
                "message": boundary.reason,
            }
        return None

    def _record_session_blocker(self, ledger_path: Path, ledger: dict[str, Any], blocker: dict[str, Any], platform_state: dict[str, Any]) -> None:
        ledger["overall_status"] = blocker["ledger_status"]
        ledger.setdefault("events", []).append(
            {
                "event": "draft_upload_session_blocked",
                "status": "blocked",
                "stop_reason": blocker["stop_reason"],
                "message": blocker["message"],
                "platform_state": platform_state,
                "created_at": datetime.now().isoformat(),
            }
        )
        self._write_json_atomic(ledger_path, ledger)

    def _build_draft_upload_step(self, chapter: dict[str, Any], book_id: str) -> dict[str, Any]:
        title = str(chapter.get("title") or "")
        return {
            "chapter_index": chapter.get("index"),
            "chapter_title": title,
            "chapter_file": chapter.get("file"),
            "word_count": chapter.get("word_count", 0),
            "intent": "保存草稿",
            "entry_url": self._build_fanqie_chapter_entry_url(book_id),
            "required_verification": "页面出现“已保存到云端”或同等云端保存状态后，才能记录 draft_uploaded。",
            "forbidden_next_actions": ["下一步", "提交审核", "发布", "确认发布"],
            "status": "pending",
        }

    def _build_fanqie_chapter_entry_url(self, book_id: str) -> str:
        if book_id:
            return f"https://fanqienovel.com/main/writer/{book_id}/publish/?enter_from=newchapter_1"
        return "https://fanqienovel.com/main/writer"

    def _write_json_atomic(self, path: Path, data: dict[str, Any]) -> None:
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        shutil.move(str(tmp), str(path))

    def _normalize_platform(self, platform: Any) -> str:
        text = str(platform or "fanqie").strip().lower()
        if text in {"番茄", "番茄小说", "fanqie", "fanqienovel"}:
            return "fanqie"
        return text

    def _platform_display(self, platform: str) -> str:
        return {"fanqie": "番茄小说"}.get(platform, platform)

    def _author_console_url(self, platform: str) -> str:
        if platform == "fanqie":
            return self.FANQIE_AUTHOR_URL
        return ""

    def _infer_book_title(self, project_dir: Path) -> str:
        for name in ("project_plan.json", "task_plan.json", "manifest.json"):
            path = project_dir / name
            if path.exists():
                try:
                    data = json.loads(path.read_text(encoding="utf-8"))
                    return str(data.get("title") or data.get("book_title") or "")
                except Exception:
                    continue
        return project_dir.name

    def _chapter_sort_key(self, name: str):
        match = re.search(r"(\d+)", name)
        return (int(match.group(1)) if match else 999999, name)

    def _count_cjk_words(self, text: str) -> int:
        cjk = re.findall(r"[\u4e00-\u9fff]", text)
        latin = re.findall(r"[A-Za-z0-9]+", text)
        return len(cjk) + len(latin)

    def _optional_int(self, value: Any):
        if value in (None, "", 0):
            return None
        return int(value)

    def _safe_name(self, name: str) -> str:
        clean = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", str(name))
        clean = re.sub(r"\s+", "_", clean).strip("._ ")
        return clean[:100] or "chapter"
