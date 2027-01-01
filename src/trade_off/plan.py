"""The capital plan: projects, what they cost each year, where they are and why they exist. Money is in $1,000s."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

import numpy as np

DATA = Path(__file__).with_name("data") / "toronto_2026_2035.csv"
CITY_WIDE = "CW"


@dataclass(frozen=True)
class Project:
    id: int
    program: str
    name: str
    ward: str
    ward_name: str
    category: str
    costs: tuple[int, ...]

    @cached_property
    def total(self) -> int:
        return sum(self.costs)

    @property
    def title(self) -> str:
        return self.name if self.ward == CITY_WIDE else f"{self.name}, {self.ward_name}"


@dataclass(frozen=True)
class Plan:
    years: tuple[int, ...]
    projects: tuple[Project, ...]

    @classmethod
    def load(cls, path: Path = DATA) -> Plan:
        with path.open(newline="") as f:
            rows = list(csv.DictReader(f))
        years = tuple(int(k) for k in rows[0] if k.isdigit())
        return cls(years, tuple(Project(int(r["id"]), r["program"], r["project"], r["ward"], r["ward_name"], r["category"],
                                        tuple(int(r[str(y)]) for y in years)) for r in rows))

    @cached_property
    def by_id(self) -> dict[int, Project]:
        return {p.id: p for p in self.projects}

    @cached_property
    def yearly(self) -> np.ndarray:
        return np.array([p.costs for p in self.projects]).sum(axis=0)

    @property
    def total(self) -> int:
        return int(self.yearly.sum())
