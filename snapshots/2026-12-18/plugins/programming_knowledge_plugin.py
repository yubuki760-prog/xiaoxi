"""编程知识联网插件。"""

from __future__ import annotations

from core.plugin_manager import Plugin
from core.programming_knowledge_hub import ProgrammingKnowledgeHub


class ProgrammingKnowledgePlugin(Plugin):
    name = "编程知识联网插件"
    description = "从公开 GitHub、技术博客、官方文档和网页中获取编程知识。"
    version = "1.0.0"
    author = "Xiaoxi"
    plugin_api_version = "2.0"

    def __init__(self, log_callback=None, hub=None):
        super().__init__(log_callback=log_callback)
        self.hub = hub or ProgrammingKnowledgeHub(log_callback=log_callback)

    def get_capabilities(self):
        return [
            {
                "action": "programming_knowledge.search",
                "description": "搜索公开编程知识源，例如 GitHub 仓库和公开网页。",
                "params_schema": {"query": "搜索关键词", "sources": "可选来源列表", "max_results": "最大结果数"},
                "semantic_context": {"supports_setting_ledger": False, "supports_task_plan": True, "risk_level": "network"},
            },
            {
                "action": "programming_knowledge.learn_url",
                "description": "学习一个公开网页 URL 并写入知识库。",
                "params_schema": {"url": "公开网页 URL"},
                "semantic_context": {"supports_setting_ledger": False, "supports_task_plan": True, "risk_level": "network"},
            },
            {
                "action": "programming_knowledge.learn_github_repo",
                "description": "读取公开 GitHub 仓库 README 并写入知识库。",
                "params_schema": {"owner": "仓库所有者", "repo": "仓库名"},
                "semantic_context": {"supports_setting_ledger": False, "supports_task_plan": True, "risk_level": "network"},
            },
        ]

    @staticmethod
    def _error(action: str, message: str) -> dict:
        return {"success": False, "action": action, "error": message}

    @staticmethod
    def _required_text(params: dict, field: str) -> str:
        value = params.get(field) or ""
        return value.strip() if isinstance(value, str) else ""

    def _search_params(self, params: dict) -> tuple[str, int, list[str] | None, str]:
        """返回 query/max_results/sources 或具体字段错误。"""
        query = self._required_text(params, "query") or self._required_text(params, "q")
        if not query:
            return "", 5, None, "query 不能为空"
        try:
            max_results = int(params.get("max_results") or 5)
        except (TypeError, ValueError):
            return "", 5, None, "max_results 必须是 1..20 的整数"
        if not 1 <= max_results <= 20:
            return "", 5, None, "max_results 必须是 1..20 的整数"
        sources = params.get("sources")
        if sources is None:
            return query, max_results, None, ""
        if not isinstance(sources, (list, tuple)) or any(
            not isinstance(source, str) or not source.strip() for source in sources
        ):
            return "", 5, None, "sources 必须是非空字符串列表"
        return query, max_results, list(sources), ""

    def execute(self, action, params):
        params = params or {}
        if action == "programming_knowledge.search":
            query, max_results, sources, error = self._search_params(params)
            if error:
                return self._error(action, error)
            items = self.hub.search(query, sources=sources, max_results=max_results)
            return {"success": True, "action": action, "items": items}
        if action == "programming_knowledge.learn_url":
            url = self._required_text(params, "url")
            if not url:
                return self._error(action, "url 不能为空")
            return {"success": True, "action": action, "item": self.hub.learn_from_url(url)}
        if action == "programming_knowledge.learn_github_repo":
            owner = self._required_text(params, "owner")
            repo = self._required_text(params, "repo")
            if not owner:
                return self._error(action, "owner 不能为空")
            if not repo:
                return self._error(action, "repo 不能为空")
            item = self.hub.learn_from_github_repo(owner, repo)
            self.hub.save_to_knowledge_base([item])
            return {"success": True, "action": action, "item": item.to_dict() if hasattr(item, "to_dict") else item}
        return self._error(action, f"未知动作：{action}")
