# Changelog

## 3.2.0 — Universal request-analysis upgrade
- Broadened deterministic extraction across healthcare, education, logistics, finance, CRM/ERP, retail/POS, HR, manufacturing, property, travel, events and business operations.
- Added generic action-object workflow extraction for capabilities outside the named catalogue, while preserving exact source evidence and review status.
- Added hospital workflows, roles, security, migration, bed/room availability and billing; added explicit exclusion handling across coordinated alternatives and suffix exclusions.
- Recognised relative delivery windows and Indian lakh/crore budget expressions without dropping the unit.
- Made readiness tracking conditional on project type: web projects track pages/content ownership; software projects track roles, security and integrations.
- Replaced generic question generation with domain-aware prompts for healthcare and software projects.
- Removed a duplicate function definition that was overriding the domain-aware question generator.
- Validation: 52 rules/database tests passed; 25/25 hand-authored regression cases matched exactly (not an independent accuracy estimate); Python compilation and JavaScript syntax checks passed. Full Flask application tests could not be collected because Flask is not installed in this environment.


## v2.7.0 — Evidence-led brief intelligence upgrade
- Added a structured project snapshot with a conservative project-type description, recognised scope signals, explicit exclusions, assumptions to validate and potential delivery risks.
- Corrected brief coverage aggregation so recognised feature evidence contributes to the Features area instead of leaving it falsely marked missing.
- Kept coverage transparent: it measures tracked evidence coverage, not correctness, confidence or approval.
- Added regression tests for feature coverage and evidence-grounded project snapshots.
- Validation: Python compilation and JavaScript syntax checks passed; 40 rule/database tests passed. Full Flask application tests could not run because Flask is unavailable in the build environment.

## v2.4 — Editorial frontend refresh
- Reworked the landing page around the supplied BriefReady visual direction: warm paper canvas, forest-green promise panel, lime accents and editorial typography.
- Rebuilt the workspace capture area with clearer input hierarchy, original-wording guidance, character count and sample-request action.
- Added responsive layouts for landing and workspace sections.
- Updated clarification-question rendering to support both `text` and `question` keys.

# Changelog

## 2.3.0 — Workspace launch candidate

- Added a responsive landing page, registration/sign-in screens and a saved-brief workspace.
- Added password hashing, signed sessions, CSRF checks, request limits and browser security headers.
- Added per-account SQLite persistence and owner-scoped brief access.
- Added brief export and password-confirmed account deletion.
- Added optional AI-assisted analysis to the workspace while retaining the deterministic fallback.
- Added persistence isolation tests and updated deployment configuration.

This release has not completed full Flask integration tests, external security review, load testing or live deployment verification in the build environment.

## 2.5.0 — Editorial Experience Upgrade

- Rebuilt the visual system with a more expressive editorial layout, refined typography, richer forest-green surfaces, lime highlights, warm paper backgrounds, rounded interaction surfaces and responsive spacing.
- Reworked the landing-page hero, promise panel, request composer, navigation, workspace cards, saved-brief list, analysis output, question list, authentication and brief-detail styling.
- Added a custom SVG favicon, skip navigation, descriptive page metadata and improved form labelling.
- Improved the analysis interaction with clearer loading and error states, input-length validation, safer rendering through DOM text nodes, question copying and better handling of optional AI output.
- Preserved the existing Flask endpoints, deterministic analysis, optional OpenAI integration, account features and database contract.
- Validation in this environment: Python compilation passed, JavaScript syntax check passed, and 36 rule/database tests passed. Full Flask application tests could not be collected because Flask is not installed in the environment.


## 2.6.0 — Brief Coverage & Review Polish

- Added a transparent Brief coverage percentage based on the proportion of tracked brief areas with recognised evidence.
- Added a circular coverage indicator to live analysis results and saved brief detail pages, with an explicit explanation that coverage is not correctness, model confidence or client approval.
- Added a subtle animated analysis-state accent without presenting a fabricated progress percentage.
- Kept clarification-question rendering compatible with both `text` and `question` keys in the live UI and saved brief detail.
- Added regression tests for readiness calculation and empty requests.
- Validation: Python compilation and JavaScript syntax checks passed; 38 rule/database tests passed. Full Flask integration tests remain unverified because Flask is not installed in this build environment.


## v2.6.1 — Public landing-page analysis fix

- Route anonymous landing-page analysis to the public JSON endpoint instead of the login-protected workspace endpoint.
- Keep authenticated workspace analysis on its CSRF-protected endpoint.
- Show a sign-in link rather than a broken save action for anonymous visitors.
- Detect non-JSON and incomplete API responses instead of rendering misleading zero-value results.
- Improve project-type recognition when descriptive words appear between the article and artefact (for example, “build a modern website”).
- Add regression coverage for anonymous analysis and the protected workspace endpoint.


## v2.8.0 — Evidence-led brief quality upgrade

- Expanded deterministic discovery for SEO and responsive requirements.
- Added a prioritised, capped discovery-question agenda for audience, acceptance, content, hosting, security and project-specific gaps.
- Added explicit in-scope, out-of-scope, items-to-confirm and context-only sections to the project snapshot.
- Improved the AI analyst instructions for workflows, constraints, dependencies, contradictions and non-duplicative questions.
- Fixed repeated-quote evidence offsets in AI validation so repeated phrases can point to distinct source occurrences.
- Updated Render and Docker installation to include the OpenAI client dependency.
- Added regression tests for discovery questions, scope separation and repeated evidence.


## v2.9.0 — Context-aware analysis and stronger AI brief

- Added café/restaurant website discovery questions that use the actual request context instead of generic prompts.
- Added explicit discovery coverage for target audience and budget, making the readiness denominator more honest and visible.
- Added contextual interpretation for business history without promoting background information into confirmed scope.
- Added domain-specific checks for menu accuracy, dietary/allergen information, location, opening hours and local discovery; these are labelled as discussion prompts, not agreed requirements.
- Added a scope guardrail to prevent suggested checks from being mistaken for approved features.
- Expanded AI output to cover user groups, workflows, quality requirements, dependencies, acceptance checks and prioritised clarification questions.
- Improved the AI analyst prompt to require atomic, evidence-traceable requirements and request-specific questions while rejecting invented scope.
- Updated API version to 2.9.0 and analysis engine version to 2.2.0.
- Validation: Python compilation and JavaScript syntax checks passed; 44 rule/database tests passed. Full Flask application tests could not be collected because Flask is not installed in this build environment.

## 3.0.0 — Domain-adaptive analysis foundation

- Reframed optional AI analysis as a domain-neutral discovery analyst: it must classify the actual project instead of assuming a website/software deliverable.
- Added structured sections for deliverables, business rules, data/information, integrations, constraints, explicit out-of-scope items, delivery stages and open decisions.
- Strengthened evidence discipline, instruction-injection resistance, contradiction handling, atomic requirement extraction and separation of client facts from analyst hypotheses.
- Added a quality-control pass in the analysis instructions to remove generic questions, duplicate content and unsupported claims.
- Updated the results UI to display the additional analysis sections.
- The AI analysis remains optional and requires a configured provider/API key. Deterministic fallback remains available.
