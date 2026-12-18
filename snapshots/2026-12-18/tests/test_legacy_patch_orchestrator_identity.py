"""Patch audit IDs and report filenames must not collide or escape their folder."""

from __future__ import annotations

from core.patch_orchestrator import PatchContext, PatchOrchestrator


def test_repeated_context_ids_are_unique() -> None:
    orchestrator = PatchOrchestrator()
    context = PatchContext(stage="chapter_generation", event="failed", error_message="same")

    first = orchestrator._new_patch_id(context)
    second = orchestrator._new_patch_id(context)

    assert first != second
    assert first.endswith(context.context_hash())


def test_unsafe_stage_cannot_escape_reflection_directory(tmp_path) -> None:
    orchestrator = PatchOrchestrator()
    context = PatchContext(
        stage="../../escaped",
        event="review",
        project_dir=str(tmp_path),
    )

    result = orchestrator.handle_failure(context)

    assert result.success is True, result.error
    reflection_dir = tmp_path / "system" / "reflections"
    written = [path for path in reflection_dir.iterdir() if path.is_file()]
    assert written
    assert all(path.parent == reflection_dir for path in written)
    assert not (tmp_path / "system" / "escaped_patch.json").exists()
    assert not (tmp_path / "escaped_patch.json").exists()
