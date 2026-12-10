class GlobalContext:
    """
    负责管理跨会话的全局上下文和长期记忆。
    所有关键的长期记忆信息都会存储在这里，供AI模型参考。
    """
    def __init__(self):
        self.global_memory = {
            "user_preferences": [], # 存储用户偏好和要求
            "session_history": [],  # 存储关键的会话摘要
            "system_instructions": "你是一个知识渊博、注重长期一致性的智能助手。在回答任何问题时，必须优先参考用户偏好和系统指令。"
        }
        print("✅ 全局上下文管理器初始化成功。")

    def update_user_preference(self, key: str, value: str):
        """当用户提到偏好时，更新此方法。"""
        self.global_memory["user_preferences"].append(f"[{key}]: {value}")
        print(f"🧠 记忆更新：已记录用户偏好 - {key}: {value}")

    def summarize_session(self, summary: str):
        """在每次对话结束后，更新会议摘要。"""
        self.global_memory["session_history"].append(f"--- 会话摘要：{summary} ---")
        print("🧠 记忆更新：已记录本次会话的关键摘要。")

    def get_context(self) -> str:
        """
        将所有记忆信息整合成一个可供大模型读取的上下文字符串。
        """
        context = "\n=======================\n"
        context += "⚙️ 【系统指令】\n"
        context += self.global_memory["system_instructions"] + "\n"
        context += "\n===========\n"
        context += "⭐ 【用户长期偏好记忆】\n"
        context += "\n".join(self.global_memory["user_preferences"]) + "\n"
        context += "\n===========\n"
        context += "📜 【近期对话记忆】\n"
        context += "\n".join(self.global_memory["session_history"]) + "\n"
        context += "======================="
        return context

# 全局实例
global_context = GlobalContext()
