import json
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from horizon.api import create_app
from horizon.evaluation import evaluate
from horizon.graph import AgentService, Question
from horizon.rag import Retriever
from horizon.tools import ToolService, Window


def question(**kwargs):
    return Question.model_validate(
        dict(
            asset="solar-01",
            start="2026-08-18",
            end="2026-08-22",
            question="Explain energy underperformance and conflicting records",
            **kwargs,
        )
    )


def test_regression_dataset(settings, tmp_path):
    result = evaluate(settings, "eval/cases.json", runs=1, output=str(tmp_path / "results.json"))
    assert result["summary"]["passed"] == result["summary"]["total"], [
        r for r in result["results"] if not r["passed"]
    ]


def test_energy_is_sum_of_hourly_power(settings):
    import duckdb

    scope = Window(asset="solar-01", start="2026-08-18", end="2026-08-19")
    result = ToolService(settings).execute("asset", "query_timeseries", scope.model_dump(mode="json"), scope)
    with duckdb.connect(str(settings.database), read_only=True) as db:
        rows = db.execute(
            "SELECT power_mw FROM telemetry WHERE asset='solar-01' "
            "AND ts >= '2026-08-18' AND ts < '2026-08-19'"
        ).fetchall()
    assert len(rows) == 24
    assert result["energy_mwh"] == pytest.approx(sum(r[0] for r in rows))


@pytest.mark.parametrize(
    "tool,args",
    [
        ("execute_shell", {"command": "whoami"}),
        ("get_forecast", {"asset": "solar-01", "start": "2026-08-18", "end": "2026-08-22"}),
        ("query_timeseries", {"asset": "wind-01", "start": "2026-08-18", "end": "2026-08-22"}),
        ("query_timeseries", {"asset": "solar-01", "start": "2026-08-17", "end": "2026-08-22"}),
        (
            "get_alarms",
            {"asset": "solar-01", "start": "2026-08-18", "end": "2026-08-22", "sql": "DROP TABLE alarms"},
        ),
    ],
)
def test_tool_policy_blocks_unsafe_or_out_of_scope_calls(settings, tool, args):
    with pytest.raises(ValueError):
        ToolService(settings).execute("om", tool, args, question())


def test_handoff_and_trace(settings):
    response = AgentService(settings).run(question())
    assert response["specialists"] == ["asset", "om"]
    trace = json.loads((settings.data_dir / "traces" / f"{response['trace_id']}.json").read_text())
    handoff = next(e for e in trace["events"] if e["kind"] == "handoff")
    assert handoff["shared_source_ids"]
    assert trace["backend"] == "replay" and trace["model"] is None


def test_api_validation_feedback_and_trace_paths(settings):
    with TestClient(create_app(settings)) as client:
        assert client.get("/").status_code == 200
        assert client.get("/health").json()["status"] == "ready"
        assert client.post("/ask", json={}).status_code == 422
        response = client.post("/ask", json=question().model_dump(mode="json")).json()
        trace_id = response["trace_id"]
        assert client.get(f"/traces/{trace_id}").status_code == 200
        assert client.get("/traces/not-a-trace").status_code == 404
        assert client.post(f"/traces/{trace_id}/feedback", json={"helpful": True}).json() == {"saved": True}


class BrokenBackend:
    def chat(self, *args, **kwargs):
        raise TimeoutError("simulated model timeout")


def test_model_failure_is_visible_no_replay_fallback(settings):
    response = AgentService(replace(settings, backend="ollama"), BrokenBackend()).run(question())
    assert response["status"] == "partial"
    assert response["evidence"] == []
    assert "timeout" in response["errors"][0]


class ScriptedBackend:
    def __init__(self, invalid_citation=False):
        self.invalid_citation = invalid_citation

    def chat(self, messages, tools=None, schema=None):
        if schema:
            source_ids = json.loads(messages[1]["content"])["allowed_source_ids"]
            return {
                "role": "assistant",
                "content": json.dumps(
                    {
                        "text": "Evidence collected; review required.",
                        "source_ids": ["invented-source"] if self.invalid_citation else source_ids,
                        "uncertainty": "Synthetic evidence; root cause is not established.",
                    }
                ),
            }
        if messages[-1]["role"] == "tool":
            return {"role": "assistant", "content": "Done"}
        scope = {"asset": "solar-01", "start": "2026-08-18T00:00:00", "end": "2026-08-22T00:00:00"}
        return {
            "role": "assistant",
            "content": "",
            "tool_calls": [
                {
                    "function": {
                        "name": name,
                        "arguments": {"asset": "solar-01", "query": "conflicting inverter logbook"}
                        if name == "search_docs"
                        else scope,
                    }
                }
                for name in ("query_timeseries", "get_alarms", "search_docs")
            ],
        }


