"""Exact-call review guard inspired by NVIDIA NOCA's separation of authority.

A callback is not a model: it must represent the human reviewing this action.
A single approval authorizes one immutable JSON-compatible argument snapshot.
This does not implement NOCA's target-controller observation binding.
"""
from __future__ import annotations

import copy
import json
from typing import Callable, Any


def _canonical(args: dict) -> str:
    return json.dumps(args, sort_keys=True, separators=(",", ":"), allow_nan=False)


def authorize_exact_action(name: str, args: dict, callback: Callable[[str, dict], bool] | None) -> dict | None:
    if not isinstance(name, str) or not name or not isinstance(args, dict) or callback is None:
        return None
    try:
        snapshot = copy.deepcopy(args)
        review = copy.deepcopy(snapshot)
        before = _canonical(snapshot)
        if callback(name, review) is not True:
            return None
        if _canonical(review) != before or _canonical(args) != before:
            return None
        return snapshot
    except Exception:
        return None
