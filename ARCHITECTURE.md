# Architecture

```mermaid
flowchart TD
  UI[React TypeScript workspace] --> API[FastAPI REST API]
  API --> DB[(SQLite: cases, responses, audits)]
  API --> Queue[Sequential evaluation queue]
  Queue --> Gen[Independent generators]
  Gen --> Rubric[Blind rubric scoring]
  Rubric --> Pair[Optional Deep pairwise reversal]
  Pair --> Synth[Final synthesis]
  Rubric --> Synth
  Synth --> Rev[Optional reviewer]
  Rev --> DB
  Synth --> DB
  Gen --> Objective[Optional deterministic objective checks]
  Objective --> DB
  Gen --> Ollama[Loopback Ollama]
  Rubric --> Ollama
  Pair --> Ollama
  Synth --> Ollama
  Rev --> Ollama
  Gen -. opt-in .-> Cloud[Allowlisted provider HTTPS API]
  Rubric -. opt-in .-> Cloud
  Pair -. opt-in .-> Cloud
  Synth -. opt-in .-> Cloud
  Rev -. opt-in .-> Cloud
```

All inference is sequential and local by default. Optional cloud-only/hybrid inference routes selected model calls to the explicitly connected provider. Case history and audit tables use additive schema changes. The application validates model output and preserves incomplete evidence; no generated code is executed. Fast skips separate review, Balanced includes review, Deep includes both candidate orders per pair and review. Reference-guided verdicts and objective checks are recorded separately from subjective rubric scores. See AI_JUDGE_METHODOLOGY.md for limitations.
