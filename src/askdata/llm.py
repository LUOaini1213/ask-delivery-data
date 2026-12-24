"""和本机大模型说话（Ollama）。每次都给一个 JSON 格式，温度 0，不让它先「想」一段。"""
import json
import os
import time

import httpx

URL = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434")
MODEL = os.environ.get("ASK_MODEL", "qwen3.5:4b")
LAYERS = os.environ.get("ASK_GPU_LAYERS")


def chat(system, user, schema, max_tokens=400, model=None):
    """问一次，返回 (解析好的 JSON 或 None, 原文, 毫秒)。"""
    options = {"temperature": 0, "seed": 7, "num_ctx": 4096, "num_predict": max_tokens}
    if LAYERS:
        options["num_gpu"] = int(LAYERS)  # 只影响快慢：放几层到显卡上
    body = {
        "model": model or MODEL, "think": False, "stream": False, "format": schema, "keep_alive": "10m", "options": options,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
    }
    start = time.perf_counter()
    reply = httpx.post(f"{URL}/api/chat", json=body, timeout=300)
    reply.raise_for_status()
    ms = round((time.perf_counter() - start) * 1000)
    text = reply.json()["message"]["content"]
    try:
        return json.loads(text), text, ms
    except json.JSONDecodeError:
        return None, text, ms
