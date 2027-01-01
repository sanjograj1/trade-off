from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from trade_off.api import create_app
from trade_off.plan import Plan
from trade_off.requests import Change, ClaudeReader, Request, RequestFailed, SavedReader, apply
from trade_off.service import RulesIn, TradeOff
from trade_off.solver import Rules

PLAN = Plan.load()


@pytest.fixture(scope="module")
def http():
    reader = SavedReader()
    return TestClient(create_app(TradeOff(PLAN, reader), reader.samples, live=False))


def test_request_changes_the_rules_and_then_the_plan(http):
    rules = RulesIn().model_dump()
    reply = http.post("/api/requests", json={"text": "Don't touch cycling", "rules": rules}).json()
    assert reply["changes"] == ["Keep Cycling Infrastructure"]
    before = http.post("/api/result", json=rules).json()
    after = http.post("/api/result", json=reply["rules"]).json()
    assert 626 in {c["id"] for c in before["changed"]} and 626 not in {c["id"] for c in after["changed"]}
    assert after["spent"] <= after["available"]


def test_what_it_takes_names_the_losers(http):
    rules = RulesIn().model_dump()
    answer = http.post("/api/what-would-it-take", json={"rules": rules, "project": 626}).json()
    assert answer["extra_money"] > 0 and answer["swap"]["worse_off"]
    assert all(p["status"] != "kept" for p in answer["swap"]["worse_off"])
    assert http.post("/api/what-would-it-take", json={"rules": rules, "project": 99999}).status_code == 404


def test_every_sample_is_understood(http):
    for text in http.get("/api/start").json()["samples"]:
        reply = http.post("/api/requests", json={"text": text, "rules": RulesIn().model_dump()}).json()
        assert bool(reply["changes"]) != bool(reply["unclear"])


@pytest.mark.parametrize("change", [
    Change(action="keep_program", target="Department of Magic", value=0), Change(action="keep_project", target="99999", value=0),
    Change(action="set_cut", target="", value=300), Change(action="set_weight", target="Growth Related", value=50)])
def test_made_up_targets_are_refused(change):
    with pytest.raises(RequestFailed):
        apply([change], PLAN, Rules())


def test_claude_sees_the_plan_but_only_returns_rules():
    seen = {}

    def parse(**request):
        seen.update(request)
        return SimpleNamespace(stop_reason="end_turn", parsed_output=Request(changes=[], unclear="Which one?"))
    client = SimpleNamespace(beta=SimpleNamespace(messages=SimpleNamespace(parse=parse)))
    assert ClaudeReader(client).read("Help", PLAN, Rules()).unclear == "Which one?"
    assert "626: Cycling Infrastructure" in seen["system"][0]["text"] and seen["output_format"] is Request
