# 筱溪 · 半编译快照 2026-12-02

> 当前正在演进的版本的「半编译快照」——核心 `core/` 用 Cython 编译为 `.pyd`
> 二进制、**源码不公开**；其余非核心部分（`shared/`、`plugins/`、`launcher/`
> 等）保留源码；所有个人信息与运行时数据一律排除。
> 本快照线从 2026-12-02 起计数，与仓库根的早期版本（th → th7.1）存档线分开。

## 一、构成

| 部分 | 形态 | 说明 |
|------|------|------|
| `core/` | **编译为 `.pyd`**（386 个模块） | 核心引擎逻辑，源码不公开；仅保留 3 个薄入口（`__init__.py` / `config.py` / `paths.py`）与 `core/tests/` 测试文件 |
| `shared/` | 源码 | 共享标准库层（模型发现等） |
| `plugins/` | 源码 | 插件 |
| `launcher/` | 源码 | 启动器 / GUI 设置 |
| `packaging/` `migrations/` `macros/` | 源码 | 打包、迁移、宏 |
| `tests/` | 源码 | 测试 |
| `tools/` `docs/` `assets/` `libs/` | 源码 / 资源 | 工具、文档、资源、第三方库 |
| 顶层文件 | 源码 | `main.py` / `facade.py` / `registry.py` / `register_engines.py` / `compat_router.py` / `__init__.py` / `requirements.txt` / `pyproject.toml` |

## 二、个人信息处理（本快照已全部清理）

发布前已对源码做脱敏扫描并清理，确保快照内**不含任何个人信息**：

- `OPENAI_API_KEY`：源码中默认为空（`""`），真实 key 只存在于开发者本地 `.env`（不进快照）
- `OPENAI_BASE_URL`：默认值为公开官方地址 `https://api.deepseek.com/v1`（`.env` 可覆盖）
- `LOCAL_GGUF_MODEL_PATH`：本地模型权重路径已清空（`""`），需使用者在 `.env` 自行配置
- 硬编码的用户名 / 用户目录路径：已移除或改为 `%USERPROFILE%` / 通用占位
- 运行时日志、`.env`、个人数据目录（小说项目、知识库、任务计划等）：一律不纳入快照

> 如需运行：复制本目录后，在根目录创建 `.env`，填入你自己的
> `OPENAI_API_KEY` / `OPENAI_BASE_URL` / `LOCAL_GGUF_MODEL_PATH` 等配置即可。

## 三、校验

- `core/` 核心逻辑源码泄漏：**0**（仅薄入口 + tests 保留 `.py`）
- 个人信息（API key / 本地路径 / 用户名 / 邮箱）字节级扫描：**0 命中**
- 单文件最大 `< 100 MB`，无 GitHub 拒传风险

## 四、环境

- Python 3.11.9 / Windows x64
- `.pyd` 对应 CPython 3.11（`cp311-win_amd64`）
- 编译工具：Cython 3.3.2 + MSVC 2022 Build Tools
