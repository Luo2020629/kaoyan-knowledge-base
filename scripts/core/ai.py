# -*- coding: utf-8 -*-
"""AI 双后端抽象层：云端 OpenAI 兼容 API（DeepSeek/智谱等）+ 本地 Ollama。

mode: "cloud" 强制云端 | "ollama" 强制本地 | "auto" 云端优先失败自动降级
统一入口: chat(system, user) -> str
"""
import json
import os
import re
import requests

CONFIG_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config.json")


def _load_config():
    with open(CONFIG_PATH, encoding="utf-8") as f:
        return json.load(f)


def _cloud_chat(cfg, system, user, temperature=None, max_tokens=None):
    c = cfg["ai"]["cloud"]
    url = c["base_url"].rstrip("/") + "/chat/completions"
    payload = {
        "model": c["model"],
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "temperature": temperature if temperature is not None else c.get("temperature", 0.3),
        "max_tokens": max_tokens or c.get("max_tokens", 4096),
    }
    r = requests.post(
        url,
        headers={"Authorization": "Bearer " + c["api_key"], "Content-Type": "application/json"},
        json=payload,
        timeout=300,
    )
    r.raise_for_status()
    return r.json()["choices"][0]["message"]["content"]


def _ollama_chat(cfg, system, user, temperature=None, max_tokens=None):
    o = cfg["ai"]["ollama"]
    url = o["base_url"].rstrip("/") + "/api/chat"
    payload = {
        "model": o["model"],
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "stream": False,
        "options": {
            "temperature": temperature if temperature is not None else cfg["ai"]["cloud"].get("temperature", 0.3),
            "num_predict": max_tokens or cfg["ai"]["cloud"].get("max_tokens", 4096),
        },
    }
    r = requests.post(url, json=payload, timeout=600)
    r.raise_for_status()
    return r.json()["message"]["content"]


def chat(system, user, temperature=None, max_tokens=None):
    """统一的 chat 入口，返回文本。"""
    cfg = _load_config()
    mode = cfg["ai"].get("mode", "auto")
    last_err = None
    if mode in ("cloud", "auto"):
        try:
            return _cloud_chat(cfg, system, user, temperature, max_tokens)
        except Exception as e:  # noqa: BLE001
            last_err = e
            if mode == "cloud":
                raise RuntimeError(f"云端 AI 调用失败: {e}") from e
    if mode in ("ollama", "auto"):
        try:
            return _ollama_chat(cfg, system, user, temperature, max_tokens)
        except Exception as e:  # noqa: BLE001
            if mode == "ollama":
                raise RuntimeError(f"Ollama 调用失败: {e}") from e
    raise RuntimeError(f"AI 后端均不可用: {last_err}")


def _repair_truncated_json(s):
    """修补被 max_tokens 截断的 JSON：截到最后一个完整元素并闭合括号。失败返回 None。"""
    stack, in_str, esc, last_safe = [], False, False, -1
    for i, ch in enumerate(s):
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch in "{[":
            stack.append(ch)
        elif ch in "}]":
            if stack:
                stack.pop()
            if not stack:
                return None  # 顶层结构已闭合，不是截断问题
        elif ch == "," and stack:
            last_safe = i
    if not stack or last_safe < 0:
        return None
    t = s[:last_safe]
    stack2, in_str, esc = [], False, False
    for ch in t:
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch in "{[":
            stack2.append(ch)
        elif ch in "}]":
            if stack2:
                stack2.pop()
    cand = t + "".join("}" if c == "{" else "]" for c in reversed(stack2))
    try:
        return json.loads(cand)
    except json.JSONDecodeError:
        return None


def chat_json(system, user, temperature=None):
    """要求模型返回严格 JSON 对象，自动提取；截断时自动修补。"""
    text = chat(system, user, temperature=temperature)
    m = re.search(r"\{.*\}", text, re.S)
    if m:
        try:
            return json.loads(m.group(0))
        except json.JSONDecodeError:
            repaired = _repair_truncated_json(m.group(0))
            if repaired is not None:
                return repaired
    m = re.search(r"\[.*\]", text, re.S)
    if m:
        try:
            return json.loads(m.group(0))
        except json.JSONDecodeError:
            repaired = _repair_truncated_json(m.group(0))
            if repaired is not None:
                return repaired
    raise RuntimeError("模型未返回合法 JSON: " + text[:200])


def status():
    """探测两个后端的可用性，供界面展示。"""
    cfg = _load_config()
    out = {"mode": cfg["ai"].get("mode", "auto")}
    try:
        c = cfg["ai"]["cloud"]
        if c.get("api_key"):
            out["cloud"] = {"provider": c.get("provider", "cloud"), "model": c["model"], "ok": True}
        else:
            out["cloud"] = {"provider": c.get("provider", "cloud"), "model": c["model"], "ok": False, "reason": "未配置 API Key"}
    except Exception:  # noqa: BLE001
        out["cloud"] = {"ok": False}
    try:
        o = cfg["ai"]["ollama"]
        r = requests.get(o["base_url"].rstrip("/") + "/api/tags", timeout=3)
        out["ollama"] = {"model": o["model"], "ok": r.ok}
    except Exception:  # noqa: BLE001
        out["ollama"] = {"model": cfg["ai"]["ollama"]["model"], "ok": False}
    return out
