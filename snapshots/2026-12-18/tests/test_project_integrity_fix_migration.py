"""--fix 外来目录迁移与旧 02_设定 合并回归（自 test_project_integrity_contract 外移）。"""
import importlib.util
import json
import os
import sys

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

_TOOL_PATH = os.path.join(_ROOT, "tools", "project_integrity_check.py")


def _load_checker():
    spec = importlib.util.spec_from_file_location("project_integrity_check", _TOOL_PATH)
    assert spec is not None, "工具加载失败"
    assert spec.loader is not None, "工具加载器缺失"
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _make_project(base, *, name="都市_作品_abc123def456", with_logs=True,
                  with_readme=True, plan_fields=True, body_chars=1200,
                  body=True, stubs=True, manuscript=None):
    """构造工程夹具：返回工程目录。manuscript=None 时跟随 body。"""
    proj = os.path.join(base, name)
    for sub in ("01_大纲", "02_章节", "03_设定", "04_正文"):
        os.makedirs(os.path.join(proj, sub), exist_ok=True)
    if with_logs:
        os.makedirs(os.path.join(proj, "logs"), exist_ok=True)
    if with_readme:
        with open(os.path.join(proj, "README_项目说明.txt"), "w", encoding="utf-8") as f:
            f.write("# 测试创作项目\n- 题材：都市\n")
    plan = {"title": "测试书", "chapter_count": 2, "words_per_chapter": 3000}
    if plan_fields:
        plan.update({"project_name": "测试书", "genre": "都市",
                     "total_words": 6000, "status": "planned"})
    with open(os.path.join(proj, "project_plan.json"), "w", encoding="utf-8") as f:
        json.dump(plan, f, ensure_ascii=False)
    chap = os.path.join(proj, "02_章节", "第001章")
    os.makedirs(chap, exist_ok=True)
    if stubs:
        with open(os.path.join(chap, "chapter_01.txt"), "w", encoding="utf-8") as f:
            f.write("第一章 楔子\n\n主角出场。\n")
    if body:
        with open(os.path.join(chap, "正文.md"), "w", encoding="utf-8") as f:
            f.write("# 第001章\n\n" + "正文内容。" * (body_chars // 5))
    write_manuscript = body if manuscript is None else manuscript
    if write_manuscript:
        with open(os.path.join(proj, "04_正文", "第001章.md"), "w", encoding="utf-8") as f:
            f.write("# 第001章\n\n" + "正文内容。" * (body_chars // 5))
    return proj


def _inject_foreign_dirs(proj):
    # 注入外来目录（含编号撞车 05_宣传 vs 05_笔记、03_设定杂项）
    for rel, fname in [("00_封面", "cover.png"), ("05_宣传", "promo.md"),
                       ("revision_snapshots", "x.json"), ("plan_history", "plan_v001.json")]:
        d = os.path.join(proj, rel)
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, fname), "w", encoding="utf-8") as f:
            f.write("x")
    junk = os.path.join(proj, "03_设定", "杂七杂八")
    os.makedirs(junk, exist_ok=True)
    with open(os.path.join(junk, "note.txt"), "w", encoding="utf-8") as f:
        f.write("x")


def _assert_foreign_dirs_migrated(proj):
    # 只移不删：全部归位到权威位
    assert os.path.isfile(os.path.join(proj, "07_素材", "封面", "cover.png"))
    assert os.path.isfile(os.path.join(proj, "07_素材", "宣传", "promo.md"))
    assert os.path.isfile(os.path.join(proj, "system", "backups", "revision_snapshots", "x.json"))
    assert os.path.isfile(os.path.join(proj, "system", "backups", "plan_history", "plan_v001.json"))
    assert os.path.isfile(os.path.join(proj, "99_备份", "外来目录归档", "杂七杂八", "note.txt"))
    # 原位清除
    for rel in ("00_封面", "05_宣传", "revision_snapshots", "plan_history"):
        assert not os.path.exists(os.path.join(proj, rel)), f"{rel} 原位应清除"
    assert not os.path.exists(os.path.join(proj, "03_设定", "杂七杂八"))
    # 迁移留痕
    assert os.path.isfile(os.path.join(proj, "system", "外来目录迁移记录.json"))


def test_checker_fix_migrates_foreign_dirs(tmp_path):
    checker = _load_checker()
    proj = _make_project(str(tmp_path), name="都市_作品_fix00fix00fx")
    _inject_foreign_dirs(proj)

    before = checker.check_project(proj)
    before_codes = {e["code"] for e in before["errors"]}
    assert "E_FOREIGN_DIR" in before_codes
    assert "E_NUMBER_COLLISION" in before_codes
    assert "E_SETTING_JUNK" in before_codes
    assert not before["ok"]

    assert checker.main([proj, "--fix"]) == 0, "--fix 迁移后工程应复检通过"
    _assert_foreign_dirs_migrated(proj)


def test_checker_fix_merges_legacy_02_setting_without_overwrite(tmp_path):
    checker = _load_checker()
    proj = _make_project(str(tmp_path), name="都市_作品_legacy020202")
    legacy = os.path.join(proj, "02_设定")
    current = os.path.join(proj, "03_设定")
    os.makedirs(legacy, exist_ok=True)
    os.makedirs(current, exist_ok=True)
    with open(os.path.join(legacy, "创作指导包.json"), "w", encoding="utf-8") as f:
        f.write('{"source":"legacy"}')
    with open(os.path.join(current, "创作指导包.json"), "w", encoding="utf-8") as f:
        f.write('{"source":"current"}')
    with open(os.path.join(legacy, "临时铁律.json"), "w", encoding="utf-8") as f:
        f.write('{"genres":{}}')

    report = checker.fix_project(proj)

    assert not os.path.exists(legacy)
    with open(os.path.join(current, "创作指导包.json"), encoding="utf-8") as f:
        assert f.read() == '{"source":"current"}'
    with open(os.path.join(current, "临时铁律.json"), encoding="utf-8") as f:
        assert f.read() == '{"genres":{}}'
    rescued = [name for name in os.listdir(current) if "conflict" in name and name.endswith(".json")]
    assert len(rescued) == 1
    assert any(item["from"] == "02_设定" and item["to"] == "03_设定" for item in report["moved"])
