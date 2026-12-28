# AI Judge v3 — iteration and test record
Date: 2026-12-27, local MacBook Air M3.

## Regression and build
- Baseline v2: 8 automated tests passed.
- Iteration 1: 16 tests passed, including objective scoring, exact schema validation inputs, pair-order mapping, absence of false champion for cycles and unstable pairs, reference isolation, context preflight, reviewer selection, cancellation API.
- Iteration 2: live Fast run exhausted its short thinking token budget without answer. Added direct-mode generation for supported Fast/objective models and an explicit fallback for empty thinking output; re-ran tests.
- Iteration 3: Fast replay produced candidate 8 (wrong), correct judge rationale but italic-marked final "_3_", failing the strict output contract. Added benchmark-specific structured response patterns, changed retry prompt/seed, and retained the failed historical record for transparency.
- Final backend: 17 tests passed, one test-client dependency deprecation warning, no test failures.
- Final frontend: TypeScript and Vite production build passed. Lazy loading reduced initial generated JS from about 707 KB (214 KB gzip) to 274 KB (85 KB gzip); the math/Markdown renderer is a separate ~439 KB chunk loaded when needed. Local-only assets.

## Live results (synthetic test prompts and real local inference)
- Deep, 17×19: two local candidate outputs 323; both rubric scores 100, reversed comparisons both TIE, no fabricated unique winner. Different local reviewer supported 323, deterministic final pass. 8 recorded inference calls; the first judge load took ~4.94 s, subsequent warm loads ~0.12 s. The reviewer was also a generator, clearly flagged in UI; not fully independent.
- Fast: initial generation returned no usable answer (failed explicitly).
- Fast replay after direct-mode fix: real generator output 8, objective fail; judge recognized correct result 3 but final Markdown emphasis violated exact format, so final objective failed as well.
- constrained replay: identical generator config; candidate failed exact test, final raw answer "3" passed strict objective check, no fake winner. Reference-assisted final, not blind accuracy.
- Balanced, logic: candidate failed exact contract, separate local reviewer qwen:latest (not a candidate) produced NO, final deterministic pass. Reviewer flagged insufficient evidence as a qualitative judgment; objective correctness is tracked separately.
- actual local queued case cancelled; case retained, status cancelled; no inference calls.
- Mini-suite: both probes queued through the mini-suite UI, executed sequentially and completed. Python indexing: generator failed the exact check, reference-assisted verdict 5 passed. Boolean expression: generator TRUE and final TRUE both passed. No fake scores.

Browser QA: profile and reviewer controls, objective catalog, mini-suite controls, comparison matrix, evidence anchor, expanded forward/reversed decisions, audit and telemetry rendered in app. Legacy four cases preserved at v3 migration. No cloud API calls or model downloads. No formal security or accessibility audit; no standardized benchmark performance claim.


## v3.2 regression expansion

- 37 backend checks, including deterministic objective-winner override, ambiguous/missing/truncated evidence abstention, rubric-vs-pairwise disagreement, self-preference flags, malformed rubric retry with usage retained, and model capability filtering.
- 6 UI interaction checks including the new diagnostics, planned calls and usage, plus existing mocked cloud-only and hybrid flows.
- Production Vite build verified. CI runs the backend and frontend with no cloud API key or Ollama service required.
