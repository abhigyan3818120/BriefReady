# BriefReady — Evidence-first analysis backend

## v3.2.0 — Universal request-analysis upgrade

The deterministic fallback now recognises a broader range of project artefacts and workflows across healthcare, education, logistics, finance, CRM/ERP, retail/POS, HR, manufacturing, property, travel, events and general business operations. It extracts action-object workflows when a named feature pattern is unavailable, preserves exclusions and uncertainty, recognises relative delivery windows and Indian lakh/crore budget units, and adapts readiness tracking to web versus software projects. Domain-specific discovery questions replace website boilerplate for healthcare and software projects.

This is a broader evidence-first fallback, not a guarantee of understanding every possible request. The optional OpenAI analysis path provides deeper semantic interpretation when a valid server-side API key is configured. AI output remains a draft and requires human review.

## 3.0.0 analysis upgrade

Optional AI-assisted analysis now adapts to the project domain instead of assuming a website or software product. It can structure deliverables, objectives, user groups, workflows, business rules, information, integrations, constraints, exclusions, quality requirements, dependencies, acceptance checks, delivery stages and open decisions. Exact source evidence is required for extracted requirements; inferred ideas remain clearly unconfirmed.

**Less guessing. More getting it right.**

BriefReady turns an informal client request into an evidence-linked, editable clarification draft. Version 2.9 adds context-aware discovery for café/restaurant websites, explicit audience and budget coverage, and a richer optional AI analysis structure. It identifies recognised requirements, tentative wording, explicit exclusions, missing brief decisions and conflicts. It does not silently resolve ambiguity or invent client requirements.

**Team:** GILHERIS · IIITV-ICD

## Optional LLM-assisted analysis (engine 3.2)

BriefReady can optionally run a hybrid analysis using the OpenAI Responses API with Structured Outputs. The deterministic rules engine always runs first and remains available without an API key. The LLM is opt-in per request (`use_llm: true`), returns a separate `llm_analysis` object, and cannot silently replace deterministic findings. Model requirement evidence is retained only when it is an exact substring of the original request; all model-generated items are marked for human review. If the provider is not configured or fails, the API returns the deterministic result with an explanatory `llm_status`.

Install AI dependencies with `python -m pip install -r requirements-llm.txt`, copy `.env.example` to `.env`, add your `OPENAI_API_KEY` (the default model is `gpt-6.3-astra`; you can override `OPENAI_MODEL`), then restart the server and send `{"request_text":"...", "use_llm":true}` to `/api/analyse`. Never put API keys in frontend JavaScript or commit them to Git. Requests sent to the provider leave your server; do not send confidential client data without appropriate consent and a privacy notice.

The LLM can make mistakes. Structured output validates shape, not truth; BriefReady additionally checks quoted evidence, but semantic classification and generated questions still require human review.

## What changed in engine 3.2

- **Expanded deterministic catalogue:** common capabilities across multiple industries, including bookings, healthcare workflows, inventory, billing, scheduling, records, roles, security, migration, ticketing, logistics and general action-object workflows.
- **Evidence traceability:** every extracted finding has a stable per-response ID, exact evidence text, and `source_start` / `source_end` offsets into the original Python string.
- **Explainable classification:** findings include a heuristic confidence value, rule ID and short rationale. Confidence is not statistically calibrated and must not be interpreted as a probability of correctness.
- **Scoped negation and uncertainty:** local phrase scope, coordinated lists and contrast clauses are handled separately. Unclear wording remains `needs_review` rather than being promoted to a confirmed requirement.
- **Conflict preservation:** a feature both included and excluded is marked `needs_review` with `polarity="conflict"`; BriefReady does not choose a side.
- **Project-type hints:** websites, e-commerce, mobile/desktop/web apps, APIs, healthcare, education, logistics, finance, CRM/ERP, POS, HR, manufacturing, property, travel, events, business process and design requests are recognised where evidence supports them. Ambiguous targets remain `unknown`.
- **Prioritised questions:** clarification questions include priority, reason and linked finding IDs when applicable.
- **Summary metadata:** response includes counts, engine version and a draft-for-human-review state.
- **Brief coverage indicator:** a transparent percentage showing how many tracked brief areas contain recognised evidence. It is a completeness signal, not an AI confidence score or client approval.
- **API hardening:** request-size limits, JSON validation, request IDs, health endpoint, security headers and configurable rate limits.
- **Regression benchmark:** a small hand-authored 20-case benchmark and a standard-library evaluation script are included.

