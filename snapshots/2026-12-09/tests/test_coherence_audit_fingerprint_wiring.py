"""连贯性审计指纹接线护栏（断链家族 #4：调用侧方法名错配死守卫）。

2026-10-07 修复断链家族 #4：core/coherence_audit_scheduler.py 三处
（_audit_neighbor_coherence / _audit_recent_coherence / _audit_full_coherence）
调用 `build_fingerprint(content, chapter_num)`，但 NarrativeCoherenceEngine
的真实契约方法是 `extract_chapter_fingerprint(content, chapter_num, context, ...)`。
hasattr 守卫恒 False → 永远走 else 造空壳 ChapterFingerprint（特征字段全空）
→ 8 维度连贯性检查喂空数据空跑 → 指纹缓存全是空壳 → 回路饿死。

本文件锁定：
1. 审计缓存的指纹必须是真实特征（word_count/character_mentions 等非空壳）；
2. check_coherence 必须收到真实特征指纹（cur 与 prev 都非空壳）；
3. 生产代码禁 `build_fingerprint` 错名与 hasattr 静默守卫（自检 getsource）。
"""

import inspect

import core.coherence_audit_scheduler as cas
from core.narrative_coherence_engine import (
    ForeshadowingEntry,
    NarrativeCoherenceEngine,
)

CH1 = (
    "林晚秋站在青石桥头，望着远去的商队，心中五味杂陈。"
    "她握紧了祖父留下的玉佩，决定今夜就动身前往北境。"
    "赵掌柜在茶楼二层远远看着她，没有出声。"
)
CH2 = (
    "次日清晨，林晚秋已经走出三十里。官道两旁的枫叶红得像火，"
    "她在驿站里听说北境下了今年第一场雪。"
)


def _engine():
    return NarrativeCoherenceEngine()


def _record():
    return cas.AuditRecord(chapter_num=2, level=cas.AuditLevel.LIGHT)


def test_neighbor_audit_uses_real_fingerprint():
    """相邻章审计缓存的指纹必须带真实特征，不得空壳。

    （角色提及来自 context.characters 角色表匹配——生产形态。）
    """
    engine = _engine()
    sched = cas.CoherenceAuditScheduler(enabled=True)
    sched._coherence_engine = engine
    ctx = {"characters": ["林晚秋", "赵掌柜"]}

    sched._audit_neighbor_coherence(CH1, 1, ctx, _record())
    sched._audit_neighbor_coherence(CH2, 2, ctx, _record())

    fp1 = sched._fingerprints.get(1)
    fp2 = sched._fingerprints.get(2)
    assert fp1 is not None and fp2 is not None
    assert fp1.word_count > 0, f"指纹必须从内容提取字数，实际 {fp1.word_count}"
    assert fp2.word_count > 0
    assert fp1.character_mentions, "指纹必须提取角色提及"
    assert fp2.character_mentions


def test_neighbor_audit_checks_with_real_fingerprints():
    """check_coherence 必须收到真实特征指纹（cur 与 prev 均非空壳）。"""
    engine = _engine()
    captured = {}
    # 先绑定原方法再覆盖：否则 spy 内 engine.check_coherence 指向自身 → 自递归
    # （RecursionError 被审计侧 except 吞掉，末断言此前靠 score_coherence 默认值假过）。
    real_check = engine.check_coherence

    def _spy_check(current_fingerprint, previous_fingerprints=None, world_rules=None):
        captured["cur"] = current_fingerprint
        captured["prev"] = previous_fingerprints
        return real_check(
            current_fingerprint=current_fingerprint,
            previous_fingerprints=previous_fingerprints,
            world_rules=world_rules,
        )

    sched = cas.CoherenceAuditScheduler(enabled=True)
    sched._coherence_engine = engine
    sched._coherence_engine.check_coherence = _spy_check

    sched._audit_neighbor_coherence(CH1, 1, {}, _record())
    rec = _record()
    sched._audit_neighbor_coherence(CH2, 2, {}, rec)

    assert "cur" in captured, "第二章审计必须真实调用 check_coherence"
    assert captured["cur"].word_count > 0, "当前指纹必须带真实特征"
    prevs = captured["prev"] or []
    assert prevs and prevs[0].word_count > 0, "前序指纹必须带真实特征"
    assert rec.score_coherence >= 0.0


