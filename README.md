# BriefReady

BriefReady turns an informal client request into an evidence-linked, editable clarification brief. It highlights confirmed wording, unclear wording, missing project decisions, and instructions that may conflict. It does not silently resolve ambiguity or invent client requirements.

**Team:** GILHERIS · IIITV-ICD

## Round 2 workflow

1. Paste a client request (up to 5,000 characters) and select **Analyse request**.
2. Review the original wording alongside Confirmed, Unclear, Missing, and Other wording.
3. Resolve any conflict warnings with the client; the tool does not choose which conflicting instruction is correct.
4. Edit the goal, deliverables, exclusions, unresolved items, checklist, and client questions.
5. Copy the brief or questions for sharing. The latest analysed draft and edits are saved in the current browser on the same device.

## Features

- Rule-based extraction with exact evidence snippets from the client's text.
- Expanded feature phrase catalogue covering menus, contact forms, galleries, login, ordering, payments, booking, search, user profiles, admin dashboards, notifications, catalogues, reviews, uploads, analytics, subscriptions, and social integrations.
- Missing-field checks that run even when no known feature is recognised.
- Review flags for vague or uncertain language and simple negation handling.
- Contradiction warnings when the same recognised feature is both included and excluded.
- Editable brief fields, editable/reorderable client questions, and copy actions.
- Browser-local draft persistence; no account or cloud database is required.

## Run locally

```bash
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Open http://127.0.0.1:5000. Run the automated tests with:

```bash
python -m pytest -q
```

## API

`POST /api/analyse` with JSON body `{"request_text": "..."}`.

Errors: 400 `INVALID_JSON` / `INVALID_REQUEST`, 413 `REQUEST_TOO_LARGE`, 500 `INTERNAL_ERROR`.

## Deploy on Render

- Build command: `pip install -r requirements.txt`
- Start command: `gunicorn app:app`

## Important limitations

- Analysis is deterministic and phrase/rule-based, not a full natural-language understanding model. Paraphrases and domain-specific language may be missed.
- Contradictions are flagged only when both statements match the same known feature pattern.
- Negation and list interpretation are heuristic. Review every item with the client.
- Drafts are stored in browser local storage on the current device/browser. Clearing browser data or switching devices may remove access to that saved draft.
- An empty Missing list does not prove that a request is complete.
- Do not paste passwords, payment data, or confidential client material.

## Team

- Kushagra Chakravarti — frontend / UX
- Manisha Bharti — backend / analysis
- Abhigyan Karn — QA / integration / documentation
