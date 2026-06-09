from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Protocol


StepFn = Callable[[], str]


class Logger(Protocol):
    def log(self, message: str) -> None:
        ...


@dataclass(slots=True)
class StepResult:
    name: str
    ok: bool
    message: str


def run_steps(steps: Iterable[tuple[str, StepFn]], console: Logger | None = None) -> list[StepResult]:
    results: list[StepResult] = []
    for name, step in steps:
        _log(console, f"run.step.start name={name}")
        try:
            message = step()
        except Exception as exc:
            message = str(exc)
            results.append(StepResult(name=name, ok=False, message=message))
            _log(console, f"run.step.error name={name} error={message}")
            continue
        results.append(StepResult(name=name, ok=True, message=message))
        _log(console, f"run.step.done name={name} message={message}")
    return results


def _log(console: Logger | None, message: str) -> None:
    if console is not None:
        console.log(message)
