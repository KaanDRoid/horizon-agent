# Five-minute demo script

**0:00 — Problem.** “This is an independent synthetic-data prototype for renewable asset decision support. It investigates underperformance and keeps every conclusion traceable. It does not control equipment.” Show the active backend label.

**0:30 — Solar investigation.** Choose the inverter/conflicting-records scenario. Explain the date window and start the query. While the model runs, show the architecture in README. In replay mode, explicitly say that tool selection is deterministic and no model is running.

**1:30 — Evidence.** Point to energy, observed-hour availability and coverage. These are Python/DuckDB calculations. Show the open alarm and the contradictory closure note. Root cause remains unconfirmed.

**2:30 — Delegation and trace.** Show the asset-to-O&M hand-off and its evidence. Expand the trace. Find one prompt, one tool call with scoped arguments, one retrieval result and the final structured assessment. The interpretation needs human review.

**3:30 — Reliability.** Switch to the wind missing-telemetry case. Explain 18 matched hours and six missing hours. Open the saved evaluation report and distinguish contract tests from actual-model quality. Mention any failed case rather than hiding it.

**4:30 — Trade-offs.** “I use a deterministic router and bounded model tool loops. This keeps responsibilities inspectable, but a single agent could be simpler at this scale. Production needs authenticated asset access, real connectors, domain validation, a larger held-out evaluation set and durable execution.”

Keep the saved JSON results available if the local model is slow. Never present a saved or replay result as a live model response.
