# Local editorial model comparison — research only

Goal: autonomous professional Italian desk interpretation from the existing verified
evidence packet, without adding paid inference, scheduled jobs, or changing the
acquisition engine, layout or publication path.

Inputs: same December 19 canonical checkpoint 50545267588, evidence JSON
SHA-256 445b6cc921154e7b92c18bc4767b3ddbb3a5d62804359a8e11a4bb0fc29469a5.
Four cases and requirements: `visual28_editorial_facts_pilot_v2.md`.

| Pilot | Method | Factual receipt | Formal checks | Editorial acceptance |
|---|---|---:|---:|---:|
| [Initial 8B test](https://github.com/robybizkit77-blip/fx-quant-research/actions/runs/50547455309) | Raw recent observations | Not implemented | 1/3 | 0/3 |
| [Factual-guard 8B test](https://github.com/robybizkit77-blip/fx-quant-research/actions/runs/50548744788) | Exact qualitative facts and separate claim receipts | 4/4 | 1/4 | 0/4 |
| [Factual-guard 14B test](https://github.com/robybizkit77-blip/fx-quant-research/actions/runs/50549858265) | Same evidence, identical prompt, thresholds and cases | 4/4 | 2/4 | 0/4 |

V2 improved the directions of the indicators but the prose still echoed
quantitative labels, had generic confirmations and occasionally contradicted
its own claim receipt. A mechanical pass does not imply factual prose accuracy.
V3 changes only model capacity and timeout, not the editorial criteria:
official Qwen3-14B-Q4_K_M weights (Apache 2.0) with fixed SHA-256
500a8806e85ee9c83f3ae08420295592451379b4f8cf2d0f41c15dffeb6b81f0,
official llama.cpp b13504 CPU runtime verified by digest. Standard public
GitHub runner; inference loopback only; no API inference provider, no billing
activation, no production write permissions.

## Stop condition

If this comparison does not meet the four-case rubric, do not keep lowering
the quality threshold or repeatedly trying minor prompt variants. Keep the
verified authored edition and automatic data publication operating independently.
A materially different model or a reviewed human editorial process would require
an explicit design decision before implementation. Even if V3 passes, full-scope
G8/rates/banks/FX/positioning/cross-asset replay and bounded production safeguards
remain mandatory; the pilot is never a full system certification.

## Final result (19 December 2026)

V3 completed successfully as a technical run, but failed the editorial acceptance gate. Australia remained mechanical with generic monitoring; Canada introduced unsupported potential explanations; New Zealand confused a deceleration in positive GDP growth with a fall in GDP; the COT reading implied flows not demonstrated by the positioning evidence. Correct structured receipts did not prevent inaccurate or weak prose. The stop condition is triggered. None of the three pilots is approved for production. No change to production or recurring workflows is warranted by these results.

The published reviewed author edition stays in place. The independent automated data chain remains in operation. A future editorial author must work from the verified current evidence packet, preserve the existing validation and deployment gates, and complete a genuine end-to-end acceptance run before autonomy is claimed.
