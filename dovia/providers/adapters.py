"""HTTP provider adapters (OpenAI-compatible, Ollama, Anthropic, Gemini).

Agents never talk to providers directly (PRD §18). Every adapter normalizes
chat output, model discovery, token usage, and failures into the same contract.
"""
from __future__ import annotations

import json
from typing import Any
from urllib.parse import quote

import httpx

from .base import LLMRequest, LLMResponse, ProviderError

ANTHROPIC_VERSION = "2023-06-01"


def _upstream_detail(body: str, limit: int = 240) -> str:
    """Extract a short, human-readable error message from an upstream error body."""
    text = (body or "").strip()
    if not text:
        return ""
    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            err = parsed.get("error")
            if isinstance(err, dict):
                text = str(err.get("message") or err.get("code") or text)
            elif isinstance(err, str):
                text = err
            elif parsed.get("message"):
                text = str(parsed["message"])
    except Exception:
        pass
    text = " ".join(text.split())
    if len(text) > limit:
        text = text[: limit - 1] + "…"
    return text


def _map_status(status: int, provider: str, body: str = "") -> ProviderError:
    low = (body or "").lower()
    detail = _upstream_detail(body)
    suffix = f": {detail}" if detail else ""
    auth_markers = ("api_key_invalid", "invalid api key", "invalid x-api-key", "unauthenticated", "unauthorized", "permission_denied")
    if status in (401, 403) or (status == 400 and any(m in low for m in auth_markers)):
        return ProviderError("auth_error", f"API key/credential {provider} tidak valid", retryable=False)
    if status == 404:
        return ProviderError("model_not_found", f"Model atau endpoint {provider} tidak ditemukan{suffix}", retryable=False)
    if status == 410:
        return ProviderError("model_not_found", f"Model {provider} sudah tidak tersedia{suffix}", retryable=False)
    if status == 400 and ("model_not_found" in low or "not found for model" in low or "does not exist" in low):
        return ProviderError("model_not_found", f"Model {provider} tidak ditemukan{suffix}", retryable=False)
    if status == 429:
        return ProviderError("rate_limit", f"Rate limit {provider} tercapai", retryable=True)
    if status >= 500:
        return ProviderError(f"http_{status}", f"Provider {provider} sedang bermasalah{suffix}", retryable=True)
    return ProviderError("bad_request", f"Request ditolak provider {provider}{suffix}", retryable=False)


def _parse_sse_completion(text: str) -> dict[str, Any] | None:
    """Rebuild an OpenAI-style chat completion from text/event-stream chunks."""
    chunks: list[str] = []
    model = ""
    usage: dict[str, Any] = {}
    saw_chunk = False
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line.startswith("data:"):
            continue
        data_str = line[5:].strip()
        if not data_str or data_str == "[DONE]":
            continue
        try:
            obj = json.loads(data_str)
        except Exception:
            continue
        if not isinstance(obj, dict):
            continue
        saw_chunk = True
        model = str(obj.get("model") or model)
        if isinstance(obj.get("usage"), dict):
            usage = obj["usage"]
        choices = obj.get("choices")
        if not isinstance(choices, list) or not choices:
            continue
        choice = choices[0] if isinstance(choices[0], dict) else {}
        delta = choice.get("delta") if isinstance(choice.get("delta"), dict) else None
        message = choice.get("message") if isinstance(choice.get("message"), dict) else None
        part = None
        if delta is not None:
            part = delta.get("content")
        elif message is not None:
            part = message.get("content")
        if not part and isinstance(choice.get("text"), str):
            part = choice.get("text")
        if isinstance(part, str):
            chunks.append(part)
    if not saw_chunk:
        return None
    return {
        "model": model,
        "choices": [{"message": {"role": "assistant", "content": "".join(chunks)}}],
        "usage": usage,
    }


