# BriefReady 3.0.0 — Domain-adaptive analysis foundation

This release is a general-purpose analysis upgrade, not a café/website-specific patch.

## What changed

- Project classification and analysis adapt to the request's actual domain and deliverable.
- Adds structured analysis for deliverables, outcomes, actors, workflows, business rules, information, integrations, constraints, exclusions, quality attributes, dependencies, acceptance checks, delivery stages and unresolved decisions.
- Requires exact source quotations for extracted requirements and explicitly separates client-stated facts from analyst hypotheses.
- Improves contradiction, uncertainty, negation and scope-boundary instructions.
- Limits clarification questions and ranks them by practical delivery impact rather than producing a generic checklist.
- Updates the interface to render the expanded analysis.

## Important operating detail

The expanded semantic analysis runs only when **Use AI-assisted analysis** is enabled and the server has a working provider configuration. Without that, BriefReady continues to use its deterministic rules engine, which is narrower and cannot deliver equivalent open-domain semantic reasoning.

For Render, install the optional provider dependencies using:

```bash
pip install -r requirements.txt -r requirements-llm.txt
```

Set `OPENAI_API_KEY` in Render Environment Variables. Do not put the secret in source control or share it in chat. `OPENAI_MODEL` may be set to a model available to the account; otherwise the existing default is used.

## Verification status

- Python syntax compilation: passed.
- JavaScript syntax check: passed.
- Full pytest suite: not run successfully in this environment because Flask is not installed (`ModuleNotFoundError: flask`). Install project dependencies before running the full suite.
- Live Render deployment and end-to-end AI calls: not performed.

This is an analysis-quality improvement, not a guarantee of perfect output. Client confirmation remains necessary, especially for high-impact, regulated or safety-critical work.
