"""P1 protected-path checks must not depend on Windows path spelling."""

from __future__ import annotations

import pytest

from core.runtime_patch_policy import ErrorSignature, PatchLevel, PolicyVerdict, RuntimePatchPolicy


@pytest.mark.parametrize("target", [
    "TESTS/test_example.py",
    "Tests\\test_example.py",
    "test_50W/test_gui.py",
    "Core/Cleanup_Center/cleaner.py",
    "agents.md",
    "./core/../tests/test_example.py",
    "C:\\project\\TESTS\\test_example.py",
])
def test_protected_target_variants_are_denied(target):
    decision = RuntimePatchPolicy().decide(
        ErrorSignature.from_fields("ValueError", "boom", target_file=target),
        level=PatchLevel.L1_PARAM,
    )

    assert decision.verdict == PolicyVerdict.DENY
    assert decision.rule == "P1"


@pytest.mark.parametrize("target", [
    "core/chapter_generator.py",
    "contests/test_example.py",
    "documents/myAGENTS.md",
    "core/cleanup_center_other/cleaner.py",
])
def test_unrelated_paths_are_not_falsely_protected(target):
    sig = ErrorSignature.from_fields("ValueError", "boom", target_file=target)

    decision = RuntimePatchPolicy().decide(sig, level=PatchLevel.L1_PARAM)

    assert decision.verdict == PolicyVerdict.ALLOW
