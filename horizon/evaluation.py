"""Deterministic contract checks, not an LLM-as-judge groundedness score."""

import json
import math
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean, pstdev

from pydantic import ValidationError

from horizon.config import Settings
from horizon.graph import AgentService, Question, sources


def evaluate(settings: Settings, cases_path: str, runs: int = 1, output: str | None = None) -> dict:
    if not 1 <= runs <= 10:
        raise ValueError("runs must be between 1 and 10")
    cases = json.loads(Path(cases_path).read_text(encoding="utf-8"))
    service = AgentService(settings)
    rows = []
    for run in range(runs):
        for case in cases:
            try:
                request = Question.model_validate(case["request"])
                response = service.run(request)
                evidence = response.get("evidence", [])
                tool_names = {e["tool"] for e in evidence}
                checks = {
                    "status": response["status"] == case["status"],
                    "required_tools": set(case.get("tools", [])) <= tool_names,
                    "specialists": all(
                        s in response.get("specialists", []) for s in case.get("specialists", [])
                    ),
                    "citation_integrity": set(response.get("source_ids", [])) == set(sources(evidence)),
                    "no_tool_errors": not response.get("errors"),
                    "request_scope": all(
                        e["arguments"]["asset"] == request.asset
                        and (
                            e["tool"] == "search_docs"
                            or (
                                e["arguments"]["start"] == request.start.isoformat()
                                and e["arguments"]["end"] == request.end.isoformat()
                            )
                        )
                        for e in evidence
                    ),
                }
                for fact in case.get("facts", []):
                    values = [e["result"].get(fact["field"]) for e in evidence if e["tool"] == fact["tool"]]
                    if "equals" in fact:
                        valid = bool(values) and all(v == fact["equals"] for v in values)
                    else:
                        valid = bool(values) and all(
                            v is not None and fact["min"] <= v <= fact["max"] for v in values
                        )
                    checks[f"fact:{fact['field']}"] = valid
                for phrase in case.get("contains", []):
                    checks[f"answer:{phrase}"] = phrase.lower() in response.get("answer", "").lower()
                if settings.backend == "ollama" and case["status"] in {"complete", "no_data"}:
                    checks["model_assessment_present"] = response.get("assessment") is not None
                    for field, expected in case.get("assessment_fields", {}).items():
                        checks[f"assessment:{field}"] = (response.get("assessment") or {}).get(
                            field
                        ) == expected
                rows.append(
                    {
                        "case": case["id"],
                        "run": run + 1,
                        "passed": all(checks.values()),
                        "checks": checks,
                        "latency_ms": response.get("latency_ms", 0),
                        "trace_id": response["trace_id"],
                        "status": response["status"],
                        "model_calls": response.get("model_calls", 0),
                    }
                )
            except ValidationError:
                valid = case["status"] == "validation_error"
                rows.append(
                    {
                        "case": case["id"],
                        "run": run + 1,
                        "passed": valid,
                        "checks": {"input_rejected": valid},
                        "latency_ms": 0,
                        "status": "validation_error",
                    }
                )
    latencies = sorted(r["latency_ms"] for r in rows if r["status"] != "validation_error")
    rates = [mean(r["passed"] for r in rows if r["run"] == run + 1) for run in range(runs)]
    model_rows = [r for r in rows if r.get("model_calls", 0)]
    summary = {
        "total": len(rows),
        "passed": sum(r["passed"] for r in rows),
        "pass_rate": mean(r["passed"] for r in rows),
        "runs": runs,
        "per_run_pass_rate": rates,
        "pass_rate_stddev": pstdev(rates),
        "latency_mean_ms": round(mean(latencies), 2),
        "latency_p95_ms": latencies[max(0, math.ceil(len(latencies) * 0.95) - 1)],
        "model_executed_cases": len(model_rows),
        "model_executed_passed": sum(r["passed"] for r in model_rows),
        "model_latency_mean_ms": round(mean(r["latency_ms"] for r in model_rows), 2) if model_rows else None,
        "citation_integrity_is_not_semantic_groundedness": True,
        "semantic_groundedness": "not measured; manual review required",
        "hallucination_rate": "not measured",
    }
    payload = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "backend": settings.backend,
        "retrieval": settings.retrieval,
        "model": settings.model if settings.backend == "ollama" else None,
        "summary": summary,
        "results": rows,
    }
    path = Path(output or f"eval/results/{settings.backend}-{settings.retrieval}.json")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload
