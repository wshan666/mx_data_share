"""Sanitized MX skill bridge stub.

The production repository wires this module to a private market-data provider.
That integration is intentionally omitted from the share repository.
"""
from typing import Any, Dict


def call_skill(payload: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "disabled": True,
        "message": "Market-data provider integration was removed from this sanitized share repository.",
        "skill": (payload or {}).get("skill", ""),
        "action": (payload or {}).get("action", ""),
    }
