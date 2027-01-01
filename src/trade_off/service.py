"""Answers for the web page: the plan under a set of rules, and what it takes to keep one project."""

from __future__ import annotations

from collections import defaultdict
from functools import lru_cache
from typing import Any

import numpy as np
from pydantic import BaseModel, Field

from .plan import Plan, Project
from .requests import Reader, apply
from .solver import SMALL, Impossible, Rules, Solution, extra_money, solve, spending

TIE = 0.002  # Plans this close are as good as equal: it is also how exactly the solver works.


class RulesIn(BaseModel):
    cut: float = Field(default=0.10, ge=0, le=0.6)
    weights: dict[str, int] = Field(default_factory=lambda: dict(Rules().weights))
    ward_limit: float = Field(default=0.25, ge=0, le=1)
    program_limit: float = Field(default=0.35, ge=0, le=1)
    keep_programs: list[str] = []
    keep_wards: list[str] = []
    keep_projects: list[int] = []

    def rules(self) -> Rules:
        if self.weights.keys() != Rules().weights.keys() or not all(1 <= w <= 5 for w in self.weights.values()):
            raise Impossible("Each kind of project needs an importance from 1 to 5")
        return Rules(cut=self.cut, weights=self.weights, ward_limit=self.ward_limit, program_limit=self.program_limit,
                     keep_programs=frozenset(self.keep_programs), keep_wards=frozenset(self.keep_wards),
                     keep_projects=frozenset(self.keep_projects))

    @classmethod
    def of(cls, r: Rules) -> RulesIn:
        return cls(cut=r.cut, weights=dict(r.weights), ward_limit=r.ward_limit, program_limit=r.program_limit,
                   keep_programs=sorted(r.keep_programs), keep_wards=sorted(r.keep_wards), keep_projects=sorted(r.keep_projects))


class TradeOff:
    def __init__(self, plan: Plan, reader: Reader) -> None:
        self.plan, self._reader = plan, reader
        self._solve = lru_cache(maxsize=64)(lambda key: solve(plan, RulesIn.model_validate_json(key).rules()))

    def result(self, given: RulesIn) -> dict[str, Any]:
        given.rules()
        s = self._best(given)
        lost: dict[str, int] = defaultdict(int)
        totals: dict[str, int] = defaultdict(int)
        for p in self.plan.projects:
            totals[p.program] += p.total
            if s.status(p.id) == "cut":
                lost[p.program] += p.total
        changed = [self._line(p, s) for p in self.plan.projects if s.status(p.id) != "kept"]
        return {"total": self.plan.total, "available": round(self.plan.total * (1 - given.cut)),
                "spent": int(spending(self.plan, s).sum()), "kept": sum(d == 0 for d in s.delays.values()),
                "small": sum(p.total < SMALL for p in self.plan.projects), "harm": s.harm,
                "changed": sorted(changed, key=lambda c: -c["cost"]),
                "programs": [{"name": n, "lost": v, "share": v / totals[n]} for n, v in sorted(lost.items(), key=lambda i: -i[1])]}

    def what_would_it_take(self, given: RulesIn, project: int) -> dict[str, Any]:
        p, rules, base = self.plan.by_id[project], given.rules(), self._best(given)
        answer: dict[str, Any] = {"project": self._line(p, base), "extra_money": round(extra_money(self.plan, rules, base, p)),
                                  "swap": None, "impossible": None}
        try:
            other = solve(self.plan, rules, force={project: 0}, near=base)
        except Impossible as e:
            return answer | {"impossible": str(e)}
        moved = [q for q in self.plan.projects if q.id != project and base.delays.get(q.id) != other.delays.get(q.id)]
        harm = other.harm / base.harm - 1 if base.harm else 0.0
        return answer | {"swap": {
            "worse_off": [self._line(q, other) for q in moved if _worse(base, other, q)],
            "better_off": [self._line(q, other) for q in moved if not _worse(base, other, q)],
            "harm": harm, "tie": harm < TIE}}

    def read(self, text: str, given: RulesIn) -> dict[str, Any]:
        rules = given.rules()
        reply = self._reader.read(text, self.plan, rules)
        new, said = apply(reply.changes, self.plan, rules)
        return {"changes": said, "unclear": reply.unclear, "rules": RulesIn.of(new).model_dump()}

    def _best(self, given: RulesIn) -> Solution:
        return self._solve(RulesIn.of(given.rules()).model_dump_json())

    @staticmethod
    def _line(p: Project, s: Solution) -> dict[str, Any]:
        return {"id": p.id, "title": p.title, "program": p.program, "category": p.category, "cost": p.total,
                "status": s.status(p.id), "delay": s.delays.get(p.id, 0),
                "years": np.array(p.costs).tolist()}


def _worse(before: Solution, after: Solution, p: Project) -> bool:
    last = 99  # A cut is worse than any delay.
    return after.delays.get(p.id, last) > before.delays.get(p.id, last)
