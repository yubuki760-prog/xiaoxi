"""章节状态仓储与回执叶子不得形成 import 环。"""
from tests.test_import_cycles import build_import_graph, in_same_cycle


def test_chapter_state_receipt_services_have_no_cycle() -> None:
    graph = build_import_graph()
    pairs = [
        ("chapter_state_store", "chapter_quality_receipt"),
        ("chapter_state_store", "chapter_projection_receipt"),
        ("projection_receipts", "chapter_projection_receipt"),
        ("chapter_quality_receipt", "chapter_state_errors"),
        ("chapter_projection_receipt", "chapter_state_errors"),
        ("chapter_dirty_recovery", "chapter_persistence_service"),
        ("chapter_persistence_subscriber", "chapter_persistence_service"),
    ]
    cyclic = [(a, b) for a, b in pairs if in_same_cycle(graph, a, b)]
    assert not cyclic, f"章节回执仍有循环依赖：{cyclic}"


def test_prose_revision_service_has_no_legacy_facade_cycle() -> None:
    graph = build_import_graph()
    assert not in_same_cycle(graph, "prose_local_revision", "prose_revision_service")
    assert not in_same_cycle(graph, "prose_revision_core", "prose_revision_service")


def test_stock_version_backtest_does_not_depend_on_learning_tracker() -> None:
    graph = build_import_graph()
    assert not in_same_cycle(graph, "stock_model_version_manager", "stock_prediction_learning")
    assert "stock_prediction_learning" not in graph.get("stock_model_version_manager", set())


def test_legacy_error_identity_is_preserved() -> None:
    from core.chapter_projection_receipt import ChapterStoreError as ReceiptError
    from core.chapter_quality_receipt import ChapterStoreError as QualityError
    from core.chapter_state_errors import ChapterStoreError
    from core.chapter_state_store import ChapterStoreError as StoreError
    from core.projection_receipts import ChapterStoreError as FacadeError

    assert StoreError is ChapterStoreError
    assert ReceiptError is QualityError is FacadeError is ChapterStoreError
