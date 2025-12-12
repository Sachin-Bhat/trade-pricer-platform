"""
Simple in-memory caching for market data lookups.
"""

from __future__ import annotations

from collections.abc import Callable
from functools import lru_cache
from typing import TypeVar

T = TypeVar("T")


def cached(func: Callable[..., T]) -> Callable[..., T]:
    """LRU cache decorator with modest size to avoid stale data."""
    cached_func = lru_cache(maxsize=64)(func)
    return cached_func


__all__ = ["cached"]
