"""Small, environment-backed scan tuning; defaults remain bounded."""
import os
from dataclasses import dataclass


def _integer(name, default, low, high):
    try:
        value = int(os.environ.get(name, default))
    except ValueError as exc:
        raise ValueError(f'{name} must be an integer') from exc
    if not low <= value <= high:
        raise ValueError(f'{name} must be between {low} and {high}')
    return value


@dataclass(frozen=True)
class ScanSettings:
    browser_mode: str = 'auto'
    max_contexts: int = 2
    restart_tasks: int = 100
    restart_seconds: int = 1800
    stability_mode: str = 'adaptive'
    snapshot_mode: str = 'tiered'
    minimum_ms: int = 700
    quiet_ms: int = 500
    max_deep_nodes: int = 3000
    internal_scroll_samples: int = 6
    internal_scroll_budget_ms: int = 6000

    @classmethod
    def from_env(cls):
        modes = {}
        for field, env, default, allowed in (
            ('browser_mode', 'CODEPILOT_BROWSER_MODE', 'auto', {'auto', 'shared', 'isolated'}),
            ('stability_mode', 'CODEPILOT_STABILITY_MODE', 'adaptive', {'adaptive', 'legacy'}),
            ('snapshot_mode', 'CODEPILOT_SNAPSHOT_MODE', 'tiered', {'tiered', 'full'}),
        ):
            value = os.environ.get(env, default)
            if value not in allowed:
                raise ValueError(f'{env} must be one of {sorted(allowed)}')
            modes[field] = value
        return cls(**modes,
            max_contexts=_integer('CODEPILOT_MAX_CONTEXTS', 2, 1, 8),
            restart_tasks=_integer('CODEPILOT_BROWSER_RESTART_TASKS', 100, 1, 10000),
            restart_seconds=_integer('CODEPILOT_BROWSER_RESTART_SECONDS', 1800, 10, 86400),
            minimum_ms=_integer('CODEPILOT_STABILITY_MIN_MS', 700, 500, 3000),
            quiet_ms=_integer('CODEPILOT_STABILITY_QUIET_MS', 500, 300, 1500),
            max_deep_nodes=_integer('CODEPILOT_MAX_DEEP_NODES', 3000, 3000, 30000),
            internal_scroll_samples=_integer('CODEPILOT_INTERNAL_SCROLL_SAMPLES', 6, 0, 24),
            internal_scroll_budget_ms=_integer('CODEPILOT_INTERNAL_SCROLL_BUDGET_MS', 6000, 1000, 15000))
