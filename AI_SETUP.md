# Connect live AI to BriefReady

BriefReady uses the OpenAI Responses API on the server. The model is configured with `OPENAI_MODEL` and defaults to `gpt-6.3-astra` (the flagship model listed in the current OpenAI API model documentation when this release was prepared).

## Render setup

1. Open https://dashboard.render.com/ and select the BriefReady web service.
2. Open **Environment**.
3. Add `OPENAI_API_KEY` with an API key created at https://platform.openai.com/api-keys.
4. Set `OPENAI_MODEL` to `gpt-6.3-astra` (or another model enabled for your API account).
5. Save changes and redeploy the latest commit.
6. Open the homepage. The AI-assisted analysis checkbox will be selected automatically when a key is configured.

## Important

- A ChatGPT Plus/Free subscription does not include API credits. API billing is separate: https://platform.openai.com/settings/organization/billing/overview
- Never paste the API key into this chat, source code, GitHub, browser JavaScript, or a public issue.
- The client request is sent from your server to OpenAI when AI analysis is enabled. Do not send confidential or personal data without appropriate permission and a privacy notice.
- AI results are drafts. BriefReady retains exact-evidence validation for extracted requirements and requires human review.
- If no key is configured, the deterministic rules engine continues to run; it is not equivalent to the AI analysis.
