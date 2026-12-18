"""shared —— 跨「启动器（launcher，零 core 依赖）」与「主程序（core）」共享的纯标准库层。

存在意义（接口统一收口，2026-10-13）
    launcher 受 PyInstaller 体积红线约束「严禁 import core.*」，而 core 也不应
    反向依赖应用层 launcher。历史上「本机模型发现（Ollama manifest 解析 /
    runner 感知 blob 选择 / GGUF 递归扫描）」因此在两处各写了一份，规则漂移
    直接导致过 gemma4 双变体选错 blob 的事故。

    本包只放**零第三方依赖（纯标准库）**、双方都要用的能力：
        shared.gguf_store —— 本机模型库发现与 blob 解析单一事实源
        shared.env_file   —— .env 行级读写（read_env / upsert_env）单一事实源

    约束：
    - 永远不要在本包 import core / launcher / 任何第三方库；
    - launcher 与 core 都从这里导入，禁止再各自复制 manifest 解析逻辑。
"""

__all__ = ["env_file", "gguf_store"]
