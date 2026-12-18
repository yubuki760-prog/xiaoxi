"""阶段3：剧情弧"三不固定"灵活性 + 开篇引擎弧级集成 测试（TDD RED→GREEN）。

需求红线（用户原话）：
- 剧情不能固定内容密度
- 不能固定生成的字数
- 不能固定章节的数目
- 让筱溪生成的时候自由判断
同时：非首弧不能完全无质量指导（降级为留存指导），首弧必须有开篇五大铁律。
"""
from core.chapter_generator import ChapterGenerator
from core.plot_arc_generator import PlotArcGenerator


def _gen() -> PlotArcGenerator:
    return PlotArcGenerator(ChapterGenerator())


def _plan(**kw):
    base = {"title": "测试书", "genre": "玄幻", "style": "自然流畅",
            "words_per_chapter": 2000, "core_details": ["设定一"], "main_character": "林玄"}
    base.update(kw)
    return base


def _fake_text(paragraphs: int = 6, chars_per_para: int = 1200) -> str:
    """构造无网络假正文：带自然段落，供分章器切分。"""
    para = "他抬眼望向远处的山门，云雾翻涌之间，剑光如虹。" \
           "少女立在石阶尽头，衣袂被风卷起，回头一笑，说道：你终于来了。" \
           "话音落下，四周的灵气骤然震荡开来，仿佛回应着她的声音。"
    para = (para * ((chars_per_para // len(para)) + 1))[:chars_per_para]
    return "\n\n".join(f"{para}" for _ in range(paragraphs))


def _install_fake_llm(monkeypatch, text: str = None, per_call: int = 3000):
    """替换续写LLM为假实现，并令冷却为空操作（测试提速）。"""
    calls = {"n": 0}

    def fake_llm(self, prompt, task_plan):
        calls["n"] += 1
        if text is not None:
            return text
        return _fake_text(paragraphs=3, chars_per_para=per_call)

    monkeypatch.setattr(PlotArcGenerator, "_call_llm_for_continuation", fake_llm)
    import core.config as cfg
    monkeypatch.setattr(cfg, "_apply_llm_cooldown", lambda *a, **k: None, raising=False)
    # 首段钩子修复器内部自带LLM调用路径，测试中一并短路（避免触网络红线）
    try:
        import core.first_paragraph_hook_engine as fphe
        monkeypatch.setattr(
            fphe.FirstParagraphHookFixer, "fix_first_paragraph",
            lambda self, **kw: {"success": False, "issues": ["测试环境跳过"], "original_score": 0},
        )
    except Exception:
        pass
    return calls


class TestArcFlexibility:
    """三不固定：字数/密度/章数均不写死。"""

    def test_target_words_adaptive_not_fixed_12000(self):
        """目标字数随大纲事件量自适应，而不是固定12000。"""
        g = _gen()
        few = {"summary": "主角出山", "key_events": ["事件一主角出山遇到仇家", "事件二主角出山遇到仇家"]}
        many = {"summary": "主角出山", "key_events": [f"事件{i}主角出山遇到仇家埋伏" for i in range(8)]}
        w_few = g._estimate_arc_target_words(few)
        w_many = g._estimate_arc_target_words(many)
        assert w_few != 12000 or w_many != 12000, "字数目标不能两个都等于旧固定值12000"
        assert w_many > w_few, "事件越多目标字数应越多（密度自适应）"
        assert 4000 <= w_few <= 30000, "估算应有上下限保护"

    def test_generate_without_target_words_uses_adaptive(self, monkeypatch):
        """不传 target_total_words 时按大纲自适应，且允许剧情自然收束（不硬凑字数）。"""
        _install_fake_llm(monkeypatch)
        g = _gen()
        arc = {"summary": "主角出山历练，遭遇伏击后反杀。",
               "key_events": ["主角出山遇到仇家埋伏", "主角反杀仇家扬名", "主角被宗门长老看中"]}
        result = g.generate_plot_arc(_plan(), arc, start_chapter_num=1)
        assert result.success, f"生成应成功: {result.issues}"
        # 不固定章数：只验证章号连续、内容完整，不锁死具体章数
        assert len(result.chapters) >= 1
        assert "\n\n".join(result.chapters) == result.content

    def test_word_target_in_prompt_is_soft_range(self):
        """字数目标是软性参考区间，不是硬指标（给筱溪自由判断空间）。"""
        g = _gen()
        prompt = g._build_continuation_prompt(
            task_plan=_plan(), arc_outline={"summary": "推进剧情"},
            existing_content="", remaining_events=["事件一"], target_words=6000,
            previous_context="", iteration=1,
        )
        assert "开篇读者认知底线" in prompt
        target_line = next((line for line in prompt.splitlines() if "本次续写目标" in line), "")
        assert target_line, "prompt必须包含本次续写目标行"
        assert "参考" in target_line, "字数目标必须在目标行内标注为参考（软区间）"
        assert "必须写满" not in prompt and "不得少于" not in prompt, "禁止硬性字数措辞"

    def test_beat_contract_allows_consequence_scene_after_previous_event(self):
        g = _gen()
        prompt = g._build_continuation_prompt(
            task_plan=_plan(start_chapter=3, chapter_num=3),
            arc_outline={"summary": "推进剧情"},
            existing_content="", remaining_events=["门外调查员定性非法持有"],
            target_words=2500, previous_context="", iteration=1,
            current_beat={"text": "门外调查员定性非法持有", "goal": "冲突"},
        )
        assert "已在前章发生" in prompt
        assert "后果与尚未完成的处置" in prompt
        assert "不得为凑齐四个面向而重演" in prompt
        assert "新的阻碍、人物行动与结果变化" in prompt
        assert prompt.rfind("最高优先级的衔接事实") > prompt.rfind("【写作要求】")

    def test_explicit_single_chapter_request_cannot_split_into_out_of_range_chapter(self, monkeypatch):
        _install_fake_llm(monkeypatch, text=_fake_text(paragraphs=4, chars_per_para=1100))
        g = _gen()
        arc = {"summary": "单章完整事件", "key_events": ["事件一", "事件二"]}
        result = g.generate_plot_arc(
            _plan(), arc, start_chapter_num=2, target_total_words=2500,
            requested_chapters=1,
        )
        assert result.success
        assert len(result.chapters) == 1
        assert [c["chapter_num"] for c in result.chapter_splits] == [2]
        assert result.chapter_splits[0]["word_count"] > 4000

    def test_chapter_count_follows_actual_content(self, monkeypatch):
        """章数由实际生成字数决定（calculate_optimal_chapter_count），而非固定值。"""
        _install_fake_llm(monkeypatch, text=_fake_text(paragraphs=4, chars_per_para=2500))
        g = _gen()
        arc = {"summary": "一段较长的剧情推进，包含多场战斗与转折。",
               "key_events": ["事件一" * 20, "事件二" * 20, "事件三" * 20]}
        result = g.generate_plot_arc(_plan(), arc, start_chapter_num=5,
                                     target_total_words=9000)
        assert result.success
        nums = [c["chapter_num"] for c in result.chapter_splits]
        assert nums == list(range(5, 5 + len(result.chapters))), "章号必须从start_chapter_num连续"
        assert len(result.chapters) == len(result.chapter_splits)


class TestArcOpeningIntegration:
    """开篇引擎弧级集成：首弧铁律/详细指导，非首弧留存指导。"""

    def test_first_arc_uses_same_non_template_contract_as_single_chapter(self):
        """首弧与普通路径一致：短认知契约，不叠加已停用的五大铁律/详细模板。"""
        g = _gen()
        prompt = g._build_continuation_prompt(
            task_plan=_plan(start_chapter=1, chapter_num=1),
            arc_outline={"summary": "开篇剧情"}, existing_content="",
            remaining_events=["事件一"], target_words=6000, previous_context="", iteration=1,
        )
        assert "开篇读者认知底线" in prompt
        assert "V20.6 开篇五大铁律" not in prompt
        assert "开篇详细参考" not in prompt

    def test_first_arc_has_same_reader_cognition_identity_contract(self):
        g = _gen()
        plan = _plan(start_chapter=1, chapter_num=1, main_character="沈砚秋",
                     main_character_pronoun="她", narrative_pov="第三人称限知",
                     world_type="近未来都市旧物修复")
        prompt = g._build_continuation_prompt(
            task_plan=plan, arc_outline={"summary": "开篇剧情"}, existing_content="",
            remaining_events=["事件一"], target_words=2500, previous_context="", iteration=1,
        )
        assert "开篇读者认知底线" in prompt
        assert "沈砚秋" in prompt and "她" in prompt
        assert "第三人称限知" in prompt and "旧物修复" in prompt

    def test_non_first_arc_no_iron_rules_but_retention(self):
        """非首弧：不注入开篇铁律，但必须给留存指导（不能裸奔）。"""
        g = _gen()
        prompt = g._build_continuation_prompt(
            task_plan=_plan(start_chapter=10, chapter_num=10),
            arc_outline={"summary": "中段剧情"}, existing_content="",
            remaining_events=["事件一"], target_words=6000, previous_context="", iteration=1,
        )
        assert "V20.6 开篇五大铁律" not in prompt
        assert "留存" in prompt, "非首弧必须注入留存/节奏指导"

    def test_continuation_iteration_no_opening_blocks(self):
        """续写轮次（iteration>1）不再重复开篇块。"""
        g = _gen()
        prompt = g._build_continuation_prompt(
            task_plan=_plan(start_chapter=1, chapter_num=1),
            arc_outline={"summary": "开篇剧情"}, existing_content="已写的前文内容" * 50,
            remaining_events=["事件一"], target_words=6000, previous_context="", iteration=2,
        )
        assert "V20.6 开篇五大铁律" not in prompt
        assert "开篇详细参考" not in prompt


class TestFromOutlineManagerAdapter:
    """outline_manager 大纲 → 剧情弧列表 适配器。"""

    def _traditional_outline(self):
        return {
            "title": "书", "flexible_outline": True,
            "chapters": [
                {"chapter_num": i, "title": f"第{i}章", "summary": f"第{i}章主角出山遇到仇家埋伏并反杀扬名"}
                for i in range(1, 6)
            ],
            "volumes": [],
        }

    def _volume_only_outline(self):
        return {
            "title": "书", "volume_only": True, "chapters": [],
            "volumes": [{
                "vol": 1, "volume_name": "第一卷", "core_goal": "主角出山立足",
                "estimated_chapters": 5,
                "chapters": [
                    {"chapter_num": i, "title": f"第{i}章", "summary": f"第{i}章主角出山遇到仇家埋伏并反杀扬名"}
                    for i in range(1, 6)
                ],
            }],
        }

    def test_traditional_outline_to_arcs(self):
        arcs = PlotArcGenerator.from_outline_manager(self._traditional_outline(), volume_num=1)
        assert arcs, "传统大纲必须能转出剧情弧"
        covered = []
        for arc in arcs:
            assert arc.get("summary"), "每个弧必须有summary"
            assert arc.get("key_events"), "每个弧必须有事件点"
            covered.extend(arc.get("chapter_span", []))
        # 章节覆盖完整、连续（弧数与每弧章数不固定——三不固定）
        assert covered == list(range(1, 6)), "章号必须完整连续覆盖1..5"

    def test_volume_only_outline_to_arcs(self):
        arcs = PlotArcGenerator.from_outline_manager(self._volume_only_outline(), volume_num=1)
        assert arcs, "仅分卷大纲必须能转出剧情弧"
        covered = []
        for arc in arcs:
            assert arc.get("key_events"), "每个弧必须有事件点"
            covered.extend(arc.get("chapter_span", []))
        assert covered == list(range(1, 6))

    def test_arc_density_not_fixed(self):
        """弧的切分密度不固定：事件少则弧少，事件多则弧多，每弧事件数1..5自由聚簇。"""
        few = {"chapters": [{"chapter_num": 1, "summary": "主角出山遇到仇家埋伏"},
                            {"chapter_num": 2, "summary": "主角反杀仇家扬名"}], "volumes": []}
        many = {"chapters": [{"chapter_num": i, "summary": f"第{i}章主角出山遇到仇家埋伏并反杀"}
                             for i in range(1, 13)], "volumes": []}
        arcs_few = PlotArcGenerator.from_outline_manager(few, volume_num=1)
        arcs_many = PlotArcGenerator.from_outline_manager(many, volume_num=1)
        assert len(arcs_many) >= len(arcs_few), "事件多应产生更多弧（密度自适应）"
        for arc in arcs_many:
            assert 1 <= len(arc.get("key_events", [])) <= 5


def _spans(arcs):
    return [a.get("chapter_span") for a in arcs]


class TestArcClusteringHeuristics:
    """P0/P1 修复：主题词 bigram 化、IDF 恒定词停用、近窗防雪球、
    事件粒度统一、异构数据容错、重章号重编、调用路径留痕。"""

    def test_same_storyline_punctuation_variation_kept_together(self):
        """P0-1：同一宗门线仅句式/标点不同（共享'宗门试炼''林云'）不得被误切。
        章1 带 2 个显式事件使旧判据门槛（弧内≥2 事件）生效：旧整串匹配零重叠必切，
        新字符 bigram 匹配能识别子串共享而同弧。"""
        outline = {"chapters": [
            {"chapter_num": 1, "key_events": ["林云参加宗门试炼", "夺得头筹归来"]},
            {"chapter_num": 2, "summary": "宗门试炼结束之后，林云回山养伤"},
        ], "volumes": []}
        assert _spans(PlotArcGenerator.from_outline_manager(outline)) == [[1, 2]]

    def test_constant_protagonist_name_does_not_glue_unrelated_chapters(self):
        """P0-1：主角名每章恒定（IDF 停用），三个无关主题必须能切开。"""
        outline = {"chapters": [
            {"chapter_num": 1, "title": "林云", "key_events": ["宗门大比开始"]},
            {"chapter_num": 2, "title": "林云", "key_events": ["朝堂政争展开"]},
            {"chapter_num": 3, "title": "林云", "key_events": ["边关战事爆发"]},
        ], "volumes": []}
        arcs = PlotArcGenerator.from_outline_manager(outline)
        assert len(arcs) >= 2, "恒定主角名不应把三个无关主题黏成单弧"
        covered = [n for a in arcs for n in a["chapter_span"]]
        assert covered == [1, 2, 3]

    def test_constant_motif_idf_removed_and_recent_window_cuts(self):
        """P0-1+P1-5：炼丹线 1-3 章 bigram 桥接充分而同弧；章 4 转朝堂切弧；
        章 5 虽与早期章共享'炼丹大会'，但比较基准是最近两章（全弧雪球已破除），
        早期词不得把它黏回朝堂弧。"""
        outline = {"chapters": [
            {"chapter_num": 1, "summary": "炼丹大会初启盛典弟子齐聚", "key_events": ["初启"]},
            {"chapter_num": 2, "summary": "炼丹大会继续进行弟子试炼", "key_events": ["继续"]},
            {"chapter_num": 3, "summary": "弟子试炼途中边关战报传来", "key_events": ["试炼"]},
            {"chapter_num": 4, "summary": "朝堂震动政争激烈", "key_events": ["朝堂震动", "政争激烈"]},
            {"chapter_num": 5, "summary": "炼丹大会重开长老论功", "key_events": ["重开"]},
        ], "volumes": []}
        assert _spans(PlotArcGenerator.from_outline_manager(outline)) == [[1, 2, 3], [4], [5]]

    def test_structured_key_events_dict_not_crash(self):
        """P0-2：key_events 为结构化 dict（旧大纲/外部导入）时不得 TypeError 炸穿。"""
        outline = {"chapters": [
            {"chapter_num": 1, "key_events": [{"event": "结构化事件内容"}]},
        ], "volumes": []}
        arcs = PlotArcGenerator.from_outline_manager(outline)
        assert arcs and arcs[0]["key_events"]
        assert any("结构化事件内容" in str(e) for e in arcs[0]["key_events"])

    def test_duplicate_chapter_nums_renumbered_and_clustered_normally(self):
        """P0-3：重复章号按位置强制重编号，正常聚簇（而非全书并单弧的静默兜底）。"""
        outline = {"chapters": [
            {"chapter_num": 1, "key_events": ["甲一", "甲二", "甲三", "甲四", "甲五"]},
            {"chapter_num": 2, "key_events": ["乙一", "乙二", "乙三", "乙四", "乙五"]},
            {"chapter_num": 2, "key_events": ["丙一", "丙二", "丙三", "丙四", "丙五"]},
            {"chapter_num": 4, "key_events": ["丁一", "丁二", "丁三", "丁四", "丁五"]},
        ], "volumes": []}
        arcs = PlotArcGenerator.from_outline_manager(outline)
        assert len(arcs) == 4, "重章号修复后应按预算正常切成四弧，而非兜底单弧"
        assert [n for a in arcs for n in a["chapter_span"]] == [1, 2, 3, 4]

    def test_synthetic_events_split_by_punctuation_unified_granularity(self):
        """P1-4：无 key_events 时 summary 按句读切多事件，与显式事件粒度统一。"""
        sent = "宗门试炼初开场，弟子云集较武技，长老登台宣规矩，头筹可得丹药赏，林云暗中立誓言"
        outline = {"chapters": [
            {"chapter_num": i, "summary": sent} for i in range(1, 7)
        ], "volumes": []}
        arcs = PlotArcGenerator.from_outline_manager(outline)
        assert len(arcs) == 6, "每章合成 5 事件时预算必须逐章切弧（旧逻辑每章 1 事件只切 2 弧）"

    def test_arc_routing_probe_traces_adapter_error(self, monkeypatch):
        """P0-2：探测路径适配器异常时必须留痕，不得静默回退单章路径。"""
        from core.ai_controller_helpers import AIControllerHelperMixin

        traced = []
        monkeypatch.setattr(
            "core.fallback_trace.note_quiet_fallback",
            lambda *a, **k: traced.append(a),
        )

        class FakeGen:
            def from_outline_manager(self, outline, volume_num=1):
                raise RuntimeError("boom")

        class FakeOM:
            def get_outline(self, task_id):
                return {"chapters": [{"chapter_num": 1, "summary": "甲"}]}

        class Self:
            plot_arc_generator = FakeGen()
            outline_manager = FakeOM()

        result = AIControllerHelperMixin._should_generate_by_arc(Self(), {"task_id": "t"}, 1, 2)
        assert result is False
        assert traced, "适配器异常必须经 note_quiet_fallback 留痕"

    def test_arc_generate_path_traces_and_skips_on_adapter_error(self, monkeypatch):
        """P0-2：主路径适配器异常时留痕并走既有'跳过本批次'结构，不得炸穿批次。"""
        from core.ai_controller_helpers import AIControllerHelperMixin

        traced = []
        monkeypatch.setattr(
            "core.fallback_trace.note_quiet_fallback",
            lambda *a, **k: traced.append(a),
        )

        class FakeGen:
            def from_outline_manager(self, outline, volume_num=1):
                raise RuntimeError("boom")

        class FakeOM:
            def get_outline(self, task_id):
                return {"chapters": [{"chapter_num": 1, "summary": "甲"}]}

        class Self(AIControllerHelperMixin):
            plot_arc_generator = FakeGen()
            outline_manager = FakeOM()

        ret = AIControllerHelperMixin._generate_chapters_by_arc(
            Self(), {"task_id": "t"}, 1, 2,
        )
        assert ret.get("arc_chapters") == 0
        assert traced, "主路径适配器异常必须留痕"


class TestArcP2Polish:
    """P2 设计一致性增强：弧级 summary 概括、boundary_reason 留痕、空大纲留痕。"""

    def test_arc_summary_condensed_not_raw_concat(self):
        """P2-1：多章弧的 summary 必须是概括式（首章引子+末章收束，限长），
        不得是全部章 summary 的原文分号拼接（长弧时会冗余爆炸、稀释指导作用）。"""
        long_s = "林云在宗门试炼中遭遇埋伏，凭借新领悟的剑诀反杀强敌，随后被长老召见密谈" * 2
        outline = {"chapters": [
            {"chapter_num": 1, "key_events": ["试炼埋伏"], "summary": f"{long_s}，初胜"},
            {"chapter_num": 2, "key_events": ["试炼授勋"], "summary": f"{long_s}，授勋"},
        ], "volumes": []}
        arcs = PlotArcGenerator.from_outline_manager(outline)
        assert len(arcs) == 1, "同一剧情线应聚为单弧"
        summary = arcs[0]["summary"]
        assert summary, "弧 summary 必须非空"
        raw_concat_len = len(f"{long_s}，初胜；{long_s}，授勋")
        assert len(summary) < raw_concat_len, "概括后必须短于原文全拼接"
        assert len(summary) <= 140, "概括必须限长（约120字+省略号余量）"
        assert "林云" in summary, "概括必须保留首章主题引子"

    def test_boundary_reason_recorded_per_arc(self):
        """P2-2：每个弧必须带 boundary_reason：被预算切开的弧为 event_budget，
        自然收束的末弧为 final——切弧决策必须可回溯，不得静默。"""
        outline = {"chapters": [
            {"chapter_num": 1, "key_events": ["事件一甲", "事件二甲", "事件三甲"]},
            {"chapter_num": 2, "key_events": ["事件四甲", "事件五甲", "事件六甲"]},
            {"chapter_num": 3, "summary": "战后休整，众人各自疗伤"},
        ], "volumes": []}
        arcs = PlotArcGenerator.from_outline_manager(outline)
        assert len(arcs) >= 2, "事件预算超 5 必须切弧"
        for arc in arcs:
            assert arc.get("boundary_reason"), "每个弧必须记录 boundary_reason"
        assert arcs[-1]["boundary_reason"] == "final", "末弧必须是自然收束 final"
        assert any("budget" in a["boundary_reason"] for a in arcs[:-1]), \
            "被事件预算切开的弧必须标注 event_budget"

    def test_outline_stage_direction_echo_is_removed_from_prose(self):
        gen = PlotArcGenerator.__new__(PlotArcGenerator)
        raw = (
            "她冲进雨幕，积水溅上裤脚。\n\n"
            "雨水冲刷街道的细节描写：泥水混合着油污在积水中流淌，倒映着警灯。\n\n"
            "她沿着巷道继续向前。"
        )
        cleaned = gen._clean_generated_content(raw)
        assert "细节描写：" not in cleaned
        assert "泥水混合着油污" not in cleaned
        assert "她冲进雨幕" in cleaned
        assert "沿着巷道继续向前" in cleaned

    def test_empty_outline_traced_not_silent(self, monkeypatch):
        """P2-3：空大纲（无 chapters 无 volumes）返回空弧列表时必须留痕，
        不得静默返回——上游大纲缺失是异常信号，静默会让下游'零弧=逐章'的
        降级路径无法区分'正常短书'与'大纲丢失'。"""
        traced = []
        monkeypatch.setattr(
            "core.fallback_trace.note_quiet_fallback",
            lambda *a, **k: traced.append(a),
        )
        arcs = PlotArcGenerator.from_outline_manager({"title": "空书"})
        assert arcs == [], "空大纲应返回空弧列表"
        assert traced, "空大纲必须经 note_quiet_fallback 留痕"