## Project structure

```text
briefready_review/
├── app.py
├── wsgi.py
├── Dockerfile
├── render.yaml
├── pyproject.toml
├── rules.py
├── requirements.txt
├── requirements-llm.txt
├── llm_service.py
├── .env.example
├── requirements-dev.txt
├── README.md
├── .gitignore
├── tests/
│   ├── test_app.py
│   └── test_rules.py
├── evaluation/
│   └── cases.json
└── tools/
    └── evaluate.py
```

## Run locally (Windows PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt -r requirements-llm.txt
python app.py
```

Open `http://127.0.0.1:5000`.

## Tests and quality checks

```powershell
python -m pip install -r requirements-dev.txt -r requirements-llm.txt
python -m pytest -q
python tools/evaluate.py
python -m compileall -q .
python -m ruff check .
```

The benchmark script reports exact-case match and micro precision, recall and F1 over the included examples. The benchmark is a small, hand-authored regression set—not an independent evaluation and not evidence of real-world accuracy. Add representative, independently labelled briefs before making accuracy claims.

## API

### `POST /api/analyse`

Request:

```json
{
  "request_text": "Build a website with online booking, but do not include online payments."
}
```

Set `use_llm: true` to request optional hybrid analysis. The response includes `analysis_mode`, `llm_status` and `llm_analysis`; the default remains deterministic rules-only. The response preserves the earlier `ok`, `findings`, `gaps`, `questions`, `conflicts`, `project_type` and `review_notice` fields, and adds `summary`, `brief_status`, `readiness` (coverage score plus its numerator and denominator), `engine_version` and `request_id`.

Each finding includes:

- `id`, `field`, `label`, `status`, `polarity`
- `evidence`, `source_start`, `source_end`
- `rule_id`, `confidence`, `rationale`

Offsets are zero-based Python Unicode code-point offsets, not UTF-8 byte offsets. Use them against the exact original request string.

### `GET /api/health`

Returns a lightweight liveness and version status. It intentionally does not expose secrets or internal diagnostics.

### Errors

- `400 INVALID_JSON` / `INVALID_REQUEST`
- `405 METHOD_NOT_ALLOWED`
- `413 REQUEST_TOO_LARGE`
- `415 UNSUPPORTED_MEDIA_TYPE`
- `500 INTERNAL_ERROR`

Unexpected server errors are logged with a request ID; internal exception details are not returned to the client.

## Production deployment checklist

A Render blueprint is included in `render.yaml`; a non-root Docker image and health check are included in `Dockerfile`.

- Build command: `pip install -r requirements.txt -r requirements-llm.txt`
- Start command: `gunicorn --workers 2 --timeout 35 --access-logfile - --error-logfile - wsgi:app`
- Set `OPENAI_API_KEY` only as a server-side secret if hybrid analysis is enabled.
- Set `RATELIMIT_STORAGE_URI` to a managed Redis URL in production. The default `memory://` store is per-process and is not suitable for multi-worker or multi-instance enforcement.
- Keep HTTPS enabled at the hosting layer and restrict access to deployment secrets.
- Configure provider spending limits and monitor 429/5xx rates.
- Run the full test suite and a live smoke test against the deployed URL before inviting clients.

### Important launch blockers

