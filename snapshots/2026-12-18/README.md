# 筱溪 · 半编译快照 2026-12-18

[返回项目首页](../../README.md) · [更新列表](./UPDATES_2026-12-18.md)

> 源码冻结时间：2026-12-18 18:33（Asia/Shanghai）。上一版为 [`2026-12-09`](../2026-12-09/)。

## 一、core 合并为一个编译扩展（延续单文件方案）

本版延续上一版的整包编译方案，将 **936 个 core Python 模块（含子包）整体编译为一个二进制扩展**：

```text
core.cp311-win_amd64.pyd   ≈ 88.2 MB
```

- `import core`、`import core.ai_controller`、`import core.xiaoxi_engine.pipeline.facade` 等仍按原模块名工作，不是把源码拼接成一个 `.py`。
- `core/` 目录只保留测试、JSON/TXT 数据和提示词等资源，**不再保留核心业务 `.py` 明文**。
- 编译工具：Nuitka 4.4.2 + MSVC 2022 Build Tools + Python 3.11.9 x64。
- 运行环境：Windows x64 / CPython 3.11（`cp311-win_amd64`）。其他 Python 版本、macOS、Linux 不能直接加载此二进制，需要自行重新编译。

> 这是原生扩展编译，不是 PyInstaller 单文件 EXE，也不是完整便携运行时。依赖仍需按 `requirements.txt` 安装。

## 二、目录构成

| 部分 | 形态 | 说明 |
|---|---|---|
| `core.cp311-win_amd64.pyd` | **单个编译扩展** | 核心引擎与子包，源码不公开 |
| `core/` | 测试 + 资源 | `core/tests`、`config_defaults.json`、版本/题材数据、提示词资源等 |
| `launcher/` `shared/` `plugins/` | 源码 | 启动器、模型发现共享层、插件 |
| `tests/` `tools/` | 源码 + 测试资产 | 回归测试、指纹/清单、维护工具 |
| `docs/` `assets/` `libs/` | 文档与公共资源 | 已排除内部交接、断点、会话认领记录 |
| 顶层入口 | 源码 | `main.py`、`register_engines.py`、安装/启动辅助脚本、依赖声明等 |

## 三、运行前配置

1. 使用 **Python 3.11 x64**，安装 `requirements.txt` 中的依赖。
2. 复制 `.env.example` 为 `.env` 并填写配置（真实 `.env` 不要提交）：
   - `OPENAI_API_KEY`：你自己的云端兼容服务密钥；
   - `OPENAI_BASE_URL`：你自己的服务地址；
   - `LOCAL_GGUF_MODEL_PATH`：你本机可加载的 GGUF 模型路径。
3. 本快照中上述个人配置均为空或通用默认值；`.env`、小说项目、知识库、聊天记录、日志、任务状态、备份和缓存均未包含。
4. 若从其他目录启动，建议设置 `XIAOXI_PROJECT_ROOT` 指向本快照根目录；用户作品目录可用 `XIAOXI_NOVEL_PROJECTS_DIR`、`XIAOXI_DEFAULT_SAVE_DIR` 单独指定。

## 四、发布前验证

- 编译：940 个 C 编译单元全部编译并链接成功。
- 快照冒烟：**33/33 通过**，覆盖 29 个核心模块/子包导入、`BASE_DIR`、空密钥配置和路径穿越拦截。
- 定向回归：`test_legacy_project_path_safety.py`、`test_chapter_application_service.py`、`test_quality_check_envelope.py` 合计 **36 项通过**。
- 敏感信息：发布文本中本机用户名、机器名、邮箱、模型 blob 路径、GitHub/DeepSeek token 扫描 **0 命中**；二进制未检出构建机用户名/构建目录。
- 核心明文泄漏：`core/` 下除测试外无业务 `.py`；核心实现均在二进制中。
- 文件完整性：见 `SHA256SUMS.txt`。

**边界说明**：上述是“本快照可导入、可加载、定向测试通过”的验证，不等同于最后一版代码的完整回归总闸、真实模型文学质量、GUI 全流程或 EXE 安装验收。历史全闸数据与未完成事项见更新说明。

## 五、重新编译（开发者）

本仓库不包含编译脚本和核心源码。若你拥有完整源码，可用同类整包编译方式生成：

```powershell
python -m pip install nuitka ordered-set zstandard
python -m nuitka --module core --include-package=core --follow-import-to=core `
  --output-dir=build_out --jobs=6 --lto=no --assume-yes-for-downloads `
  --remove-output --no-pyi-file --nofollow-import-to=core.tests
```

产物 `core.cp311-win_amd64.pyd` 放在快照根目录即可被 `import core` 自动加载。