def _post_json(client: httpx.Client, url: str, payload: dict[str, Any], headers: dict[str, str], provider: str) -> dict[str, Any]:
    try:
        resp = client.post(url, json=payload, headers=headers)
    except httpx.TimeoutException as exc:
        raise ProviderError("timeout", f"Provider {provider} timeout", retryable=True) from exc
    except httpx.RequestError as exc:
        raise ProviderError("connection_error", f"Provider {provider} tidak dapat dihubungi: {exc}", retryable=True) from exc
    if resp.status_code >= 400:
        raise _map_status(resp.status_code, provider, resp.text[:2000])
    raw = resp.text or ""
    ctype = resp.headers.get("content-type", "").lower()
    if "text/event-stream" in ctype or raw.lstrip().startswith("data:"):
        # Some gateways (e.g. 9Router Gemini routes) stream SSE even when the
        # client asked for a non-streaming completion; reassemble it.
        parsed = _parse_sse_completion(raw)
        if parsed is not None:
            return parsed
    try:
        data = resp.json()
        if not isinstance(data, dict):
            raise ValueError("JSON bukan object")
        return data
    except Exception as exc:
        raise ProviderError("malformed_response", f"Response {provider} tidak valid", retryable=False) from exc


def _get_json(client: httpx.Client, url: str, headers: dict[str, str], provider: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
    try:
        resp = client.get(url, headers=headers, params=params)
    except httpx.TimeoutException as exc:
        raise ProviderError("timeout", f"Provider {provider} timeout", retryable=True) from exc
    except httpx.RequestError as exc:
        raise ProviderError("connection_error", f"Provider {provider} tidak dapat dihubungi: {exc}", retryable=True) from exc
    if resp.status_code >= 400:
        raise _map_status(resp.status_code, provider, resp.text[:2000])
    try:
        data = resp.json()
        if not isinstance(data, dict):
            raise ValueError("JSON bukan object")
        return data
    except Exception as exc:
        raise ProviderError("malformed_response", f"Response {provider} tidak valid", retryable=False) from exc


class OpenAICompatibleProvider:
    """Works for OpenAI, NusaGate/Tokenku-style relays, 9Router, and compatible endpoints."""

    def __init__(
        self,
        provider_id: str,
        provider_type: str,
        base_url: str,
        api_key: str | None = None,
        timeout: float = 60.0,
    ) -> None:
        self.provider_id = provider_id
        self.provider_type = provider_type
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.timeout = timeout

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    def list_models(self) -> list[str]:
        with httpx.Client(timeout=min(self.timeout, 20.0)) as client:
            data = _get_json(client, f"{self.base_url}/models", self._headers(), self.provider_type)
        items = data.get("data") if isinstance(data.get("data"), list) else []
        models = []
        for item in items:
            if isinstance(item, dict) and item.get("id"):
                models.append(str(item["id"]))
            elif isinstance(item, str):
                models.append(item)
        return sorted(dict.fromkeys(models))

    def generate(self, request: LLMRequest) -> LLMResponse:
        url = f"{self.base_url}/chat/completions"
        payload: dict[str, Any] = {
            "model": request.model,
            "messages": request.messages,
            "temperature": request.temperature,
            "max_tokens": request.max_tokens,
            # Explicit non-streaming request: some gateways (9Router Gemini) only
            # return a JSON body when stream is explicitly false.
            "stream": False,
        }
        if request.json_mode:
            payload["response_format"] = {"type": "json_object"}
        with httpx.Client(timeout=self.timeout) as client:
            data = _post_json(client, url, payload, self._headers(), self.provider_type)
        try:
            choice = data["choices"][0]
            text = choice["message"]["content"]
        except Exception as exc:
            raise ProviderError("malformed_response", "Response provider tidak valid", retryable=False) from exc

        usage = data.get("usage") or {}
        return LLMResponse(
            text=text or "",
            model=data.get("model", request.model),
            provider=self.provider_id,
            input_tokens=int(usage.get("prompt_tokens") or 0),
            output_tokens=int(usage.get("completion_tokens") or 0),
            estimated_cost=None,
        )


class AnthropicProvider:
    """Anthropic Claude native Messages API (/v1/messages)."""

    def __init__(
        self,
        provider_id: str,
        base_url: str = "https://api.anthropic.com/v1",
        api_key: str | None = None,
        timeout: float = 120.0,
    ) -> None:
        self.provider_id = provider_id
        self.provider_type = "anthropic"
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.timeout = timeout

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json", "anthropic-version": ANTHROPIC_VERSION}
        if self.api_key:
            headers["x-api-key"] = self.api_key
        return headers

    def list_models(self) -> list[str]:
        models: list[str] = []
        params: dict[str, Any] = {"limit": 1000}
        with httpx.Client(timeout=min(self.timeout, 20.0)) as client:
            for _ in range(20):
                data = _get_json(client, f"{self.base_url}/models", self._headers(), "anthropic", params)
                for item in data.get("data", []) if isinstance(data.get("data"), list) else []:
                    if isinstance(item, dict) and item.get("id"):
                        models.append(str(item["id"]))
                if not data.get("has_more") or not data.get("last_id"):
                    break
                params = {"limit": 1000, "after_id": data["last_id"]}
        return sorted(dict.fromkeys(models))

    def generate(self, request: LLMRequest) -> LLMResponse:
        system_parts = [m.get("content", "") for m in request.messages if m.get("role") == "system"]
        messages = [
            {"role": "assistant" if m.get("role") == "assistant" else "user", "content": m.get("content", "")}
            for m in request.messages if m.get("role") != "system"
        ]
        if request.json_mode:
            system_parts.append("Return ONLY one valid JSON object, without markdown fences.")
        payload: dict[str, Any] = {
            "model": request.model,
            "max_tokens": request.max_tokens,
            "temperature": request.temperature,
            "messages": messages or [{"role": "user", "content": ""}],
        }
        if system_parts:
            payload["system"] = "\n\n".join(p for p in system_parts if p)
        with httpx.Client(timeout=self.timeout) as client:
            data = _post_json(client, f"{self.base_url}/messages", payload, self._headers(), "anthropic")
        try:
            text = "".join(
                str(block.get("text", ""))
                for block in data.get("content", [])
                if isinstance(block, dict) and block.get("type") == "text"
            )
        except Exception as exc:
            raise ProviderError("malformed_response", "Response Anthropic tidak valid", retryable=False) from exc
        usage = data.get("usage") or {}
        return LLMResponse(
            text=text,
            model=data.get("model", request.model),
            provider=self.provider_id,
            input_tokens=int(usage.get("input_tokens") or 0),
            output_tokens=int(usage.get("output_tokens") or 0),
        )


class GeminiProvider:
    """Google Gemini native Generative Language API (generateContent)."""

    def __init__(
        self,
        provider_id: str,
        base_url: str = "https://generativelanguage.googleapis.com/v1beta",
        api_key: str | None = None,
        timeout: float = 120.0,
    ) -> None:
        self.provider_id = provider_id
        self.provider_type = "gemini"
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.timeout = timeout

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["x-goog-api-key"] = self.api_key
        return headers

    def list_models(self) -> list[str]:
        models: list[str] = []
        page_token: str | None = None
        with httpx.Client(timeout=min(self.timeout, 20.0)) as client:
            for _ in range(20):
                params: dict[str, Any] = {"pageSize": 1000}
                if page_token:
                    params["pageToken"] = page_token
                data = _get_json(client, f"{self.base_url}/models", self._headers(), "gemini", params)
                for item in data.get("models", []) if isinstance(data.get("models"), list) else []:
                    if not isinstance(item, dict):
                        continue
                    methods = item.get("supportedGenerationMethods")
                    if methods and "generateContent" not in methods:
                        continue
                    name = str(item.get("name", ""))
                    if name:
                        models.append(name.removeprefix("models/"))
                page_token = data.get("nextPageToken")
                if not page_token:
                    break
        return sorted(dict.fromkeys(models))

    def generate(self, request: LLMRequest) -> LLMResponse:
        system_parts = [m.get("content", "") for m in request.messages if m.get("role") == "system"]
        if request.json_mode:
            system_parts.append("Return ONLY one valid JSON object, without markdown fences.")
        contents = []
        for m in request.messages:
            role = m.get("role")
            if role == "system":
                continue
            contents.append({
                "role": "model" if role == "assistant" else "user",
                "parts": [{"text": m.get("content", "")}],
            })
        payload: dict[str, Any] = {
            "contents": contents or [{"role": "user", "parts": [{"text": ""}]}],
            "generationConfig": {
                "temperature": request.temperature,
                "maxOutputTokens": request.max_tokens,
            },
        }
        if system_parts:
            payload["systemInstruction"] = {"parts": [{"text": "\n\n".join(p for p in system_parts if p)}]}
        if request.json_mode:
            payload["generationConfig"]["responseMimeType"] = "application/json"
        model = request.model.removeprefix("models/")
        url = f"{self.base_url}/models/{quote(model, safe='-._/')}:generateContent"
        with httpx.Client(timeout=self.timeout) as client:
            data = _post_json(client, url, payload, self._headers(), "gemini")
        try:
            candidates = data.get("candidates") or []
            parts = candidates[0]["content"].get("parts", []) if candidates else []
            text = "".join(str(part.get("text", "")) for part in parts if isinstance(part, dict))
        except Exception as exc:
            raise ProviderError("malformed_response", "Response Gemini tidak valid", retryable=False) from exc
        if not candidates:
            raise ProviderError("malformed_response", "Gemini tidak mengembalikan kandidat", retryable=False)
        usage = data.get("usageMetadata") or {}
        return LLMResponse(
            text=text,
            model=str(data.get("modelVersion") or request.model),
            provider=self.provider_id,
            input_tokens=int(usage.get("promptTokenCount") or 0),
            output_tokens=int(usage.get("candidatesTokenCount") or 0),
        )


class OllamaProvider:
    """Ollama native API adapter (/api/chat, /api/tags)."""

    provider_id = "ollama"
    provider_type = "ollama"

    def __init__(self, base_url: str = "http://127.0.0.1:11434", timeout: float = 120.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def list_models(self) -> list[str]:
        with httpx.Client(timeout=min(self.timeout, 10.0)) as client:
            try:
                resp = client.get(f"{self.base_url}/api/tags")
            except httpx.TimeoutException as exc:
                raise ProviderError("timeout", "Ollama timeout", retryable=True) from exc
            except httpx.RequestError as exc:
                raise ProviderError("local_provider_unavailable", f"Ollama tidak dapat dihubungi: {exc}", retryable=False) from exc
        if resp.status_code >= 400:
            if resp.status_code == 404:
                raise ProviderError("local_provider_unavailable", "Endpoint Ollama /api/tags tidak ditemukan", retryable=False)
            raise ProviderError("bad_request", "Ollama menolak request", retryable=False)
        try:
            data = resp.json()
        except Exception as exc:
            raise ProviderError("malformed_response", "Response Ollama tidak valid", retryable=False) from exc
        return sorted({str(m.get("name")) for m in data.get("models", []) if isinstance(m, dict) and m.get("name")})

    def generate(self, request: LLMRequest) -> LLMResponse:
        url = f"{self.base_url}/api/chat"
        payload: dict[str, Any] = {
            "model": request.model,
            "messages": request.messages,
            "stream": False,
            "options": {"temperature": request.temperature},
        }
        if request.json_mode:
            payload["format"] = "json"
        try:
            with httpx.Client(timeout=self.timeout) as client:
                resp = client.post(url, json=payload)
        except httpx.TimeoutException as exc:
            raise ProviderError("timeout", "Ollama timeout", retryable=True) from exc
        except httpx.RequestError as exc:
            raise ProviderError("local_provider_unavailable", f"Ollama tidak dapat dihubungi: {exc}", retryable=False) from exc

        if resp.status_code == 404:
            raise ProviderError("model_not_found", "Model Ollama tidak tersedia", retryable=False)
        if resp.status_code >= 400:
            raise ProviderError("bad_request", "Ollama menolak request", retryable=False)
        try:
            data = resp.json()
            text = data["message"]["content"]
        except Exception as exc:
            raise ProviderError("malformed_response", "Response Ollama tidak valid", retryable=False) from exc
        return LLMResponse(
            text=text,
            model=data.get("model", request.model),
            provider="ollama",
            input_tokens=int(data.get("prompt_eval_count") or 0),
            output_tokens=int(data.get("eval_count") or 0),
        )


def parse_json_output(text: str) -> dict[str, Any]:
    """Extract a JSON object from model text (tolerant to code fences)."""
    text = text.strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.startswith("json"):
            text = text[4:]
    try:
        data = json.loads(text)
        if isinstance(data, dict):
            return data
    except Exception:
        pass
    start = text.find("{")
    end = text.rfind("}")
    if start >= 0 and end > start:
        try:
            data = json.loads(text[start : end + 1])
            if isinstance(data, dict):
                return data
        except Exception:
            pass
    raise ValueError("Model output bukan JSON object yang valid")
