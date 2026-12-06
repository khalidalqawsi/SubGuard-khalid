"""EVL-03 v2 functional test cases that the other test files do not already cover.

Each test name starts with its test-case ID from
EVL-03_Functional_Test_Cases_FR1-FR8_v2.xlsx (FYP_2 folder).
"""

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from subguard import pipeline
from subguard.classifier.classifier import classify_service
from subguard.flow_capture.capturer import validate_public_url
from subguard.judge.claude_judge import ClaudeJudge, clause_for_requirement
from subguard.judge.judge import parse_judge_answer
from subguard.retriever.retriever import Retriever

from test_claude_judge import GOOD, FakeClient, _capture

CATALOG = json.loads(
    (Path(__file__).parents[1] / "data" / "requirement-clause-map.json").read_text(encoding="utf-8")
)


def _fake_stages(monkeypatch, events):
    monkeypatch.setattr(
        pipeline,
        "FlowCapturer",
        lambda _d: SimpleNamespace(
            capture=lambda url, flow_type, *_a, **_k: events.append(("capture", url, flow_type))
            or SimpleNamespace(screens=[1], output_dir="c")
        ),
    )
    monkeypatch.setattr(pipeline, "judge_main", lambda args: events.append(("judge", args)) or 0)
    monkeypatch.setattr(pipeline, "generate_reports", lambda *_a: [])


@pytest.mark.parametrize("flow_type", ["sign-up", "cancellation"])
def test_tc_fr1_01_02_accepts_url_and_flow_type(monkeypatch, flow_type):
    events = []
    _fake_stages(monkeypatch, events)
    result = pipeline.main(
        ["--url", "https://example.test/x", "--flow-type", flow_type, "--tiers", "tier-2"]
    )
    assert result == 0
    assert events[0] == ("capture", "https://example.test/x", flow_type)


def test_tc_fr1_03_rejects_unknown_flow_type():
    with pytest.raises(SystemExit) as stop:
        pipeline.main(["--url", "https://example.test/x", "--flow-type", "renewal"])
    assert stop.value.code == 2


def test_tc_fr1_04_requires_a_url():
    with pytest.raises(SystemExit) as stop:
        pipeline.main(["--flow-type", "sign-up"])
    assert stop.value.code == 2


def test_tc_fr2_03_training_provider_is_tier_one():
    result = classify_service(
        title="Professional certificate programmes",
        page_text="Enrol in our skills training and vocational training courses.",
    )
    assert result.tier1_applicable is True
    assert result.applicable_tiers == ("tier-1", "tier-2")


def test_tc_fr2_06_mixed_signals_go_to_manual_review():
    result = classify_service(page_text="Gym membership with live sports streaming included.")
    assert result.needs_manual_review is True


def test_tc_fr4_05_tier_one_rows_map_only_to_act_599_clauses():
    clauses = {c["clause_id"]: c for c in CATALOG["clauses"]}
    for requirement in CATALOG["requirements"]:
        if requirement["tier"] == "tier-1":
            for clause_id in requirement["clause_ids"]:
                assert clauses[clause_id]["source"].startswith("Consumer Protection Act 1999"), (
                    requirement["requirement_code"], clause_id
                )


def test_tc_fr6_03_met_answer_needs_no_element_or_fix():
    finding = parse_judge_answer(
        '{"verdict":"MET","confidence_percent":90,"rationale":"Price shown with tax.",'
        '"page_element":null,"remediation_text":null}',
        screen_count=1,
    )
    assert finding.verdict == "MET"
    assert finding.interface_element is None and finding.remediation_text is None


def test_tc_fr6_04_verdict_and_fix_come_from_one_call(tmp_path):
    flow_dir = _capture(tmp_path)
    from subguard.judge.judge import load_captured_flow

    flow = load_captured_flow(flow_dir / "manifest.json")
    requirement = next(r for r in CATALOG["requirements"] if r["requirement_code"] == "T2-01")
    client = FakeClient([json.dumps(GOOD)])
    judge = ClaudeJudge(model="test-model", screenshots_on=True, client=client)
    finding = judge.judge(flow, clause_for_requirement(Retriever(), requirement))
    assert len(client.calls) == 1
    assert finding.verdict == "PARTIAL" and finding.remediation_text


@pytest.mark.parametrize(
    "url",
    ["file:///etc/passwd", "http://localhost/admin", "http://192.168.1.10/plans"],
)
def test_tc_fr1_05_non_public_targets_are_refused(url):
    with pytest.raises(ValueError):
        validate_public_url(url)
