"""两层分离 + 只增不改 缺陷回归测试。"""
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


def test_project_meta_in_system_dir():
    """project_meta.json 应放在 system/ 下（程序状态层），而非工程根目录（人读资产层）。
    
    两条铁律：两层分离（00-07 人读 / system 程序状态）
    project_meta 是程序元数据，应归 system/。
    """
    from project_persistence_manager import ProjectPersistenceManager
    tmp = tempfile.mkdtemp(dir=os.getcwd())
    try:
        ppm = ProjectPersistenceManager(tmp, log_callback=lambda *a, **k: None)
        ok = ppm.save_project_meta({"name": "测试工程", "version": "1.0"})
        assert ok is True

        # 应存在于 system/ 下
        system_meta = os.path.join(tmp, "system", "project_meta.json")
        assert os.path.isfile(system_meta), \
            f"project_meta.json 应在 system/ 下（两层分离），实际未找到: {system_meta}"

        # 不应存在于工程根目录
        root_meta = os.path.join(tmp, "project_meta.json")
        assert not os.path.exists(root_meta), \
            "project_meta.json 不应在工程根目录（人读资产层不应混入程序状态）"

        # load 也应从 system/ 读取
        loaded = ppm.load_project_meta()
        assert loaded is not None
        assert loaded.get("name") == "测试工程"
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_auto_backup_in_system_backups():
    """auto_backup 应备份到 system/backups/（程序状态层），而非 99_备份/（人读资产层）。
    
    两条铁律：两层分离。备份是程序内部容错机制，归 system/。
    """
    from project_persistence_manager import ProjectPersistenceManager
    tmp = tempfile.mkdtemp(dir=os.getcwd())
    try:
        # 先造一些源文件
        os.makedirs(os.path.join(tmp, "system"), exist_ok=True)
        with open(os.path.join(tmp, "system", "project_state.json"), "w", encoding="utf-8") as f:
            f.write('{"test": 1}')

        ppm = ProjectPersistenceManager(tmp, log_callback=lambda *a, **k: None)
        result = ppm.auto_backup("test_backup")
        assert result is not None, "auto_backup 应返回备份路径"

        backup_path = str(result)
        # 备份路径应在 system/backups/ 下
        assert "system" + os.sep + "backups" in backup_path.replace("\\", "/").replace("/", os.sep) or \
               ("system" in backup_path and "backups" in backup_path), \
            f"备份应在 system/backups/ 下，实际: {backup_path}"

        # 不应在 99_备份/ 下
        assert "99_备份" not in backup_path, \
            f"备份不应在 99_备份/ 目录（人读资产层），实际: {backup_path}"

        # system/backups/ 目录应存在
        system_backups = os.path.join(tmp, "system", "backups")
        assert os.path.isdir(system_backups), "system/backups/ 应存在"
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_save_project_state_has_version_history():
    """save_project_state 不应只全量覆盖，应保留历史版本（只增不改铁律）。
    
    每次写入后，旧版应归档到 system/reflections/ 或 system/history/ 下。
    """
    from project_persistence_manager import ProjectPersistenceManager
    tmp = tempfile.mkdtemp(dir=os.getcwd())
    try:
        ppm = ProjectPersistenceManager(tmp, log_callback=lambda *a, **k: None)

        # 第一次写入
        ppm.save_project_state({"version": 1, "data": "first"})
        # 第二次写入
        ppm.save_project_state({"version": 2, "data": "second"})

        # 当前版本应是最新的
        state = ppm.load_project_state()
        assert state.get("version") == 2, "当前状态应是最新版本"

        # 应存在历史版本（归档到 system/reflections/ 或 history/ 等）
        # 检查 reflections 目录下是否有历史快照
        reflections_dir = os.path.join(tmp, "system", "reflections")
        if os.path.isdir(reflections_dir):
            history_files = [f for f in os.listdir(reflections_dir)
                             if "project_state" in f and f.endswith(".json")]
            assert len(history_files) >= 1, \
                f"至少应有 1 份历史版本归档（只增不改），实际找到: {history_files}"
        else:
            # 也可能在其他历史目录，兜底检查整个 system/
            found_history = False
            for root, _dirs, files in os.walk(os.path.join(tmp, "system")):
                for f in files:
                    if "project_state" in f and "history" in root:
                        found_history = True
                        break
            assert found_history, \
                "save_project_state 应保留历史版本（只增不改铁律），不应全量覆盖无迹可查"
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
