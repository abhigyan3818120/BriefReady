# BriefReady v3.2.0 — Universal Request Analysis Upgrade

## Why this release exists
The v3.1 deterministic fallback recognised common website requests but missed important workflows in a hospital-management request. It also reused website-oriented questions for non-website projects. This release broadens the evidence-first fallback and makes its discovery prompts more context-aware.

## Analysis improvements
- Added cross-domain capability patterns for healthcare, education, logistics, finance, HR, retail/POS, CRM/ERP, manufacturing, property, travel and common business workflows.
- Added recognition for patient appointment booking, staff scheduling, patient registration/records, room/bed availability, billing, role-based access, security, existing data sources and data migration.
- Added explicit recognition of Indian budget units such as lakh/crore and relative delivery windows such as "within three months".
- Improved exclusion scope across coordinated alternatives (for example, "do not include A or B").
- Specific project types now take precedence over generic words such as "system" or "software".
- Readiness coverage is more context-sensitive: web projects track pages/content ownership; software projects track roles, security and integrations rather than assuming every project needs website content assets.
- Explicit roles can count as evidence for user groups/audience coverage.
- Removed an accidental duplicate question-function definition that overrode domain-aware questions at runtime.
- Added domain-specific discovery prompts and suggested validation checks for healthcare and other operational domains.

## Trust and limitations
- Findings remain evidence-linked to exact source wording and are drafts for human review.
- Explicit exclusions remain excluded; suggested checks are not scope.
- The deterministic fallback is broader, but it is still a pattern-based system and cannot guarantee semantic understanding of every possible request. Configure the optional OpenAI integration for deeper cross-domain interpretation. AI provider usage is billed separately.
- No API key is bundled in this archive.

## Validation
- Rules and database tests: 52 passed.
- Hand-authored regression evaluator: 25/25 exact matches (100% on this small test set; not an independent accuracy estimate).
- Python compilation: passed.
- JavaScript syntax check: passed.
- Full Flask test collection could not run in this environment because Flask is not installed; no full-suite pass is claimed.
