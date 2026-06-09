from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Mapping


@dataclass(slots=True)
class RawJob:
    source: str
    title: str = ""
    company: str = ""
    city: str = ""
    salary: str = ""
    jd: str = ""
    url: str = ""
    payload: Mapping[str, Any] = field(default_factory=dict)


class BaseScraper(ABC):
    @abstractmethod
    def fetch(self, keyword: str, city: str, pages: int) -> list[RawJob]:
        raise NotImplementedError
