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

    def execute(self, action, params):
        params = params or {}
        if action == "programming_knowledge.search":
            query = params.get("query") or params.get("q") or ""
            items = self.hub.search(query, sources=params.get("sources"), max_results=int(params.get("max_results") or 5))
            return {"success": True, "action": action, "items": items}
        if action == "programming_knowledge.learn_url":
            url = params.get("url") or ""
            return {"success": True, "action": action, "item": self.hub.learn_from_url(url)}
        if action == "programming_knowledge.learn_github_repo":
            owner = params.get("owner") or ""
            repo = params.get("repo") or ""
            item = self.hub.learn_from_github_repo(owner, repo)
            self.hub.save_to_knowledge_base([item])
            return {"success": True, "action": action, "item": item.to_dict() if hasattr(item, "to_dict") else item}
        return {"success": False, "action": action, "error": f"未知动作：{action}"}
