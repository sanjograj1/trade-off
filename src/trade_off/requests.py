"""Turns a sentence such as "protect the libraries" into rule changes. The model never picks projects to cut."""

from __future__ import annotations

import json
import re
from dataclasses import replace
from pathlib import Path
from typing import Literal, Protocol

import anthropic
from pydantic import BaseModel, Field, ValidationError

from .plan import CITY_WIDE, Plan
from .solver import Rules

MODEL = "claude-opus-5-6"
SAVED = Path(__file__).with_name("data") / "saved_requests.json"
INSTRUCTIONS = """You help a budget analyst change the rules that a budget optimizer follows. Turn the request into rule changes.

keep_program, keep_ward, keep_project: never cut or delay it. Target is the exact program name, ward number or project id.
set_cut: percent to cut from the whole budget. set_ward_limit, set_program_limit: most that any ward or program can lose, percent.
set_weight: how much a category matters, 1 to 5. Target is the exact category name.

Only use targets from the lists. Never say what will be cut: the optimizer decides that. If the request has no clear rule,
return no changes and ask one short question in `unclear`."""


class Change(BaseModel):
    action: Literal["keep_program", "keep_ward", "keep_project", "set_cut", "set_ward_limit", "set_program_limit", "set_weight"]
    target: str = Field(description="Empty for set_cut, set_ward_limit and set_program_limit")
    value: float = Field(description="0 for the keep actions")


class Request(BaseModel):
    changes: list[Change]
    unclear: str = Field(description="One short question, or empty")


class RequestFailed(RuntimeError):
    pass


class Reader(Protocol):
    def read(self, text: str, plan: Plan, rules: Rules) -> Request: ...


class ClaudeReader:
    def __init__(self, client: anthropic.Anthropic | None = None, model: str = MODEL) -> None:
        self._client = client or anthropic.Anthropic()
        self._model = model

    def read(self, text: str, plan: Plan, rules: Rules) -> Request:
        current = f"Now: cut {rules.cut:.0%}, ward limit {rules.ward_limit:.0%}, program limit {rules.program_limit:.0%}, " \
                  f"weights {json.dumps(dict(rules.weights))}"
        try:
            response = self._client.beta.messages.parse(
                model=self._model, max_tokens=16000, output_config={"effort": "low"},
                betas=["server-side-fallback-2026-07-01"], fallbacks="default",
                system=[{"type": "text", "text": f"{INSTRUCTIONS}\n\n{_lists(plan)}", "cache_control": {"type": "ephemeral"}}],
                messages=[{"role": "user", "content": f"{current}\n\nRequest: {text}"}], output_format=Request)
        except (ValidationError, json.JSONDecodeError) as e:
            raise RequestFailed("The reply could not be read. Try again") from e
        except anthropic.AuthenticationError as e:
            raise RequestFailed("Claude did not accept the sign-in. Check your API key") from e
        except anthropic.RateLimitError as e:
            raise RequestFailed("Claude is busy. Try again in a minute") from e
        except anthropic.APIStatusError as e:
            raise RequestFailed(f"Claude returned an error ({e.status_code})") from e
        except anthropic.APIConnectionError as e:
            raise RequestFailed("Claude could not be reached. Check your connection") from e
        if response.stop_reason != "end_turn" or response.parsed_output is None:
            raise RequestFailed(f"The model did not finish its answer ({response.stop_reason})")
        return response.parsed_output


class SavedReader:
    """Plays back sample replies, so the demo and the tests run without a key."""

    def __init__(self, path: Path = SAVED) -> None:
        self._replies = {_key(r["text"]): r for r in json.loads(path.read_text())}

    @property
    def samples(self) -> list[str]:
        return [r["text"] for r in self._replies.values()]

    def read(self, text: str, plan: Plan, rules: Rules) -> Request:
        try:
            return Request.model_validate(self._replies[_key(text)]["reply"])
        except KeyError:
            raise RequestFailed("The demo only knows the sample requests. Add a Claude key to write your own") from None


def apply(changes: list[Change], plan: Plan, rules: Rules) -> tuple[Rules, list[str]]:
    """Check each change against the real plan, and describe it in plain words."""
    programs = {p.program for p in plan.projects}
    wards = {p.ward: p.ward_name for p in plan.projects if p.ward != CITY_WIDE}
    said = []
    for c in changes:
        if c.action == "keep_program" and c.target in programs:
            rules = replace(rules, keep_programs=rules.keep_programs | {c.target})
            said.append(f"Keep everything in {c.target}")
        elif c.action == "keep_ward" and c.target in wards:
            rules = replace(rules, keep_wards=rules.keep_wards | {c.target})
            said.append(f"Keep everything in {wards[c.target]} (ward {c.target})")
        elif c.action == "keep_project" and c.target.isdigit() and int(c.target) in plan.by_id:
            rules = replace(rules, keep_projects=rules.keep_projects | {int(c.target)})
            said.append(f"Keep {plan.by_id[int(c.target)].title}")
        elif c.action == "set_weight" and c.target in rules.weights and 1 <= c.value <= 5:
            rules = replace(rules, weights={**rules.weights, c.target: round(c.value)})
            said.append(f"Set the importance of {c.target} to {round(c.value)} out of 5")
        elif c.action in {"set_cut", "set_ward_limit", "set_program_limit"} and 0 <= c.value <= 100:
            field = c.action.removeprefix("set_")
            rules = replace(rules, **{field: c.value / 100})
            said.append({"cut": "Cut the budget by {}%", "ward_limit": "No ward loses more than {}%",
                         "program_limit": "No program loses more than {}%"}[field].format(f"{c.value:g}"))
        else:
            raise RequestFailed(f"The reply named something that isn't in the plan: {c.target or c.value}")
    return rules, said


def _lists(plan: Plan) -> str:
    programs = "\n".join(sorted({p.program for p in plan.projects}))
    wards = "\n".join(sorted({f"{p.ward}: {p.ward_name}" for p in plan.projects if p.ward != CITY_WIDE}))
    categories = "\n".join(sorted({p.category for p in plan.projects}))
    projects = "\n".join(f"{p.id}: {p.title} ({p.program})" for p in plan.projects)
    return f"Programs:\n{programs}\n\nWards:\n{wards}\n\nCategories:\n{categories}\n\nProjects:\n{projects}"


def _key(text: str) -> str:
    return re.sub(r"\W+", " ", text).strip().lower()
