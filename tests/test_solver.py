from dataclasses import replace
from itertools import product

import numpy as np
import pytest

from trade_off.plan import Plan, Project
from trade_off.solver import DELAYS, Impossible, Rules, budget, extra_money, harm, solve, spending

REPAIR, SERVICE = "State of Good Repair", "Service Improvement and Enhancement"
OPEN = Rules(ward_limit=1, program_limit=1)


def project(i, costs, category=REPAIR, ward="CW", program="Roads"):
    return Project(i, program, f"Project {i}", ward, f"Ward {ward}", category, tuple(c * 1000 for c in costs))


def small_plan(*projects):
    return Plan((2026, 2027, 2028), projects)


@pytest.fixture(scope="module")
def toronto():
    return Plan.load()


def test_matches_a_full_search():
    rng = np.random.default_rng(4)
    for trial in range(12):
        plan = small_plan(*(project(i, rng.integers(3, 20, 3).tolist(), [REPAIR, SERVICE][i % 2]) for i in range(5)))
        rules = replace(OPEN, cut=0.1 + trial * 0.04)
        room = budget(plan, rules)
        plans = [list(zip(plan.projects, choice, strict=True)) for choice in product((*DELAYS, None), repeat=5)]
        best = min(sum(harm(p, d, rules) for p, d in chosen) for chosen in plans
                   if (np.cumsum(sum((shift(p, d) for p, d in chosen), np.zeros(3))) <= room + 1e-6).all())
        assert solve(plan, rules, gap=0).harm == pytest.approx(best)


def shift(p, delay):
    return np.zeros(3) if delay is None else np.array([0] * delay + list(p.costs[:3 - delay]))


def test_no_cut_changes_nothing(toronto):
    s = solve(toronto, Rules(cut=0))
    assert s.harm == 0 and len(s.delays) == len(toronto.projects) and set(s.delays.values()) == {0}


@pytest.mark.parametrize("cut", [0.05, 0.1, 0.25])
def test_real_plan_obeys_every_rule(toronto, cut):
    rules = Rules(cut=cut, keep_programs=frozenset({"Toronto Public Library"}))
    s = solve(toronto, rules)
    assert (np.cumsum(spending(toronto, s)) <= budget(toronto, rules) + 1).all()
    for key, limit in (("ward", rules.ward_limit), ("program", rules.program_limit)):
        for name in {getattr(p, key) for p in toronto.projects} - {"CW"}:
            group = [p for p in toronto.projects if getattr(p, key) == name]
            assert sum(p.total for p in group if s.status(p.id) == "cut") <= limit * sum(max(p.total, 0) for p in group) + 1
    protected = [p for p in toronto.projects if p.category in {"Health and Safety", "Legislated"}
                 or p.program == "Toronto Public Library"]
    assert protected and all(s.status(p.id) == "kept" for p in protected)


def test_keeping_a_cut_project_never_beats_the_best_plan(toronto):
    rules = Rules()
    best = solve(toronto, rules)
    for p in [p for p in toronto.projects if best.status(p.id) == "cut"][:15]:
        other = solve(toronto, rules, force={p.id: 0}, near=best)
        assert other.status(p.id) == "kept" and other.harm >= best.harm * 0.997


def test_extra_money_is_exactly_enough(toronto):
    rules = Rules()
    best = solve(toronto, rules)
    p = next(p for p in toronto.projects if best.status(p.id) == "cut")
    spent = np.cumsum(spending(toronto, best) + np.array(p.costs))
    assert (spent - budget(toronto, rules)).max() == pytest.approx(extra_money(toronto, rules, best, p))


def test_says_when_the_rules_cannot_be_met(toronto):
    with pytest.raises(Impossible, match="cost more than the money"):
        solve(toronto, Rules(cut=0.3, keep_programs=frozenset(p.program for p in toronto.projects)))
    with pytest.raises(Impossible, match="No plan fits"):
        solve(toronto, Rules(cut=0.3, program_limit=0.02))
