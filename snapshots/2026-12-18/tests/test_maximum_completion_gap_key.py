from core.maximum_completion_center import MaximumCompletionCenter


def test_gap_patch_key_is_stable_for_same_location_and_snippet():
    gap = {
        "category": "todo",
        "path": "core/example.py",
        "line": 12,
        "snippet": "TODO: add action",
    }

    first = MaximumCompletionCenter.gap_patch_key(gap)
    second = MaximumCompletionCenter.gap_patch_key(dict(gap))

    assert first == second
    assert first.startswith("todo_")
    assert len(first) == len("todo_") + 12


def test_gap_patch_key_changes_for_distinct_source_identity():
    base = {"category": "todo", "path": "core/example.py", "line": 12, "snippet": "TODO"}
    other_path = {**base, "path": "core/other.py"}
    other_line = {**base, "line": 13}
    other_snippet = {**base, "snippet": "TODO: different"}

    keys = {
        MaximumCompletionCenter.gap_patch_key(item)
        for item in (base, other_path, other_line, other_snippet)
    }

    assert len(keys) == 4


def test_registered_gap_patch_uses_stable_key(tmp_path):
    center = MaximumCompletionCenter(tmp_path)
    gap = {
        "category": "todo", "path": "core/example.py", "line": 12,
        "snippet": "TODO: add action", "strategy": "implementable_now",
        "importance": "medium",
    }

    patches = center.register_completion_patches([gap], {"reserves": []})

    gap_patch = patches[-1]
    assert gap_patch["success"] is True
    assert gap_patch["payload"]["key"] == center.gap_patch_key(gap)
