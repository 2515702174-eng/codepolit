import os
from dataclasses import dataclass


def integer(name, default, low, high):
    value = int(os.environ.get('CODEPILOT_BACKEND_REVIEW_' + name, default))
    if not low <= value <= high:
        raise ValueError('Invalid backend review budget: ' + name)
    return value


@dataclass(frozen=True)
class Settings:
    max_input_bytes: int = 5242880
    max_queued_tasks: int = 8
    task_timeout_seconds: int = 120
    retention_days: int = 7

    @classmethod
    def load(cls):
        return cls(integer('MAX_INPUT_BYTES', 5242880, 1024, 5242880),
                   integer('MAX_QUEUED_TASKS', 8, 1, 100),
                   integer('TASK_TIMEOUT_SECONDS', 120, 1, 120),
                   integer('RETENTION_DAYS', 7, 1, 30))
