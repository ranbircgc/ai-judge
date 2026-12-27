# AI Judge v3 methodology

Generation is independent and sequential, using local inference by default. Optional cloud/hybrid mode requires explicit per-run consent. A generator gets the original question only; optional supplied reference and known benchmark targets go only to the judge and reviewer. The rubric is accuracy 35, reasoning 25, relevance 15, completeness 15, clarity 10. Structured fields are validated and numeric totals are computed in the application. Model scores are subjective, not objective accuracy.

Fast adds synthesis, Balanced adds a separate model draft-review call (same or different model), and Deep adds forward/reverse judgments for every pair of up to four candidates. Forward and reversed choices are mapped back to candidate identity. An identical two-order winner is a consistent pair, two ties a stable tie, disagreement an abstention, and a missing call an incomplete pair. No unique overall pairwise winner is claimed unless it beats all opponents consistently. Stable ties, cycles and disagreements are retained. Different models may have shared self-preference biases; the review is not external fact-checking.

Known-answer probes apply strict numeric or text checks to output. Missing answers are unscored; a nonmatching answer or extra formatting fails. The final synthesis and reviewer have access to the target, so their pass rate is reference-assisted and not comparable to blind generator accuracy. Exact-output JSON schema constraints reject formatting errors; retry changes seed and is logged. No generated code is executed.

Actual runtime stats and configuration are recorded. Seed reduces sampling variability but is not a guarantee of identical output; no statistically calibrated confidence or global leaderboard is claimed. A conservative byte-budget guard rejects overly large prompts. Cloud providers may not support every requested sampling parameter or response-format option. Tasks are serial, and the judge is briefly kept loaded for scoring; model unload is attempted afterward.

## Sources

- [MT-Bench and Chatbot Arena](https://arxiv.org/abs/2306.05685)
- [Judging the Judges: position bias](https://arxiv.org/abs/2406.07791)
- [JudgeBench](https://arxiv.org/abs/2410.12784)
- [Inspect scorers](https://inspect.aisi.org.uk/scorers.html)
- [Promptfoo assertions](https://www.promptfoo.dev/docs/configuration/expected-outputs/)
- [Ollama runtime FAQ](https://docs.ollama.com/faq) and [context length](https://docs.ollama.com/context-length)
- [WCAG 2.2](https://www.w3.org/TR/WCAG22/) guided accessible controls and responsive reflow; no formal accessibility audit has been performed.
