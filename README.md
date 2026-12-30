# AI Judge | Local & Cloud Multi-Model Evaluation

[![CI](https://github.com/ranbircgc/ai-judge/actions/workflows/ci.yml/badge.svg)](https://github.com/ranbircgc/ai-judge/actions/workflows/ci.yml)

AI Judge is a local-first multi-model evaluation workspace. Ask several models the same question, then use a chosen judge to compare their responses. By default it uses local Ollama and makes no external inference calls. Version 3.2 adds evidence-aware adjudication, decision diagnostics and usage reporting, building on optional bring-your-own-key cloud models, with explicit consent per run.

The app presents actual generated answers and recorded results, not invented metrics. Users without Ollama can connect their own cloud-provider key instead.

Cloud-only Ollama tags are deliberately excluded from the local model picker. External APIs are separate, explicitly selected providers.

## Run locally

Prerequisites: Python 3.11+, Node 24.15+ (or compatible newer Node), npm. [Ollama](https://ollama.com) is needed only for local inference.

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

For the optional local runtime, start Ollama in a separate terminal and install the models you want, for example:

```bash
ollama serve
ollama pull qwen3:1.7b
```

Open [http://localhost:5173](http://localhost:5173) on your computer. API documentation is available at `http://127.0.0.1:8000/docs`.

## Cloud-only mode (no Ollama required)

1. Run the Python backend and React frontend using the setup above, even if Ollama is not installed.
2. In Courtroom or Models, open **Optional cloud models**. Choose Groq, OpenRouter, Google Gemini or OpenAI.
3. Obtain your own provider API key, paste it into the masked field, and click **Connect & list models**. Only provider-advertised model IDs can be selected. Availability of text chat models and quotas can vary.
4. Select cloud generators and a cloud judge for cloud-only mode, or mix cloud and local models for hybrid mode. The app calculates the mode from the selected roles.
5. Read and check the explicit data/usage consent, then run. Cloud providers receive the prompts, candidate responses, and supplied references needed for their selected roles. Provider pricing, quotas, retries and data policies apply. No paid provider is enabled automatically.
6. Disconnect or reload to forget the key for future runs. Cancel existing queued/running cases separately.

API keys are sent only in a request header to the loopback backend and the selected provider over HTTPS. They are kept in memory during the page/run, never written to saved settings, SQLite cases, logs or exports. No arbitrary cloud base URL is accepted. Read [CLOUD_MODE.md](CLOUD_MODE.md) for configuration and security limitations.

> **Deployment:** GitHub hosts the source, not a running inference service. GitHub Pages cannot execute FastAPI. Cloud-only inference does not require Ollama, but users must still run the app backend and frontend (or deploy a properly secured backend themselves).


## Tech stack

React · TypeScript · Vite · FastAPI · Python · SQLAlchemy · SQLite · Ollama · optional HTTPS cloud APIs · KaTeX

## AI Judge v3.2: implemented features

- **Evidence-aware adjudication**: exact-answer outcomes determine the benchmark winner independently of rubric scores. Model preference and objective correctness are reported separately. Close scores, missing/truncated responses and conflicting pairwise preferences can abstain.
- **Decision audit and usage**: report score margins, self-preference and order instability, reference-assisted judge preference accuracy, planned calls and observed input/output tokens with unavailable usage explicitly marked.
- **Capability-aware local registry**: Ollama embedding-only models (and cloud manifests) are excluded from generated-text roles.
- **Fast**: independent generation, blind rubric scoring and synthesis; no separate reviewer.
- **Balanced**: adds a local review of the draft, optionally using a distinct local model.
- **Deep**: scores candidates and compares every pair in both orders, limited to two to four generators. A unique pairwise winner must consistently defeat all others; ties, cycles and unstable comparisons do not force a winner.
- Optional reference text is sent only to the judge/reviewer. No candidate receives the reference. Exact-answer probes keep blind generator results separate from reference-assisted final verdicts.
- Eight original objective test probes, open-ended cases, and a sequential mini-suite queue (up to four probes).
- Strict numeric/text assertions, structured output validation and retry with recorded seed. Invalid responses are not silently rewritten to a target.
- Per-case config (temperature, seed, token limit, context, profile, reviewer), real inference measurements, forward/reverse rationales, event log, model response matrix, JSON export and reopen configuration.
- Queue and cancellation with partial responses preserved. Legacy records remain readable. Loopback Ollama by default, optional explicit cloud inference, and no network calls for rendering output.
- Memory-conscious sequential inference. Fast/benchmark generation disables hidden thinking for supported models to avoid short-budget empty outputs, and judge warm reuse reduces repeated loads; models unload at the end. Conservative context checks may reject long requests rather than silently clip them.
- Light/dark responsive interface, lazy-loaded offline math and Markdown rendering, real aggregate exact outcomes and pair-order agreement.

## Run and test

Start using the existing instructions above. The v3 additive audit table is created at startup without discarding existing cases.

```bash
cd backend && .venv/bin/python -m pytest -q
cd ../frontend && npm test && npm run build
```

## Limitations

Local model outputs and rubric judgments can be wrong. Qualitative confidence is not calibrated probability. A separate reviewer may share model-family biases or also have generated a candidate. Swapping order detects instability but cannot establish universal fairness. Exact-answer probes check a specified output contract, not broad reasoning ability. They are a small local smoke suite, not a standardized benchmark. Final verdicts are reference-assisted and must not be compared as if they were blind generators. Context checks use a conservative UTF-8 byte budget rather than model-specific tokenizer counts; seeded generation is not guaranteed bit-for-bit reproducible. Deep mode scales quadratically with the selected model count and may be slow. External web verification, comprehensive standardized datasets, execution of generated code, full multi-judge calibration and statistically valid population rankings remain outside this release. The 3-point rubric abstention threshold is a policy choice, not a calibrated interval. Observed token and call counters do not constitute a billing total.

See [V3_ROADMAP.md](V3_ROADMAP.md), [AI_JUDGE_METHODOLOGY.md](AI_JUDGE_METHODOLOGY.md), [V3_VALIDATION.md](V3_VALIDATION.md), and [CLOUD_MODE.md](CLOUD_MODE.md).

### Interface and dependency safety

The evaluation lab includes graphite-and-copper light and dark themes. Keep the frontend bound to loopback, as provided by the launcher. After upgrading, run `npm ci` in `frontend` to install the refreshed dependency lockfile. It pins Vite 8.3.7 (fix for [GHSA-p4f5-76q4-ffq7](https://github.com/advisories/GHSA-p4f5-76q4-ffq7)) and unifies KaTeX to the safe direct dependency (fix for [GHSA-238p-pmpm-9mq7](https://github.com/advisories/GHSA-238p-pmpm-9mq7)). Rendered model content remains untrusted; remote images and links are suppressed.
