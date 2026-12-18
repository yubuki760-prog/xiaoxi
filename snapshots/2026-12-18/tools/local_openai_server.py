"""本地 OpenAI 兼容端点（零 Ollama 服务依赖）。

用途：在无云端 API Key 的环境下，为 `LLM_PROVIDER=openai_compat` 提供一个真实的
本地推理后端——仅用 Python 标准库 http.server + llama_cpp，直接加载 GGUF，
对外暴露 OpenAI 协议（POST /v1/chat/completions、GET /v1/models）。
不依赖 fastapi/uvicorn，也不依赖 Ollama 服务。

用法：
    python tools/local_openai_server.py --model <gguf路径> --port 8010
    # 兼容 Ollama 仓库中的 GGUF blob（D:\\...\\llms_models\\blobs\\sha256-*）
    python tools/local_openai_server.py --model "<blob>" --chat-format llama-3
"""
from __future__ import annotations

import argparse
import contextlib
import json
import os
import sys
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

ARGS = None
_LLM = None


def _build_jinja_handler(template_path: str):
    """用外部 Jinja 模板（如 Ollama 的 template blob）构建对话处理器。

    直接加载 GGUF 权重 blob 时模板不在权重内（Ollama 把 template 单独存为一个
    layer），必须显式提供，否则会用错模板导致模型把 prompt 当正文回显。
    """
    from llama_cpp.llama_chat_format import Jinja2ChatFormatter
    with open(template_path, encoding="utf-8") as f:
        template = f.read()
    fmt = Jinja2ChatFormatter(
        template=template,
        eos_token=ARGS.eos_token,
        bos_token=ARGS.bos_token,
        add_generation_prompt=True,
    )
    return fmt.to_chat_handler()


def _apply_auto_chat_format(llm):
    """按 GGUF 架构补全缺失的 chat_format（复用 core 的单一事实源，避免映射表重复维护）。

    Ollama 的权重 blob 不含内嵌 tokenizer.chat_template，llama_cpp 会回退到 llama-2，
    对 gemma/qwen 等模型会用错模板把 prompt 回显。本函数读取已解析的 llm.metadata，
    按 general.architecture 补上正确模板。导入失败（core 不可用）时不阻断，返回 None。
    """
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if root not in sys.path:
        sys.path.insert(0, root)
    try:
        from core.xiaoxi_engine.providers.gguf_chat_format import apply_auto_chat_format
        return apply_auto_chat_format(llm, verbose=True)
    except Exception:
        return None


def _load_llama(model_path: str, n_ctx: int, n_threads: int, n_gpu_layers: int,
                chat_format: str, chat_template_file: str):
    from llama_cpp import Llama
    kwargs: dict[str, Any] = {
        "model_path": model_path,
        "n_ctx": n_ctx,
        "n_threads": n_threads,
        "n_gpu_layers": n_gpu_layers,
        "verbose": False,
        "use_mlock": False,
    }
    # 模板优先级：外部 Jinja 模板 > 显式 chat_format > 按 GGUF 架构自动推断（默认 auto）。
    # 旧实现默认强制 llama-3/chatml，遇到 gemma 等模型会用错模板 → prompt 被回显。
    auto_detect = True
    if chat_template_file:
        kwargs["chat_handler"] = _build_jinja_handler(chat_template_file)
        print(f"[chat] 使用外部 Jinja 模板: {chat_template_file}", flush=True)
        auto_detect = False
    elif chat_format and chat_format.strip().lower() != "auto":
        kwargs["chat_format"] = chat_format
        print(f"[chat] 使用 chat_format={chat_format}", flush=True)
        auto_detect = False
    else:
        print("[chat] 未指定模板，交由 llama_cpp 按 GGUF 内嵌模板/架构自动推断", flush=True)

    llm = Llama(**kwargs)
    if auto_detect:
        fmt = _apply_auto_chat_format(llm)
        if fmt:
            print(f"[chat] 已按 GGUF 架构补全 chat_format={fmt}", flush=True)
    return llm


