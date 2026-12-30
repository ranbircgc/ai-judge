# AI Judge v3.2 methodology

Generation is independent and sequential, using local inference by default. Optional cloud/hybrid mode requires explicit per-run consent. A generator gets the original question only; optional supplied reference and known benchmark targets go only to the judge and reviewer. The rubric is accuracy 35, reasoning 25, relevance 15, completeness 15, clarity 10. Structured fields are validated and numeric totals are computed in the application. Model scores are subjective, not objective accuracy.

Fast adds synthesis, Balanced adds a separate model draft-review call (same or different model), and Deep adds forward/reverse judgments for every pair of up to four candidates. Forward and reversed choices are mapped back to candidate identity. An identical two-order winner is a consistent pair, two ties a stable tie, disagreement an abstention, and a missing call an incomplete pair. No unique overall pairwise winner is claimed unless it beats all opponents consistently. Stable ties, cycles and disagreements are retained. Different models may have shared self-preference biases; the review is not external fact-checking.

Known-answer probes apply strict numeric or text checks to output. Missing answers are unscored; a nonmatching answer or extra formatting fails. The final synthesis and reviewer have access to the target, so their pass rate is reference-assisted and not comparable to blind generator accuracy. Exact-output JSON schema constraints reject formatting errors; retry changes seed and is logged. No generated code is executed.

Actual runtime stats and configuration are recorded. Seed reduces sampling variability but is not a guarantee of identical output; no statistically calibrated confidence or global leaderboard is claimed. A conservative byte-budget guard rejects overly large prompts. Cloud providers may not support every requested sampling parameter or response-format option. Tasks are serial, and the judge is briefly kept loaded for scoring; model unload is attempted afterward.

## Evidence-aware adjudication (methodology v4)

Each new v3.2 run records a separate decision diagnostic in the existing audit JSON; earlier records retain their original methodology version and results. A reference-assisted subjective preference is retained even if the preferred candidate failed an exact benchmark. With two or more requested generators and all exact checks scored, an exact benchmark reports a unique winner only when exactly one candidate passes. Multiple passing answers or missing evidence do not establish a unique winner. The final synthesized answer remains unmodified and is separately graded.

For non-objective Fast/Balanced runs a score gap of more than 3 points is required for reporting a rubric winner. Deep requires the existing consistent pairwise champion and no contradictory unique rubric preference. Partial generation, truncated answers, missing judgments, near ties, self-judging and reviewer dependence are surfaced in the audit. Certain limitations cap HIGH confidence at MEDIUM. These conservative rules are design heuristics rather than confidence calibration. The judge may still be wrong. Out-of-range structured rubric values are retried rather than silently accepted.

The Analytics view tracks exact-answer passes/fails for the model-preferred response; abstentions and unavailable checks are separate. These are reference-assisted selected samples, not an independent evaluation set or global ranking. This applies the distinction between agreement and objective validity discussed in [JudgeBench](https://arxiv.org/abs/2410.12784). Candidate output is untrusted; no executed code or tool use follows model text, and deterministic benchmark outcomes cannot be overridden by rubric preference. This limits but does not eliminate prompt manipulation, especially for open-ended cases.

Observed model-call usage includes provider-reported input/output token counts, elapsed time and validation retries where available. Missing counters are explicit and sums are not billing totals; provider-internal format fallbacks/transports may not report usage. The UI estimates nominal calls before starting. Ollama's model `/api/show` capabilities exclude embedding-only models; legacy Ollama metadata falls back to conservative name screening.

## Sources

- [MT-Bench and Chatbot Arena](https://arxiv.org/abs/2306.05685)
- [Judging the Judges: position bias](https://arxiv.org/abs/2406.07791)
- [JudgeBench](https://arxiv.org/abs/2410.12784)
- [Inspect scorers](https://inspect.aisi.org.uk/scorers.html)
- [Promptfoo assertions](https://www.promptfoo.dev/docs/configuration/expected-outputs/)
- [Ollama runtime FAQ](https://docs.ollama.com/faq) and [context length](https://docs.ollama.com/context-length)
- [WCAG 2.2](https://www.w3.org/TR/WCAG22/) guided accessible controls and responsive reflow; no formal accessibility audit has been performed.

- [OWASP LLM prompt injection prevention](https://cheatsheetseries.owasp.org/cheatsheets/LLM_Prompt_Injection_Prevention_Cheat_Sheet.html)
- [Ollama model information](https://docs.ollama.com/api/show)
- [GitHub Actions Python testing](https://docs.github.com/en/actions/tutorials/build-and-test-code/python) and [Node testing](https://docs.github.com/en/actions/tutorials/build-and-test-code/nodejs)

## Interface and local browser safeguards

The graphite-and-copper lab presentation keeps the existing adjudication method unchanged. The research basis remains [MT-Bench and Chatbot Arena](https://arxiv.org/abs/2306.05685), including positional and self-preference limitations, and the independent [position-bias study](https://arxiv.org/abs/2406.07791). Model agreement is not calibrated factual accuracy. Local API Host checks and browser Origin/Fetch Metadata validation follow [FastAPI middleware guidance](https://fastapi.tiangolo.com/advanced/middleware/) and [MDN Fetch Metadata](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Fetch_metadata). The application is a single-user loopback service, not an authenticated remote deployment. The frontend requests fresh cloud consent for the current draft or selected suite and after failed attempts.
