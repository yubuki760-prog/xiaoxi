"""上章摘要必须区分正文片段、显式事实摘要与待重建投影。"""

def _accepted_project(tmp_path, summary: str, provenance: str = ""):
    import hashlib
    import json

    chapter_dir = tmp_path / "02_章节" / "第002章"
    chapter_dir.mkdir(parents=True)
    opening = "窗外的雨声覆盖了旧物修复工作室里的每一次呼吸。" * 8
    ending = "她把芯片交给联系人，并确认安全局内鬼已经锁定。"
    body = opening + "\n\n" + ending
    (chapter_dir / "正文.md").write_text(body, encoding="utf-8")
    record = {
        "content_hash": hashlib.sha256(body.encode("utf-8")).hexdigest(),
        "summary": summary,
    }
    if provenance:
        record["summary_provenance"] = provenance
    (chapter_dir / "chapter_002.json").write_text(
        json.dumps(record, ensure_ascii=False), encoding="utf-8",
    )
    return body


def test_body_prefix_is_not_verified_fact_even_with_matching_hash(tmp_path):
    from core.chapter_continuity_brief import render_previous_chapter_brief

    excerpt = "窗外的雨声覆盖了旧物修复工作室里的每一次呼吸。" * 3 + "…"
    body = _accepted_project(tmp_path, excerpt)
    block = render_previous_chapter_brief(
        {"last_chapter_ending": body[-800:]},
        project_dir=str(tmp_path), previous=2,
    )
    assert "已核对 hash 的上章摘要" not in block
    assert "已核对 hash 的上章事实摘要" not in block
    assert "上章末尾短线索" in block
    assert "她把芯片交给联系人" in block
    assert "窗外的雨声覆盖了" not in block


def test_explicit_actual_summary_is_distinguished_from_hash_match(tmp_path):
    from core.chapter_continuity_brief import render_previous_chapter_brief

    body = _accepted_project(
        tmp_path, "她交出芯片并确认内鬼身份。", "actual_chapter_summary",
    )
    block = render_previous_chapter_brief(
        {"last_chapter_ending": body[-800:]},
        project_dir=str(tmp_path), previous=2,
    )
    assert "已核对 hash 的上章事实摘要" in block
    assert "她交出芯片并确认内鬼身份" in block


def test_outline_summary_without_actual_provenance_is_not_injected_as_fact(tmp_path):
    from core.chapter_continuity_brief import render_previous_chapter_brief

    body = _accepted_project(tmp_path, "本章计划：主角核实旧案并与举报人碰面。")
    block = render_previous_chapter_brief(
        {"last_chapter_ending": body[-360:]},
        project_dir=str(tmp_path), previous=2,
    )
    assert "本章计划" not in block
    assert "已核对 hash 的上章摘要" not in block
    assert "已核对 hash 的上章事实摘要" not in block
    assert "上章末尾短线索" in block


def test_cas_outline_summary_without_actual_status_is_not_injected(tmp_path):
    import hashlib
    import json

    from core.chapter_continuity_brief import render_previous_chapter_brief

    body = _accepted_project(tmp_path, "正式摘要")
    digest = hashlib.sha256(body.encode("utf-8")).hexdigest()
    state_path = tmp_path / "02_章节" / "第002章" / "system" / "state.json"
    state_path.parent.mkdir(parents=True)
    state_path.write_text(json.dumps({
        "accepted_hash": digest,
        "effects": {"event-1": {
            "content_hash": digest,
            "effect": {"event_payload": {
                "content_summary": "章纲计划：下一章揭露身份。",
                "summary_status": "unverified_source",
            }},
        }},
    }), encoding="utf-8")
    block = render_previous_chapter_brief(
        {"last_chapter_ending": body[-360:]},
        project_dir=str(tmp_path), previous=2,
    )
    assert "章纲计划" not in block
    assert "上章末尾短线索" in block

    payload = json.loads(state_path.read_text(encoding="utf-8"))
    payload["effects"]["event-1"]["effect"]["event_payload"].update({
        "content_summary": "她交出芯片并确认内鬼身份。",
        "summary_status": "actual_chapter_summary",
    })
    state_path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    actual_block = render_previous_chapter_brief(
        {"last_chapter_ending": body[-360:]},
        project_dir=str(tmp_path), previous=2,
    )
    assert "已核对 hash 的上章事实摘要" in actual_block
    assert "她交出芯片并确认内鬼身份" in actual_block


def test_recap_cast_does_not_guess_fragments_without_authoritative_names():
    from core.chapter_persistence_service import generate_recap

    recap = generate_recap(
        "沈砚秋看着窗外的雨点砸在铁皮屋顶上，仪器发出低频嗡鸣。",
        "窗外的狂暴雨点砸在工作室生锈的铁皮屋顶上。",
        None,
    )
    assert "窗外" not in recap.split("【出场人物】", 1)[1].split("【前文遗留】", 1)[0]
    assert "狂暴" not in recap
    assert "未识别" in recap


def test_persistence_entry_sanitizes_body_excerpt_summary(tmp_path, monkeypatch):
    from core.chapter_persistence_service import ChapterPersistenceSubscriber

    subscriber = ChapterPersistenceSubscriber.__new__(ChapterPersistenceSubscriber)
    subscriber.active = True
    subscriber.project_path = str(tmp_path)
    monkeypatch.setattr(subscriber, "_preflight_event", lambda *_args: "ok")
    monkeypatch.setattr(subscriber, "_accepted_content_write_guard", lambda *_args: "")
    captured = {}

    def capture(data, **kwargs):
        captured["data"] = data
        captured.update(kwargs)
        return True

    monkeypatch.setattr(subscriber, "_persist_accepted_event", capture)
    body = "沈砚秋拆开芯片。" * 30
    excerpt = body[:150] + "…"
    assert subscriber.on_chapter_generated(
        chapter_num=1, content=body, content_summary=excerpt,
        quality={"passed": True},
    )
    assert captured["summary"] == ""
    assert captured["data"]["summary_status"] == "content_excerpt_pending_rebuild"


def test_hash_mismatch_does_not_restore_unverified_recap_summary():
    from core.chapter_persistence_service import generate_recap, sanitize_chapter_summary

    summary, status = sanitize_chapter_summary(
        "本章正文", "独立但未核实的概括", "", "stale-hash",
    )
    recap = generate_recap("本章正文", summary, None, summary_status=status)

    assert status == "unverified_source"
    assert "独立但未核实的概括" not in recap
    assert "本章摘要未生成" in recap


def test_hash_matched_outline_summary_does_not_become_recap_fact():
    from core.chapter_persistence_service import generate_recap

    recap = generate_recap(
        "沈砚秋拆开芯片。",
        "章纲计划：沈砚秋与举报人交换证据。",
        ["沈砚秋"], summary_status="hash_matched_summary",
    )
    assert "章纲计划" not in recap
    assert "本章摘要未生成" in recap
    assert "本章伏笔投影待重建" in recap


def test_actual_label_cannot_bypass_excerpt_check():
    from core.chapter_persistence_service import sanitize_chapter_summary

    body = "沈砚秋拆开芯片并确认内鬼身份。" * 12
    summary, status = sanitize_chapter_summary(
        body, body[:120], "actual_chapter_summary",
    )

    assert summary == ""
    assert status == "content_excerpt_pending_rebuild"
