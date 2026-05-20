"""Sanitized placeholder for the AI mock-trading module.

The private repository contains strategy logic and optional external decision
provider wiring. The public share repository keeps only an API-compatible
stub so the demo server can import safely without exposing private logic.
"""

from __future__ import annotations

from typing import Any, Dict


def get_status() -> Dict[str, Any]:
    return {
        "ok": True,
        "enabled": False,
        "message": "AI mock trading is disabled in the sanitized share repository.",
    }


def set_enabled(enabled: bool) -> Dict[str, Any]:
    return {
        "ok": False,
        "enabled": False,
        "requested": bool(enabled),
        "message": "AI mock trading is disabled in the sanitized share repository.",
    }


def run_strategy(reason: str = "manual", force: bool = False) -> Dict[str, Any]:
    return {
        "ok": False,
        "reason": reason,
        "force": bool(force),
        "message": "AI mock trading is disabled in the sanitized share repository.",
    }


def update_decision_config(config: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "provider": "disabled",
        "enabled": False,
        "message": "Decision providers are not included in the sanitized share repository.",
    }
