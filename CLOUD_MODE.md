# AI Judge v3.1: optional cloud inference

## Providers and setup
- [Groq](https://console.groq.com/docs/quickstart), [OpenRouter](https://openrouter.ai/docs/quickstart), [Google Gemini](https://ai.google.dev/gemini-api/docs/openai), [OpenAI](https://platform.openai.com/docs/api-reference/chat/create).
- Start FastAPI and the frontend locally. Ollama is not needed in a cloud-only case.
- Open **Optional cloud models**, select provider, enter an API key you own, and connect. Choose chat-capable models returned from its catalog. Cloud model names have a provider-qualified ID.
- The same run supports one cloud provider and any compatible installed local models. Choose only cloud models for cloud-only, or combine model roles for hybrid mode. Fast, Balanced and Deep profiles, reference-based judging and mini-suites continue to work.
- Give explicit consent before each cloud run or selected mini-suite. Changing the draft, models, reference, settings, or selected suite clears that consent, and any attempted cloud run requires fresh consent before a retry. Local-only runs never send the key to the API or make provider calls. A provider may offer some zero-price or free-tier models, but pricing, quotas, availability and any charges are controlled by that provider. Check your own account limits. Catalog membership is not a guarantee that a model implements chat completions.

## Privacy and credential handling
- The UI masks the key and holds it in React memory, not local storage or session storage. Reload or Disconnect forgets it **for new runs**. Already queued/running cases keep the key in memory until completion or cancellation.
- Requests are sent to the local server with the `X-AI-Judge-Key` header. The server sends keys over HTTPS only to a fixed allowlist of official provider endpoints. Redirects and arbitrary base URLs are not allowed. No API-key fields are present in case DB records, export, run settings or telemetry.
- Provider errors are sanitized. Authentication, quota, billing, and connection failures are not retried automatically. Structured grading output is validated and may retry invalid output; this may consume additional provider tokens. Explicit format rejection can fall back to prompt-guided JSON. All final grades still pass local Pydantic validation.
- Prompt/candidate/reference content is sent to the remote provider(s) only for cloud-selected stages. In hybrid mode, a cloud judge may receive local generator responses. OpenRouter may route data to downstream providers. Do not submit sensitive content to a cloud model unless you accept its policies.
- Default deployment binds to loopback; the API additionally rejects untrusted Host and browser Origin/Fetch Metadata requests and sends no-store responses. This protects local browser boundaries, not malicious software already running on the computer. this is not a multi-user hosted backend. Do not expose it publicly without authentication, HTTPS, origin restrictions, tenant isolation, rate limiting and a proper security review.

## Validation
The provider-specific catalog and inference adapters, cloud-only and hybrid runs, consent requirement, error handling, redirects and key absence in persisted data are covered by mocked HTTP/API tests. The React UI is tested with mocked API responses for no-Ollama use, mixed routing, consent, disconnect and authentication failure. Release validation: 30 backend tests, 5 React UI interaction tests, and the production TypeScript/Vite build passed on Python 3.12 and Node 24. No real provider credentials or billable calls were used in validation. A provider-account smoke test requires the user's own key and quota; provider model access can change.

## Sources
- [Groq chat API and models](https://console.groq.com/docs/api-reference)
- [Groq JSON structured outputs](https://console.groq.com/docs/structured-outputs)
- [OpenRouter API reference](https://openrouter.ai/docs/api_reference/overview)
- [OpenRouter key-scoped limits](https://openrouter.ai/docs/api_reference/limits)
- [Gemini OpenAI-compatible REST API](https://ai.google.dev/gemini-api/docs/openai)
- [Gemini model discovery](https://ai.google.dev/api/models)
- [OpenAI Chat Completions API](https://platform.openai.com/docs/api-reference/chat/create)
