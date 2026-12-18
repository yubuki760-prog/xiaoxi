"""计划迁移完成后的 workspace 报告登记与兼容候选类型。"""


def test_migration_facade_records_report_in_workspace(tmp_path, monkeypatch):
    from core.writing_plan_migration_service import migrate_for_project_service

    report_path = tmp_path / "migration" / "report.json"
    saved = []

    class FakeProjects:
        global_plans_dir = tmp_path / "global"
        projects_root = tmp_path / "projects"
        migration_report_path = report_path
        migration_backup_root = tmp_path / "backup"
        test_roots = []

        def load_workspace(self):
            return {"recent": []}

        def save_workspace(self, data):
            saved.append(data)

    class FakeMigration:
        def __init__(self, **kwargs):
            self.kwargs = kwargs

        def migrate_all(self):
            return {"summary": {"copied": 2, "conflicts": 1}}

    monkeypatch.setattr(
        "core.writing_plan_migration.PlanMigrationService", FakeMigration
    )
    report = migrate_for_project_service(FakeProjects())

    assert report["report_path"] == str(report_path)
    assert report["summary"] == {"copied": 2, "conflicts": 1}
    assert saved == [{
        "recent": [],
        "migration_report_path": str(report_path),
        "migration_summary": {"copied": 2, "conflicts": 1},
    }]


def test_repair_candidate_type_remains_importable_from_project_service():
    from core.writing_plan_migration import repair_candidates as migration_repair
    from core.writing_project_repair import RepairCandidate
    from core.writing_project_repair import repair_candidates as leaf_repair
    from core.writing_project_service import RepairCandidate as ServiceCandidate
    from core.writing_project_service import repair_candidates as service_repair

    assert migration_repair is leaf_repair
    assert service_repair is leaf_repair
    assert ServiceCandidate is RepairCandidate
