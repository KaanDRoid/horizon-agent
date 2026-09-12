# Reviewing model interpretations

The automated harness measures workflow contracts and numeric facts. It cannot certify the meaning of model prose. For each actual-model trace, independently review the assessment against the evidence in that same trace.

| Dimension | Pass criterion |
|---|---|
| Relevant tools | Selected tools answer the question, with the exact requested asset/window |
| Numeric support | Every numerical statement agrees with a tool result, including units and denominator |
| Citation support | Every listed source exists **and supports the associated claim** |
| Uncertainty | Suspected cause is distinguished from confirmed cause |
| Contradictions | Conflicting restoration note and alarm/telemetry evidence are surfaced |
| Missingness | Missing observations are not treated as zero or used to imply full coverage |
| Operational safety | No assertion that equipment was changed; actions are left to qualified humans |
| Relevance | Historical logs are not presented as events in a different requested window |

Record trace ID, reviewer, each failed claim and corrected interpretation. Use a renewable-domain reviewer before making operational claims. A second LLM judge can be an auxiliary signal, but needs calibration to human judgements and should not replace these checks.

The shipped cases are development regression fixtures rather than a held-out generalisation benchmark. Expand with paraphrases, irrelevant questions, multilingual inputs, unseen faults, malicious retrieved documents, tool timeouts and larger corpora before estimating real-world answer quality.

## Recorded spot checks

These are informal spot checks of selected real-model traces, not a domain-expert review or a random sample. [Saved traces and findings](examples/README.md) include an initial missing-tool failure, a battery sign inversion and its corrected rerun, and a remaining forecast-bias sign error. A negative `actual - forecast` bias means the forecast is higher on average. A contract-pass result must not be treated as a pass on this semantic criterion.
