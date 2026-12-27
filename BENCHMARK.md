# Benchmark status

AI Judge includes eight original exact-answer local probes, an optional mini-suite queue, and three open-ended prompts. A deterministic checker compares candidate and final output against the specified answer contract. Generators do not see the known target, but judges do; final verdict outcomes are reference-assisted. No standardized benchmark, held-out dataset, calibrated confidence or population accuracy is claimed.

The recorded smoke-test outcomes and iteration details are in [V3_VALIDATION.md](V3_VALIDATION.md). Never treat a judge's rubric average as objective accuracy.