This package is the analysis API, not a complete SaaS product. It does not yet provide user authentication, organisation/workspace isolation, persistent brief storage, audit history, account-level quotas, billing, consent capture, deletion/export workflows or a privacy/retention control plane. Do not use it as a public multi-tenant client portal until those capabilities and an independent security review are in place. Rate limiting is abuse protection, not authentication.

## Important limitations

- The engine is deterministic and phrase/rule-based, not a full natural-language understanding system. It can miss paraphrases, domain-specific terms, long-distance dependencies, implied requirements and complex conditional language.
- Confidence values are rule heuristics, not calibrated probabilities.
- Contradictions are detected only for recognised feature fields. Different values for budgets, dates, page counts or other numeric constraints are not yet reconciled.
- Negation and coordinated-list scope are heuristic. Review every finding with the client.
- Project-type detection is a hint, not a definitive classification.
- The benchmark is intentionally small and hand-authored. Do not report its score as production accuracy.
- Browser-local draft storage and editing belong to the frontend; this backend does not persist client briefs.
- An empty Missing list does not prove that a request is complete.
- Do not paste passwords, payment card data, secrets or confidential material that you are not authorised to share.
- Every generated brief remains a draft for human review. It is not a contract, quote, legal opinion or client approval.

## Team

- Kushagra Chakravarti — frontend / UX
- Manisha Bharti — backend / analysis
- Abhigyan Karn — QA / integration / documentation

## Product workspace (engine 2.3 launch candidate)

The application now includes a first-party web workspace in addition to the analysis API:

- Public landing page and responsive workspace UI.
- Email/password account creation and sign-in with Werkzeug scrypt password hashing.
- Signed, HTTP-only, SameSite=Lax sessions; configure `COOKIE_SECURE=1` behind HTTPS.
- CSRF validation on HTML forms and authenticated workspace JSON endpoints.
- Per-account brief storage in SQLite, account-scoped reads, export and deletion.
- Workspace analysis and save flow; optional LLM remains opt-in and is clearly marked as a draft.
- CSP and baseline browser security headers, request IDs and rate limits.

### Run the workspace locally

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt -r requirements-llm.txt
python app.py
```

Open `http://127.0.0.1:5000`, create a workspace and analyse a sample request. For AI-assisted analysis, install `requirements-llm.txt` and configure the provider key in a local `.env` file. The default model is `gpt-6.3-astra`; API usage is billed separately from a ChatGPT subscription. Do not commit `.env`.

### Deployment configuration

Set a strong random `SECRET_KEY`, `COOKIE_SECURE=1`, and a persistent `DATABASE_PATH`. Use HTTPS. The included SQLite persistence is designed for a single application host with a persistent disk; it is **not** a substitute for managed PostgreSQL in a horizontally scaled multi-instance service. The default in-memory rate-limit store is also per-process; configure a shared Redis-compatible `RATELIMIT_STORAGE_URI` for multi-worker/multi-instance deployments.

### Important launch limitations

This release is a product-workspace foundation, not a declaration of production readiness. Before accepting paying customers or confidential client data, complete and independently verify:

1. Email verification, secure password reset, MFA and account recovery.
2. Email verification, secure password reset, MFA and account recovery (not yet implemented).
3. A reviewed privacy notice, terms, retention policy, processor agreements and consent flows suitable for the jurisdictions served; the signup acknowledgement is not a substitute for these.
4. Managed PostgreSQL, backups, restore drills, migrations and a shared rate-limit store for production scale.
5. Centralised error/uptime monitoring, alerting, abuse controls and incident response.
6. Automated security testing, dependency scanning, penetration testing and a review of session/CSRF/CSP configuration.
7. Human-reviewed analysis benchmarks on representative, independently labelled client requests.
8. Accessibility testing, cross-browser QA, load testing and a real deployment smoke test.

Never describe the LLM output as legal, contractual or guaranteed requirements analysis. It is a draft that requires human review. Do not send confidential client text to an external model provider without appropriate authorisation and disclosure.
