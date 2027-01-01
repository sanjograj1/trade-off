"""Chooses which projects to keep, delay or cut when the money shrinks.

This is a mixed-integer program. Each project is kept, delayed one or two years, or cut. We minimize the harm:
dollars cut, times how much that kind of project matters. A delay counts as a small part of a cut.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping
from dataclasses import dataclass, field

import highspy
import numpy as np

from .plan import CITY_WIDE, Plan, Project

SMALL = 5_000  # Projects under $5M are always kept: they are many, and together they barely move the total.
DELAYS = (0, 1, 2)
STABILITY = 0.05  # In a what-if, changing an earlier decision costs this share of cutting the project.


class Impossible(ValueError):
    pass


@dataclass(frozen=True)
class Rules:
    cut: float = 0.10
    weights: Mapping[str, int] = field(default_factory=lambda: {
        "State of Good Repair": 4, "Growth Related": 3, "Service Improvement and Enhancement": 2})
    delay_harm: float = 0.10
    ward_limit: float = 0.25
    program_limit: float = 0.35
    keep_programs: frozenset[str] = frozenset()
    keep_wards: frozenset[str] = frozenset()
    keep_projects: frozenset[int] = frozenset()

    def must_keep(self, p: Project) -> bool:
        return (p.category not in self.weights or p.total < SMALL or min(p.costs) < 0 or p.program in self.keep_programs
                or p.ward in self.keep_wards or p.id in self.keep_projects)


@dataclass(frozen=True)
class Solution:
    """Delay in years for each project that is not cut. A project missing from `delays` is cut."""
    delays: dict[int, int]
    harm: float
    gap: float

    def status(self, project: int) -> str:
        delay = self.delays.get(project)
        return "cut" if delay is None else "delayed" if delay else "kept"


def shifted(costs: Collection[int], delay: int) -> np.ndarray:
    """Costs after a delay. Anything pushed past the last year leaves the plan."""
    c = np.array(costs)
    return c if delay == 0 else np.concatenate([np.zeros(delay, dtype=int), c[:-delay]])


def harm(p: Project, delay: int | None, rules: Rules) -> float:
    weight = rules.weights.get(p.category, 5)
    if delay is None:
        return float(weight * p.total)
    pushed_out = p.total - shifted(p.costs, delay).sum()
    return float(weight * (pushed_out + rules.delay_harm * delay * (p.total - pushed_out)))


def budget(plan: Plan, rules: Rules) -> np.ndarray:
    """Money available up to the end of each year. Unspent money carries forward, but nothing is borrowed from later."""
    return np.cumsum(plan.yearly) * (1 - rules.cut)


def solve(plan: Plan, rules: Rules, *, force: Mapping[int, int] | None = None, near: Solution | None = None,
          seconds: float = 8.0, gap: float = 0.002) -> Solution:
    """Find the least harmful plan. `force` fixes a project's delay, and `near` keeps other decisions stable."""
    force = force or {}
    h = highspy.Highs()
    h.setOptionValue("output_flag", False)
    h.setOptionValue("time_limit", seconds)
    h.setOptionValue("mip_rel_gap", gap)
    h.setOptionValue("random_seed", 1)

    choices: dict[int, dict[int, highspy.highs_var]] = {}
    spent = np.zeros(len(plan.years))
    terms: list[list] = [[] for _ in plan.years]
    objective, fixed_harm = [], 0.0
    losses: dict[tuple[str, str], list] = {}
    totals: dict[tuple[str, str], int] = {}
    for p in plan.projects:
        groups = [("program", p.program)] + ([("ward", p.ward)] if p.ward != CITY_WIDE else [])
        for g in groups:
            totals[g] = totals.get(g, 0) + max(p.total, 0)
        if p.id in force or rules.must_keep(p):
            delay = force.get(p.id, 0)
            spent += np.cumsum(shifted(p.costs, delay))
            fixed_harm += harm(p, delay, rules)
            continue
        cut_harm = harm(p, None, rules)
        x = {d: h.addBinary() for d in DELAYS}
        choices[p.id] = x
        h.addConstr(sum(x.values()) <= 1)
        fixed_harm += cut_harm
        for d, v in x.items():
            objective.append((harm(p, d, rules) - cut_harm) * v)
            for y, c in enumerate(np.cumsum(shifted(p.costs, d))):
                if c:
                    terms[y].append(int(c) * v)
        if near:
            before = near.delays.get(p.id)
            fee = STABILITY * cut_harm
            objective.append(fee * sum(x.values()) if before is None else -fee * x[before])
        for g in groups:
            losses.setdefault(g, []).append(p.total * (1 - sum(x.values())))
    room = budget(plan, rules) - spent
    if (room < 0).any():
        year = plan.years[int(np.argmax(room < 0))]
        raise Impossible(f"The projects you want to keep cost more than the money available by {year}")
    for y, used in enumerate(terms):
        if used:
            h.addConstr(sum(used) <= float(room[y]))
    limits = {"program": rules.program_limit, "ward": rules.ward_limit}
    for group, lost in losses.items():
        h.addConstr(sum(lost) <= limits[group[0]] * totals[group])
    if objective:
        # The constant matters: without it the accuracy target is measured against the wrong total.
        h.minimize(sum(objective) + fixed_harm)
    if h.getInfo().primal_solution_status != highspy.SolutionStatus.kSolutionStatusFeasible and objective:
        raise Impossible("No plan fits these rules. Try a smaller cut, higher limits, or fewer protected projects")

    delays = {p.id: force.get(p.id, 0) for p in plan.projects if p.id in force or rules.must_keep(p)}
    for project, x in choices.items():
        chosen = [d for d, v in x.items() if h.val(v) > 0.5]
        if chosen:
            delays[project] = chosen[0]
    total = sum(harm(p, delays.get(p.id), rules) for p in plan.projects if not (rules.must_keep(p) and delays.get(p.id) == 0))
    return Solution(delays, total, float(h.getInfo().mip_gap) if objective else 0.0)


def spending(plan: Plan, solution: Solution) -> np.ndarray:
    return sum((shifted(p.costs, solution.delays[p.id]) for p in plan.projects if p.id in solution.delays),
               np.zeros(len(plan.years), dtype=int))


def extra_money(plan: Plan, rules: Rules, solution: Solution, project: Project) -> float:
    """New money needed to keep a project on time without touching any other decision."""
    now = np.array(project.costs) - (shifted(project.costs, solution.delays[project.id]) if project.id in solution.delays else 0)
    over = np.cumsum(spending(plan, solution) + now) - budget(plan, rules)
    return float(max(over.max(), 0))
