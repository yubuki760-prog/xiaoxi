"""F12 分章字数参数化 + 夸张守卫（用户新口径）RED 测试。

口径（2026-12-03 用户钦定）：
① 每章字数不卡 ±30% 带，只防"夸张值"——超过 min(1.5×words_per_chapter, 4000) 才干预；
② SmartChapterSplitter 接受 words_per_chapter 参数作理想字数，替代 3000 硬编码。
"""

from core.smart_chapter_splitter import SmartChapterSplitter


class TestWordsPerChapterParam:
    def test_words_per_chapter_drives_chapter_count(self):
        """理想字数由参数决定：8000 字 / 理想 2000 → 4 章（旧硬编码 3000 给 3 章）。"""
        splitter = SmartChapterSplitter(words_per_chapter=2000)
        assert splitter.words_per_chapter == 2000
        assert splitter.calculate_optimal_chapter_count(8000) == 4

    def test_default_ideal_kept(self):
        """不传参数时沿用 3000 理想值。"""
        splitter = SmartChapterSplitter()
        assert splitter.words_per_chapter == 3000

    def test_invalid_param_falls_back(self):
        """非法参数（None/0/字符串）回退默认 3000，不崩。"""
        for bad in (None, 0, -5, "abc"):
            splitter = SmartChapterSplitter(words_per_chapter=bad)
            assert splitter.words_per_chapter == 3000


class TestExaggerationGuard:
    def test_small_chapters_not_force_merged(self):
        """不卡下限带：两个 1200 字小章不强制合并（旧代码 <2000 会合并成 1 章）。"""
        splitter = SmartChapterSplitter(words_per_chapter=2000)
        content = "a" * 1200 + "\n\n" + "b" * 1200
        splits = splitter.split_into_chapters(content, target_count=2)
        assert len(splits) == 2, f"小章被强制合并: {[(s.word_count) for s in splits]}"

    def test_normal_variation_untouched(self):
        """2800 字/章（2000 目标的 +40%）未达夸张线（3000），不干预。"""
        splitter = SmartChapterSplitter(words_per_chapter=2000)
        content = "a" * 2800 + "\n\n" + "b" * 2800
        splits = splitter.split_into_chapters(content, target_count=2)
        assert len(splits) == 2
        assert all(s.word_count <= splitter.exaggeration_limit for s in splits)

    def test_exaggerated_chapter_gets_split(self):
        """3600 字/章 > 夸张线 min(1.5×2000,4000)=3000 → 干预拆分（旧代码 4000 带内不拆）。"""
        splitter = SmartChapterSplitter(words_per_chapter=2000)
        content = "a" * 3600 + "\n\n" + "b" * 3600
        splits = splitter.split_into_chapters(content, target_count=2)
        assert all(s.word_count <= splitter.exaggeration_limit for s in splits), \
            f"夸张章未被拆分: {[(s.word_count) for s in splits]}"

    def test_hard_cap_4000_for_large_ideal(self):
        """理想 3000 时夸张线 = min(4500, 4000) = 4000（硬顶生效）。"""
        splitter = SmartChapterSplitter(words_per_chapter=3000)
        assert splitter.exaggeration_limit == 4000

    def test_exaggeration_limit_for_2000(self):
        """理想 2000 时夸张线 = 3000（约 1.5×目标）。"""
        splitter = SmartChapterSplitter(words_per_chapter=2000)
        assert splitter.exaggeration_limit == 3000


class TestGuidance:
    def test_guidance_uses_words_per_chapter(self):
        """字数指导的理想值跟随参数，不再硬编码 3000。"""
        splitter = SmartChapterSplitter(words_per_chapter=2000)
        guidance = splitter.get_word_count_guidance({})
        assert guidance["target_ideal"] == 2000
