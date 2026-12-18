"""定向 R5 登记不得被外部 owner 的指纹漂移阻断。"""
from core.regression_asset_contract_engine import (
    _targeted_precheck_violations,
    audit_test_module,
)


def test_targeted_update_defers_unselected_r5_but_not_selected_r3():
    report = {"violations": [
        "R5 指纹漂移：tests/external.py 内容 md5 与基线不符",
        "R5 未登记资产：tests/owned.py 不在指纹基线中",
        "R3 空壳测试：tests/owned.py 没有有效断言",
        "R2 漏接：测试文件 tests/external_missing.py 未被回归总闸 build_checks() 锚定",
    ]}
    violations, deferred_r2 = _targeted_precheck_violations(
        report, {"tests/owned.py"},
    )
    assert deferred_r2 == 1
    assert len(violations) == 1 and violations[0].startswith("R3")


def test_full_update_still_blocks_all_r1_r4_violations():
    report = {"violations": ["R3 空壳测试：tests/x.py 无断言"]}
    violations, deferred_r2 = _targeted_precheck_violations(report, set())
    assert deferred_r2 == 0 and violations == report["violations"]


def _audit_source(tmp_path, source: str):
    path = tmp_path / "test_assertion_evidence.py"
    path.write_text(source, encoding="utf-8")
    return audit_test_module(path, tmp_path)


def test_explicit_assertion_error_is_real_failure_evidence(tmp_path):
    report = _audit_source(tmp_path, '''
def test_rejects_invalid_values():
    for value in (0, -1):
        try:
            accept(value)
        except ValueError:
            pass
        else:
            raise AssertionError(f"expected ValueError for {value}")
''')
    assert report.hollow_entries == []
    assert report.assertion_count == 1


def test_unconditional_assertion_error_is_not_empty_test(tmp_path):
    report = _audit_source(tmp_path, '''
def test_explicit_failure():
    raise AssertionError("behavior not implemented")
''')
    assert report.hollow_entries == []
    assert report.assertion_count == 1


def test_try_except_pass_without_failure_branch_still_hollow(tmp_path):
    report = _audit_source(tmp_path, '''
def test_swallows_everything():
    for value in (0, -1):
        try:
            accept(value)
        except ValueError:
            pass
''')
    assert len(report.hollow_entries) == 1
    assert report.assertion_count == 0


def test_real_assertion_helper_call_is_not_hollow(tmp_path):
    report = _audit_source(tmp_path, '''
def _assert_recovered(result):
    assert result["action"] == "repaired"

def test_crash_recovery_matrix():
    result = recover()
    _assert_recovered(result)
''')
    assert report.hollow_entries == []
    assert report.assertion_count == 1


def test_empty_assert_named_helper_does_not_provide_evidence(tmp_path):
    report = _audit_source(tmp_path, '''
def _assert_recovered(result):
    pass

def test_crash_recovery_matrix():
    _assert_recovered(recover())
''')
    assert len(report.hollow_entries) == 1
    assert report.assertion_count == 0
