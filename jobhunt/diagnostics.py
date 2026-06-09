from __future__ import annotations

import importlib.util


RUNTIME_DEPENDENCIES = ("openai", "DrissionPage")


def dependency_report() -> dict[str, bool]:
    return {name: importlib.util.find_spec(name) is not None for name in RUNTIME_DEPENDENCIES}
