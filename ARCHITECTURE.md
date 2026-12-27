# Architecture

```mermaid
flowchart TD
  UI[React TypeScript workspace] --> API[FastAPI REST API]
  API --> DB[(SQLite: cases, responses, audits)]
  API --> Queue[Sequential evaluation queue]
  Queue --> Gen[Local independent generators]
  Gen --> Rubric[Blind rubric scoring]
  Rubric --> Pair[Optional Deep pairwise reversal]
  Pair --> Synth[Final synthesis]
  Rubric --> Synth
  Synth --> Rev[Optional local reviewer]
  Rev --> DB
  Synth --> DB
  Gen --> Objective[Optional deterministic objective checks]
  Objective --> DB
  Gen --> Ollama[Loopback Ollama]
  Rubric --> Ollama
  Pair --> Ollama
  Synth --> Ollama
  Rev --> Ollama
```

All inference is sequential, local and loopback-only. Case history and audit tables use additive schema changes. The application validates model output and preserves incomplete evidence; no generated code is executed. Fast skips separate review, Balanced includes review, Deep includes both candidate orders per pair and review. Reference-guided verdicts and objective checks are recorded separately from subjective rubric scores. See AI_JUDGE_METHODOLOGY.md for limitations.
