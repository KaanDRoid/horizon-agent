# Evidence-first renewable asset agents

**Prototype · synthetic data · local inference**

## Problem and demonstration

Renewable asset teams need explanations that connect performance changes to operational records without turning incomplete evidence into a confident diagnosis. This prototype investigates a synthetic solar, wind and battery portfolio, calculates metrics through read-only tools, retrieves relevant documentation and preserves the execution trail.

The central scenario is a solar inverter overtemperature alarm with reduced production and a contradictory restoration note. An Asset Manager investigation hands its evidence to an O&M specialist when an overlapping alarm is found. A second scenario demonstrates why forecast error must exclude missing observations. The battery scenario separates gross charging/discharging from net energy.

There is no connection to any real platform or equipment; all data is synthetic. This is a personal prototype, not production software.

## Architecture and trade-offs

A LangGraph workflow contains a deterministic role/intent router and three specialist nodes: asset management, O&M and analysis. Asset Owner shares the asset-management workflow; Trader requests are explicitly unsupported because there is no market dataset. The specialists share source-bearing evidence. A bounded asset-to-O&M hand-off makes delegation inspectable. At this scale, a single agent would be simpler; the graph demonstrates explicit responsibilities and execution policy rather than a claim that more agents always improve quality.

In actual-model mode, Ollama serves `qwen3:8b`. Specialists select tools through the chat tool-calling protocol, with four model turns and six tool calls permitted per specialist. A prose-only response with missing evidence triggers a correction inside the same budget. Incomplete runs remain `partial`; model failures never silently switch to the deterministic replay baseline. A final structured model call supplies interpretation, cited source IDs and uncertainty.

Four typed tools query telemetry, overlapping alarms, historical day-ahead forecasts and documents. DuckDB stores 6,618 observed hourly rows and 6,624 forecast rows across June–August 2026. Parameterised read-only SQL and request-scope validation prevent the model from changing the selected asset or date interval. Eight short synthetic guides/logbook entries are indexed as individual chunks in Chroma using local `nomic-embed-text` embeddings. Retrieval filters by asset plus shared methodology. Corpus/model-name changes create a new collection.

The evidence report renders numeric tool results directly; model interpretation is separate and requires human review. Source-ID validation rejects fabricated references but does not validate the semantics of every sentence. JSON traces record prompts, model responses, arguments, retrieved text, hand-off reasons, failures, elapsed time and feedback. The FastAPI viewer exposes both evidence and the underlying trace.

## Validation and measured results

The automated suite contains 22 development scenarios: anomalies, hand-offs, numerical bounds, missing observations, empty windows, alarm boundaries, unsupported actions and invalid requests. It checks workflow contracts, required tools, argument scope, citation integrity and latency. These fixtures are not a held-out generalisation benchmark.

- **Python tests:** 20 passed, including failed-model handling, rejected source IDs, scoped tool access, API/feedback behavior, bounded prose-only failure, successful retry recovery, battery flow accounting and rejection of contradictory battery direction.
- **Replay baseline:** 66/66 case-runs passed across three repetitions. This checks deterministic infrastructure and is not a model-quality score. Machine-readable results: [replay-lexical.json](eval/results/replay-lexical.json).
- **Final Qwen3:8b + Chroma evaluation:** 44/44 contract checks passed across two repetitions of all 22 cases. Of these, **24/24 executed the model**; the other 20 exercised input validation and policy refusals. Mean latency among model-executed cases was **40.96 seconds**. P95 among all valid requests (including refusals) was **68.87 seconds**. Both run pass rates were 100%, with zero observed pass-rate variation in this small development set. Results: [ollama-chroma.json](eval/results/ollama-chroma.json); [versions and source hashes](eval/results/provenance.json). These are observed local timings, not an isolated production load benchmark.
- **Initial actual-model smoke test:** 4/5 passed. The battery request returned a promise to query data but made no tool call. The service returned `partial`; this failure motivated the bounded missing-evidence correction. The original result remains available in [ollama-smoke.json](eval/results/ollama-smoke.json).

Solar evidence for August 18–22 contains **175.59 MWh observed versus 320.38 MWh synthetic expected**, with **78.91% technical availability** over 96 observed hours. The actual/expected ratio is not an IEC performance ratio. For wind on August 25, the forecast joins only **18 of 24 hours**; the six missing observations are not zero-filled. Alarm closure and a restoration note do not independently prove root-cause resolution.

There is no automated semantic groundedness or hallucination-rate claim. In a [manually inspected solar interpretation](docs/examples/solar-interpretation-review.json), the model correctly surfaced the conflicting note but also described the issue as unresolved until alarm closure. That phrasing overstates what the alarm record proves. This is why deterministic fact checks and valid source IDs are insufficient to certify model prose. [The review rubric](docs/manual-review.md) describes claim-level assessment against the same trace.

A subsequent [battery interpretation](docs/examples/battery-interpretation-before-fix.json) quoted correct values but inverted the sign convention. The tool now explicitly returns `net_flow` and its convention (discharge minus charge); the structured assessment must copy the computed direction or it is rejected. The guide and synthesis prompt also explain why a null battery energy ratio is intentional. This is a targeted consistency guard, not a general semantic verifier.

The [corrected battery rerun](docs/examples/battery-after-fix.json) explains net charging correctly. A [remaining forecast draft](docs/examples/forecast-sign-review.json) reverses the interpretation of negative actual-minus-forecast bias: the forecast is higher on average, not lower. These assistant-performed spot checks demonstrate a remaining prose-quality limitation; no domain expert has signed off the interpretations.

## Operational boundaries and production work

This is a local prototype, not production-grade asset advice. The dataset is a seeded training fixture, not a validated physical simulator; battery state of charge and degradation are not modelled. Forecasts are synthetic historical day-ahead records, not live future forecasts. Documents can be retrieved outside their event dates and must be interpreted against the requested window.

The API defaults to loopback and serialises investigations within one process. Selected roles are workflow hints, not authentication or tenant isolation. There are no write, trade or equipment-control tools. Keyword refusals are a small supplementary policy, not a general prompt-injection detector. Traces retain full input text; production would need redaction, access control and retention enforcement.

Production work includes authenticated asset authorisation, tenant-aware retrieval, real data connectors, durable execution/cancellation, service-wide concurrency limits, deployment monitoring and a larger held-out evaluation set reviewed by renewable-domain experts. The optional Dockerfile and CI workflow are supplied; Docker execution was not validated because the local daemon was unavailable. HTTP/API checks passed, but browser visual automation was unavailable in the session.

## Reproduce

Run `scripts/start-demo.ps1 -Backend ollama` and open `http://127.0.0.1:8000`. The launcher prepares local models and the embedding index. `Start Demo.cmd` provides the same Windows entry point. `Start Replay.cmd` runs without a language model. See [README](README.md) for exact evaluation commands and [the five-minute script](docs/demo-script.md) for a demonstration sequence.
