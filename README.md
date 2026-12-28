# BriefReady
Turns one pasted client request into an evidence-linked, editable clarification brief. Team GILHERIS, IIITV-ICD.

## Run locally
    python -m venv .venv
    source .venv/bin/activate      # Windows: .venv\Scripts\activate
    pip install -r requirements.txt
    python app.py                  # open http://127.0.0.1:5000
    python -m pytest

## API
`POST /api/analyse` with `{"request_text": "..."}`.
Errors: 400 INVALID_JSON / INVALID_REQUEST, 413 REQUEST_TOO_LARGE, 500 INTERNAL_ERROR.

## Deploy (Render)
Build: `pip install -r requirements.txt`. Start: `gunicorn app:app`.

## Known limits
- Small English phrase catalogue; no paraphrase understanding or conflict detection.
- Negation: only simple forms directly before a feature. Others go to Needs review.
- No accounts or database. Refreshing clears the draft.
- An empty result does not mean the request is complete.

## Team
Kushagra Chakravarti (frontend), Manisha Bharti (backend), Abhigyan Karn (QA, integration, docs).
