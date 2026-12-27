# AI Judge v3 — research and staged implementation

## Current state
v2 has local independent generation, pointwise rubric scoring, synthesis and a local second pass. Its scores and confidence labels are model judgments. It has no paired-order agreement evidence, objective ground truth checks, cancellation, complete run audit, or recorded generation parameters.

## Research findings and design decisions
- [MT-Bench and Chatbot Arena](https://arxiv.org/abs/2306.05685) describe position, verbosity and self-enhancement bias and the limits of reference-free judges. Preserve blind pointwise scores; offer reversed-order pairwise judgments and reference-guided evaluation.
- [Judging the Judges](https://arxiv.org/abs/2406.07791) studies preference consistency under swapped positions. Record both judgments and abstain on disagreement; do not pretend the result is unbiased.
- [JudgeBench](https://arxiv.org/abs/2410.12784) motivates correctness-oriented judge testing rather than preference alone. Include simple locally authored, known-answer test cases and strict exact-answer checks; keep those separate from subjective scores.
- [Inspect scorers](https://inspect.aisi.org.uk/scorers.html) and [Promptfoo assertions](https://www.promptfoo.dev/docs/configuration/expected-outputs/) distinguish deterministic checks from model grading. Never execute generated code or treat a heuristic as a verified fact.
- [Ollama API and FAQ](https://docs.ollama.com/faq) describe model keep-alive, resource costs and inference stats. Use serial execution, bounded context, seed/temperature records, measured timing, short judge residency and explicit unload.
- [Arena](https://arxiv.org/abs/2403.04132) uses pairwise comparisons to estimate preference. This app has too few comparisons for a defensible global Elo or Bradley-Terry ranking; report actual consistent pairs, uncertainty and sample counts instead.

## Iteration 1 — trustworthy evaluation engine
- Add separate, backward-compatible audit storage with run settings, actual stage event times, model telemetry, reference and benchmark metadata.
- Fast (rubric + synthesis), balanced (plus review), deep (all-pairs forward and reverse, limited to four candidates). Deep winner requires consistent wins over all candidates. Optional second local model reviews final answer; disallow same-model choice as independent reviewer. Confidence remains qualitative; disagreements and failed checks suppress strong claims.
- Reference is available to judge only; objective tests are checked independently by deterministic logic. No external calls or auto-execution.
- Persist partial results, support queued/running cancellation, enforce model availability and a conservative context budget.

## Iteration 2 — product UI and experiments
- Add profile selection, optional reference/reviewer, context, seed; saved exact run configuration and replay.
- Show rubric, pairwise votes, agreement and judge audit timeline; benchmark catalog and actual deterministic results; export structured run data.
- Preserve previous light/dark and offline operation. Show explicit unavailable/partial states.

## Iteration 3 — reliability and QA
- Regression tests; edge cases for ties, position reversal, invalid output, cancellation, references, context, objectives and migration.
- Compile frontend, verify old cases remain readable, test API, run local balanced/deep and objective benchmarks with actual installed models.
- Inspect rendered interface, adjust based on findings, then repeat tests. Record results and limitations.

## Non-goals
No paid/cloud inference, model downloads, automatic online fact-checking, unsandboxed code execution, statistically invalid global leaderboard, or externally published deployment. An independent reviewer and deterministic exact check are not proof of general factual correctness.

## v3.1 follow-up: optional BYOK cloud inference
The user opted in to cloud support after v3. Local-only remains the default; explicit cloud or hybrid selections require credentials and consent. No keys or billing details are bundled, and no provider requests are made by default. See CLOUD_MODE.md.
