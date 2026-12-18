"""终审可读 S1/候选正文，但不把它们提升为 formal 或 accepted。"""
from __future__ import annotations

from types import SimpleNamespace

from core.book_audit_chapter_loader import enrich_audit_chapter_content, load_audit_chapters


class _Store:
    def __init__(self, root, state, candidate_text=""):
        self.root = root
        self.state = state
        self.candidate_text = candidate_text
        self.layout = SimpleNamespace(
            chapter_dir=lambda n: root / f"第{n:03d}章",
            chapter_text_path=lambda n: root / f"第{n:03d}章" / "正文.md",
        )

    def load(self, _number):
        return self.state

    def candidate_path(self, number, digest):
        return self.root / f"第{number:03d}章" / "system" / "candidates" / f"{digest}.md"


def test_candidate_hash_body_is_audited_with_unaccepted_scope(tmp_path):
    digest = "a" * 64
    path = tmp_path / "第019章" / "system" / "candidates" / f"{digest}.md"
    path.parent.mkdir(parents=True)
    path.write_text("候选正文：听证会证据链尚未接受。", encoding="utf-8")
    state = SimpleNamespace(accepted_hash="", candidate_hash=digest, source_status="candidate")
    store = _Store(tmp_path, state)
    row = {"number": 19, "content": "", "source_status": "candidate"}

    enriched, problem = enrich_audit_chapter_content(row, project_dir=tmp_path, store=store)

    assert problem is None
    assert "听证会" in enriched["content"]
    assert enriched["source_status"] == "unaccepted_candidate"
    assert enriched["audit_content_scope"] == "unaccepted_working_draft"
    assert enriched["source_file"] == str(path)
    assert enriched["content_hash"]


def test_secondary_prose_uses_labeled_s1_file(tmp_path):
    chapter_dir = tmp_path / "第020章"
    chapter_dir.mkdir()
    (chapter_dir / "次级产出_正文.md").write_text("【S1次级产出·正文】终局正文", encoding="utf-8")
    state = SimpleNamespace(accepted_hash="", candidate_hash="", source_status="secondary_prose")
    store = _Store(tmp_path, state)
    row = {"number": 20, "content": "", "source_status": "secondary_prose"}

    enriched, problem = enrich_audit_chapter_content(row, project_dir=tmp_path, store=store)

    assert problem is None
    assert "终局正文" in enriched["content"]
    assert enriched["source_status"] == "secondary_prose"
    assert enriched["source_file"].endswith("次级产出_正文.md")


def test_missing_accepted_body_does_not_fall_back_to_unaccepted_draft(tmp_path):
    chapter_dir = tmp_path / "第001章"
    chapter_dir.mkdir()
    (chapter_dir / "正文.md").write_text("不能冒充 accepted 的旧草稿", encoding="utf-8")
    state = SimpleNamespace(
        accepted_hash="b" * 64, candidate_hash="c" * 64, source_status="accepted_ai",
    )
    store = _Store(tmp_path, state)
    row = {"number": 1, "content": "", "source_status": "accepted_ai"}

    enriched, problem = enrich_audit_chapter_content(row, project_dir=tmp_path, store=store)

    assert enriched["content"] == ""
    assert problem["reason"] == "accepted_body_missing"


def test_missing_audit_body_is_explicit_problem(tmp_path):
    state = SimpleNamespace(accepted_hash="", candidate_hash="", source_status="candidate")
    store = _Store(tmp_path, state)
    row = {"number": 1, "content": "", "source_status": "candidate"}

    enriched, problem = enrich_audit_chapter_content(row, project_dir=tmp_path, store=store)

    assert enriched["content"] == ""
    assert problem["reason"] == "audit_body_unavailable"
    assert problem["chapter"] == 1


def test_freshness_loads_chapters_without_final_audit_cycle():
    import ast
    from pathlib import Path

    from core.book_final_audit import load_audit_chapters as legacy_loader

    root = Path(__file__).resolve().parents[1] / "core"
    tree = ast.parse((root / "audit_freshness.py").read_text(encoding="utf-8"))
    modules = {
        node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)
    }
    assert "core.book_final_audit" not in modules
    assert legacy_loader is load_audit_chapters
