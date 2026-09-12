# Saved real-model traces

These are archived executions on synthetic inputs, not live answers. `battery-initial-failure.json` belongs to the initial 4/5 smoke result, before bounded evidence correction was added. `solar-interpretation-review.json` is a subsequent actual-model trace illustrating the difference between citation integrity and semantic support: the interpretation suggests resolution coincided with alarm closure, which the records alone do not establish.

Both retain the full request, model messages, evidence and status so the finding can be independently inspected. They are not golden examples of perfectly grounded prose.

`battery-interpretation-before-fix.json` shows a later workflow-complete response that reversed the energy sign in prose. It motivated the explicit net-flow tool field, clearer source definition and structured direction validation. The distinction between workflow success and semantic correctness is intentional.

`battery-after-fix.json` shows the corrected flow explanation and validated `battery_net_flow` field on the final implementation.

`forecast-sign-review.json` is a remaining semantic failure in a final-version interpretation: it reports negative actual-minus-forecast bias correctly, then calls it an underestimate. The correct reading is that forecast power is **higher than actual on average** (an overestimate). The numeric evidence is correct; the draft prose is not. This is an informal spot check, not a renewable-domain expert review, and is not a representative quality-rate estimate.
