# AI Judge | Local Multi-Model Evaluation

AI JUDGE is a local-first workspace for asking multiple **Ollama** models the same question, then submitting the resulting answers to a separately selected local judge model. It does not use paid inference APIs or silently transmit questions outside the computer.

The app intentionally presents no sample answers, invented scores, or fake dashboard metrics. Until Ollama is running with models installed, the UI explains the missing local capability instead.

Cloud-only Ollama tags are deliberately excluded from AI JUDGE's model picker and API validation. Only models that report a locally stored size can be selected.

## Run locally

Prerequisites: Python 3.11+, Node 22.12+ (or compatible newer Node), npm, and [Ollama](https://ollama.com) with locally installed models.

First-time setup:

```bash
git clone https://github.com/ranbircgc/ai-judge.git
cd ai-judge/backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cd ../frontend
npm ci
```

Start the application from the project root. Keep this terminal open while you use AI JUDGE:

```bash
cd .. # return from the frontend directory to the repository root
chmod +x run-local.sh
./run-local.sh
```

Start Ollama in a separate terminal, then explicitly install the models you want, for example:

```bash
ollama serve
ollama pull qwen3:1.7b
```

Open [http://localhost:5173](http://localhost:5173) on your computer. API documentation is available at `http://127.0.0.1:8000/docs`.

> **Deployment:** This repository is the source code for a local application. GitHub Pages cannot execute the FastAPI backend or access a remote visitor's local Ollama runtime. Run it locally with the setup above; it has no hosted inference API.

## Tech stack

React · TypeScript · Vite · FastAPI · Python · SQLAlchemy · SQLite · Ollama · KaTeX

## AI Judge v3: implemented features

- **Fast**: independent generation, blind rubric scoring and synthesis; no separate reviewer.
- **Balanced**: adds a local review of the draft, optionally using a distinct local model.
- **Deep**: scores candidates and compares every pair in both orders, limited to two to four generators. A unique pairwise winner must consistently defeat all others; ties, cycles and unstable comparisons do not force a winner.
- Optional reference text is sent only to the judge/reviewer. No candidate receives the reference. Exact-answer probes keep blind generator results separate from reference-assisted final verdicts.
- Eight original objective test probes, open-ended cases, and a sequential mini-suite queue (up to four probes).
- Strict numeric/text assertions, structured output validation and retry with recorded seed. Invalid responses are not silently rewritten to a target.
- Per-case config (temperature, seed, token limit, context, profile, reviewer), real inference measurements, forward/reverse rationales, event log, model response matrix, JSON export and reopen configuration.
- Queue and cancellation with partial responses preserved. Legacy records remain readable. Local-only loopback Ollama and no network calls for rendering output.
- Memory-conscious sequential inference. Fast/benchmark generation disables hidden thinking for supported models to avoid short-budget empty outputs, and judge warm reuse reduces repeated loads; models unload at the end. Conservative context checks may reject long requests rather than silently clip them.
- Light/dark responsive interface, lazy-loaded offline math and Markdown rendering, real aggregate exact outcomes and pair-order agreement.

## Run and test

Start using the existing instructions above. The v3 additive audit table is created at startup without discarding existing cases.

```bash
cd backend && .venv/bin/python -m pytest -q
cd ../frontend && npm run build
```

## Limitations

Local model outputs and rubric judgments can be wrong. Qualitative confidence is not calibrated probability. A separate reviewer may share model-family biases or also have generated a candidate. Swapping order detects instability but cannot establish universal fairness. Exact-answer probes check a specified output contract, not broad reasoning ability. They are a small local smoke suite, not a standardized benchmark. Final verdicts are reference-assisted and must not be compared as if they were blind generators. Context checks use a conservative UTF-8 byte budget rather than model-specific tokenizer counts; seeded generation is not guaranteed bit-for-bit reproducible. Deep mode scales quadratically with the selected model count and may be slow. External web verification, comprehensive standardized datasets, execution of generated code, full multi-judge calibration and statistically valid population rankings remain outside this release.

See [V3_ROADMAP.md](V3_ROADMAP.md), [AI_JUDGE_METHODOLOGY.md](AI_JUDGE_METHODOLOGY.md), and [V3_VALIDATION.md](V3_VALIDATION.md).