def test_model_tool_protocol_and_synthesis(settings):
    response = AgentService(replace(settings, backend="ollama"), ScriptedBackend()).run(question())
    assert response["status"] == "complete"
    assert response["assessment"] is not None
    assert len(response["evidence"]) >= 3


class ProseOnlyBackend:
    def chat(self, *args, **kwargs):
        return {"role": "assistant", "content": "I will call a tool now."}


def test_prose_promise_does_not_complete_workflow(settings):
    result = AgentService(replace(settings, backend="ollama"), ProseOnlyBackend()).run(question())
    assert result["status"] == "partial"
    assert any("Incomplete asset evidence" in e for e in result["errors"])
    trace = json.loads((settings.data_dir / "traces" / f"{result['trace_id']}.json").read_text())
    assert len([e for e in trace["events"] if e["kind"] == "model_request"]) == 4


class RetryBackend(ScriptedBackend):
    def __init__(self):
        super().__init__()
        self.first = True

    def chat(self, *args, **kwargs):
        if self.first:
            self.first = False
            return {"role": "assistant", "content": "I will query the data."}
        return super().chat(*args, **kwargs)


def test_missing_tool_retry_can_recover(settings):
    result = AgentService(replace(settings, backend="ollama"), RetryBackend()).run(question())
    assert result["status"] == "complete"
    assert result["assessment"]


def test_fabricated_citation_rejected(settings):
    response = AgentService(replace(settings, backend="ollama"), ScriptedBackend(True)).run(question())
    assert response["assessment"] is None
    assert response["status"] == "partial"
    assert "unsupported source IDs" in response["errors"][-1]


def test_retrieval_filters_other_assets(settings):
    result = Retriever(settings).search("wind curtailment inverter alarm", "solar-01")
    assert all(d["asset"] in {"solar-01", "all"} for d in result["documents"])


@pytest.mark.parametrize(
    "start,end,direction",
    [
        ("2026-08-18T10:00:00", "2026-08-18T14:00:00", "net charging"),
        ("2026-08-18T18:00:00", "2026-08-18T22:00:00", "net discharging"),
        ("2026-08-18T00:00:00", "2026-08-18T01:00:00", "balanced"),
    ],
)
def test_battery_energy_direction(settings, start, end, direction):
    scope = Window(asset="battery-01", start=start, end=end)
    result = ToolService(settings).execute("asset", "query_timeseries", scope.model_dump(mode="json"), scope)
    assert result["net_flow"] == direction
    assert result["energy_mwh"] == pytest.approx(result["discharge_mwh"] - result["charge_mwh"])
    assert result["actual_to_expected"] is None


class WrongBatteryBackend(ScriptedBackend):
    def chat(self, *args, **kwargs):
        message = super().chat(*args, **kwargs)
        for call in message.get("tool_calls", []):
            call["function"]["arguments"]["asset"] = "battery-01"
        if kwargs.get("schema"):
            payload = json.loads(message["content"])
            payload["battery_net_flow"] = "net discharging"
            message["content"] = json.dumps(payload)
        return message


def test_contradictory_battery_assessment_rejected(settings):
    request = Question(
        asset="battery-01", start="2026-08-18", end="2026-08-22", question="Explain battery energy"
    )
    result = AgentService(replace(settings, backend="ollama"), WrongBatteryBackend()).run(request)
    assert result["status"] == "partial"
    assert result["assessment"] is None
    assert "contradicts computed net flow" in result["errors"][-1]


def test_chroma_index_with_fake_embeddings(settings, tmp_path, monkeypatch):
    import shutil

    local = replace(settings, data_dir=tmp_path, retrieval="chroma")
    shutil.copy(settings.data_dir / "documents.json", tmp_path / "documents.json")
    retriever = Retriever(local)
    monkeypatch.setattr(retriever, "embed", lambda texts: [[1.0, 0.5, 0.1] for _ in texts])
    assert retriever.ingest() == 8
    results = retriever.search("inverter", "solar-01")
    assert len(results["documents"]) == 4
    assert all(not d["id"].startswith("wind") for d in results["documents"])