class _Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):  # 静默
        pass

    def _send(self, code: int, obj: dict) -> None:
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.rstrip("/")
        if path.endswith("/models"):
            self._send(200, {
                "object": "list",
                "data": [{"id": ARGS.model_id, "object": "model", "owned_by": "local"}],
            })
        else:
            self._send(404, {"error": {"message": f"not found: {self.path}"}})

    def do_POST(self):
        if not self.path.rstrip("/").endswith("/chat/completions"):
            self._send(404, {"error": {"message": f"not found: {self.path}"}})
            return
        try:
            length = int(self.headers.get("Content-Length") or 0)
            req = json.loads(self.rfile.read(length) or b"{}")
        except Exception as exc:
            self._send(400, {"error": {"message": f"bad request: {exc}"}})
            return

        messages = req.get("messages") or []
        try:
            max_tokens = int(req.get("max_tokens") or 1024)
        except (TypeError, ValueError):
            max_tokens = 1024
        max_tokens = max(64, min(max_tokens, ARGS.max_tokens_cap))
        try:
            temperature = float(req.get("temperature"))
        except (TypeError, ValueError):
            temperature = 0.7

        try:
            out = _LLM.create_chat_completion(
                messages=messages, max_tokens=max_tokens, temperature=temperature,
            )
            content = ""
            try:
                content = out["choices"][0]["message"].get("content") or ""
            except Exception:
                content = ""
            # Qwen3 等模型的思维链块不属正文，剥离（含未闭合残留）
            import re as _re
            content = _re.sub(r"<think(?:ing)?>.*?</think(?:ing)?>", "", content, flags=_re.S)
            content = _re.sub(r"</?think(?:ing)?>", "", content)
            usage = out.get("usage") or {}
        except Exception as exc:
            self._send(500, {"error": {"message": f"inference error: {exc}"}})
            return

        self._send(200, {
            "id": "chatcmpl-" + uuid.uuid4().hex,
            "object": "chat.completion",
            "created": int(time.time()),
            "model": req.get("model") or ARGS.model_id,
            "choices": [{
                "index": 0,
                "message": {"role": "assistant", "content": content},
                "finish_reason": "stop",
            }],
            "usage": usage,
        })


def main() -> int:
    global ARGS, _LLM
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True, help="GGUF 文件路径")
    ap.add_argument("--port", type=int, default=8010)
    ap.add_argument("--n-ctx", type=int, default=8192)
    ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--gpu-layers", type=int, default=0, help="0=纯CPU（低发热）")
    ap.add_argument("--model-id", default="local-gguf")
    ap.add_argument("--max-tokens-cap", type=int, default=2048)
    ap.add_argument("--chat-format", default="auto",
                    help="对话模板名（chatml/llama-3/gemma/...）；auto=按 GGUF 架构自动推断，"
                         "空字符串=交由 GGUF 内嵌模板自动推断")
    ap.add_argument("--chat-template-file", default="",
                    help="外部 Jinja 模板文件（如 Ollama 的 template blob）；优先级最高")
    ap.add_argument("--eos-token", default="<|im_end|>", help="Jinja 模板的 eos token")
    ap.add_argument("--bos-token", default="", help="Jinja 模板的 bos token（可空）")
    ARGS = ap.parse_args()

    _LLM = _load_llama(ARGS.model, ARGS.n_ctx, ARGS.threads, ARGS.gpu_layers,
                       ARGS.chat_format, ARGS.chat_template_file)
    srv = ThreadingHTTPServer(("127.0.0.1", ARGS.port), _Handler)
    print(f"READY http://127.0.0.1:{ARGS.port}/v1  model_id={ARGS.model_id}", flush=True)
    with contextlib.suppress(KeyboardInterrupt):
        srv.serve_forever()
    return 0


if __name__ == "__main__":
    sys.exit(main())