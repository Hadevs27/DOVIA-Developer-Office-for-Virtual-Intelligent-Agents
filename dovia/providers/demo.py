"""Deterministic local demo provider (no network).

Used for local E2E demos and tests so DOVIA can run without any API key.
It returns structured JSON for the PM/QA/what is requested. It is explicitly
a non-AI provider and must only be enabled deliberately by configuration.
"""
from __future__ import annotations

import json
import re
from typing import Any

from .base import LLMRequest, LLMResponse


def _extract_user(messages: list[dict[str, str]]) -> str:
    for m in reversed(messages):
        if m.get("role") == "user":
            return m.get("content", "")
    return messages[-1].get("content", "") if messages else ""


class DemoProvider:
    provider_id = "demo"
    provider_type = "demo"

    def generate(self, request: LLMRequest) -> LLMResponse:
        user = _extract_user(request.messages)
        system = "\n".join(m.get("content", "") for m in request.messages if m.get("role") == "system")
        meta = request.metadata or {}
        role = meta.get("agent_role", "")
        if role == "pm" or "TASK_PROPOSAL" in system or request.json_mode and "plan" in system.lower():
            text = json.dumps(self._pm_plan(user, meta))
        elif role == "qa" or "qa" in system.lower():
            text = json.dumps(self._qa_report(meta))
        else:
            text = json.dumps({"summary": f"Demo implementation for: {user[:120]}", "changes": meta.get("pending_changes", [])})
        return LLMResponse(
            text=text,
            model=request.model or "demo-local",
            provider="demo",
            input_tokens=len(user) // 4,
            output_tokens=len(text) // 4,
            estimated_cost=0.0,
        )

    @staticmethod
    def _pm_plan(prompt: str, meta: dict[str, Any]) -> dict[str, Any]:
        # Create 2-4 tasks derived from keyword hints. Deterministic and safe.
        features = [f.strip() for f in re.split(r",|;|\bdan\b", prompt) if f.strip()][:4]
        if not features:
            features = [prompt[:80]]
        tasks = []
        for i, feat in enumerate(features, 1):
            tasks.append({
                "title": f"Implement: {feat[:80]}",
                "description": f"Implementasi untuk kebutuhan: {feat}",
                "owner_agent": "fullstack",
                "priority": "high" if i == 1 else "medium",
                "dependencies": [f"Implement: {features[i - 2][:80]}"] if i > 1 else [],
                "acceptance_criteria": [
                    f"Fitur '{feat[:60]}' berfungsi sesuai kebutuhan",
                    "Ada bukti test yang lulus",
                ],
            })
        tasks.append({
            "title": "Verify implementation with QA tests",
            "description": "Jalankan test yang diizinkan dan laporkan verdict",
            "owner_agent": "qa",
            "priority": "medium",
            "dependencies": [t["title"] for t in tasks],
            "acceptance_criteria": ["Semua acceptance criteria task utama terpenuhi"],
        })
        return {
            "project_brief": f"Rencana untuk: {prompt[:200]}",
            "requirements": [f"Implementasi: {f}" for f in features],
            "tasks": tasks,
            "risks": ["Demo provider tidak menganalisis kode secara nyata"],
        }

    @staticmethod
    def _qa_report(meta: dict[str, Any]) -> dict[str, Any]:
        command_results = meta.get("command_results", [])
        fails = [c for c in command_results if c.get("outcome") in ("fail", "error", "timeout")]
        verdict = "fail" if fails else "pass"
        bugs = []
        for f in fails:
            bugs.append({
                "title": f"Command gagal: {' '.join(f.get('command', []))}",
                "severity": "high",
                "reproduction_steps": ["Jalankan command yang sama di workspace"],
                "expected": "Exit code 0",
                "actual": f"Exit code {f.get('returncode')}",
            })
        return {
            "verdict": verdict,
            "summary": "Semua test lulus" if verdict == "pass" else "Ada test yang gagal",
            "test_results": [
                {
                    "name": " ".join(c.get("command", [])),
                    "command": " ".join(c.get("command", [])),
                    "outcome": c.get("outcome", "pass"),
                    "detail": (c.get("stderr") or c.get("stdout") or "")[:500],
                }
                for c in command_results
            ],
            "bugs": bugs,
            "recommendation": "Lanjut final review" if verdict == "pass" else "Kirim bug ke Fullstack",
        }