def test_foreshadowing_history_string_chapters_do_not_break_report_sorting():
    entry = ForeshadowingEntry.from_dict({
        "id": "fs_1",
        "description": "旧版本保存的伏笔",
        "planted_chapter": "12",
        "resolved_chapter": "18",
        "priority": 5,
    })
    assert entry.planted_chapter == 12
    assert entry.resolved_chapter == 18

    engine = _engine()
    engine._foreshadowing_registry[entry.id] = entry
    unresolved = engine._get_unresolved_foreshadowing(20)
    assert unresolved[0]["planted_chapter"] == 12


def test_imported_fingerprint_string_chapter_is_normalized_for_guidance():
    engine = _engine()
    engine.import_state({
        "fingerprints": {"20": {"chapter_num": "20"}},
        "foreshadowing_registry": {
            "fs_1": {
                "id": "fs_1",
                "description": "旧版本保存的伏笔",
                "planted_chapter": "12",
            },
        },
    })

    fingerprint = engine._fingerprints[20]
    assert fingerprint.chapter_num == 20
    prompt = engine.generate_continuity_prompt(fingerprint)
    assert "未回收的伏笔" in prompt
    assert "旧版本保存的伏笔" in prompt


def test_history_integer_fields_handle_none_and_chapter_suffix():
    from core.narrative_coherence_engine import ChapterFingerprint, CharacterState

    assert ChapterFingerprint.from_dict({"chapter_num": "20章", "word_count": "120"}).chapter_num == 20
    assert ChapterFingerprint.from_dict({"chapter_num": None}).chapter_num == 0
    assert CharacterState.from_dict({"last_seen_chapter": "8"}).last_seen_chapter == 8
    unresolved = ForeshadowingEntry.from_dict({
        "planted_chapter": "12", "resolved_chapter": None,
        "priority": "8", "max_chapters_before_resolve": "30",
    })
    assert unresolved.planted_chapter == 12 and unresolved.resolved_chapter is None
    assert unresolved.priority == 8 and unresolved.max_chapters_before_resolve == 30
    assert ChapterFingerprint.from_dict({"chapter_num": "未知"}).chapter_num == 0


def test_fingerprint_nested_legacy_foreshadowing_numbers_are_normalized():
    from core.narrative_coherence_engine import ChapterFingerprint

    previous = ChapterFingerprint.from_dict({
        "chapter_num": "12",
        "foreshadowing_planted": [{
            "id": "fs_old",
            "description": "旧状态内嵌伏笔",
            "planted_chapter": "12章",
            "max_chapters_before_resolve": "5",
        }],
    })
    current = ChapterFingerprint(chapter_num=20)
    result = _engine().check_coherence(current, [previous])
    assert result.coherence_score < 100
    assert any(issue.get("foreshadowing_id") == "fs_old" for issue in result.issues)

    direct = ChapterFingerprint(
        chapter_num="20",
        foreshadowing_planted=[{
            "id": "fs_direct", "description": "直接构造的旧数据",
            "planted_chapter": "12", "max_chapters_before_resolve": "5",
        }],
    )
    direct_result = _engine().check_coherence(ChapterFingerprint(chapter_num="20"), [direct])
    assert any(issue.get("foreshadowing_id") == "fs_direct" for issue in direct_result.issues)
    from core.narrative_coherence_engine import _nce_cp_foreshadowing_lines
    prompt_lines = _nce_cp_foreshadowing_lines(
        [{"planted_chapter": "12", "description": "直接构造"}], "20", 10,
    )
    assert any("已8章" in line for line in prompt_lines)


def test_audit_source_has_no_silent_name_mismatch_guard():
    """审计源码禁 build_fingerprint 错名与 hasattr 静默守卫。

    （打地鼠标注——绕过即失败；指纹契约名 extract_chapter_fingerprint。）
    """
    src = inspect.getsource(cas)
    assert "build_fingerprint" not in src, (
        "build_fingerprint 是不存在的契约名（真名 extract_chapter_fingerprint），"
        "hasattr 守卫恒 False 必然空壳指纹"
    )
    assert "hasattr(self._coherence_engine" not in src, (
        "禁对 _coherence_engine 用 hasattr 静默守卫；"
        "契约方法直接调用，异常收敛为降级记录"
    )
