"""Evidence-first, deterministic requirement analysis for BriefReady.

This engine is intentionally conservative. It extracts candidate requirements,
keeps exact source spans, scopes negation/uncertainty locally, and asks for human
resolution when the wording is ambiguous. It is not a general NLP model.

Offsets are Python Unicode code-point offsets into the exact input string.
"""
from __future__ import annotations

import re
from collections import defaultdict
from typing import Iterator

I = re.IGNORECASE

# Keep sentence boundaries and contrast markers as independent scopes. Commas are
# deliberately not universal boundaries because they commonly join feature lists.
_SENTENCE = re.compile(r"[^.!?;\n]+")
_CONTRAST = re.compile(r"\b(?:but|however|whereas|although|though|yet)\b", I)
_HEDGE = re.compile(
    r"\b(?:maybe|perhaps|might|possibly|could|may|optionally|tentatively|"
    r"not sure|thinking about|consider(?:ing)?|would like to consider|"
    r"may want to|might want to|possibly later|if time permits)\b", I
)
_NEGATOR = re.compile(
    r"\b(?:no|without|exclude(?:d|s|ing)?|omit(?:ted|s|ting)?|remove(?:d|s|ing)?|"
    r"avoid(?:ed|s|ing)?|not include|do not include|don't include|does not include|"
    r"doesn't include|will not include|won't include|not required|isn't required|"
    r"is not required|not needed|isn't needed|is not needed)\b", I
)
_CONTEXT = re.compile(r"\b(?:has been|have been|opened|founded|since \d{4}|years? ago)\b", I)

# field: (display label, aliases, action verbs)
_FEATURES = {
    "menu": ("Menu display", r"\bmenus?\b", ("show", "display", "include", "add", "need", "want", "feature")),
    "contact_form": ("Contact form", r"\bcontact forms?\b", ("show", "include", "add", "need", "want", "provide")),
    "gallery": ("Photo gallery", r"\b(?:(?:photo|image) )?galleries\b|\bgallery\b", ("show", "include", "add", "need", "want", "have")),
    "login": ("User login", r"\b(?:user )?log[- ]?in\b|\bauthentication\b|\bsign[- ]?in\b", ("include", "add", "need", "want", "require", "have", "support")),
    "ordering": ("Online ordering", r"\bonline order(?:ing|s)?\b|\border placement\b", ("include", "add", "need", "want", "allow", "enable", "support")),
    "payments": ("Online payments", r"\b(?:online )?payments?\b|\bpayment gateway\b|\bcheckout\b", ("include", "add", "need", "want", "accept", "enable", "support")),
    "booking": ("Booking", r"\b(?:online )?(?:booking|reservations?)\b|\bappointment scheduling\b", ("include", "add", "need", "want", "allow", "enable", "support")),
    "search": ("Search", r"\b(?:site )?search(?: bar| function)?\b", ("include", "add", "need", "want", "allow", "enable", "support")),
    "profiles": ("User profiles", r"\buser profiles?\b|\bcustomer accounts?\b", ("include", "add", "need", "want", "allow", "enable", "support")),
    "admin": ("Admin dashboard", r"\badmin(?:istrator)? dashboard\b", ("include", "add", "need", "want", "provide", "build")),
    "notifications": ("Notifications", r"\bnotifications?\b|\bemail alerts?\b|\bsms alerts?\b", ("include", "add", "need", "want", "send", "provide")),
    "catalogue": ("Product catalogue", r"\b(?:product|service) catalog(?:ue)?\b|\bproduct listings?\b", ("include", "add", "need", "want", "show", "display")),
    "reviews": ("Reviews and ratings", r"\b(?:reviews?|ratings?)\b", ("include", "add", "need", "want", "show", "display", "allow")),
    "uploads": ("File uploads", r"\b(?:file|document|image) uploads?\b", ("include", "add", "need", "want", "allow", "support")),
    "analytics": ("Analytics", r"\banalytics\b|\breporting dashboard\b", ("include", "add", "need", "want", "provide", "track")),
    "subscriptions": ("Subscriptions", r"\bsubscriptions?\b|\brecurring billing\b", ("include", "add", "need", "want", "support", "enable")),
    "social": ("Social media integration", r"\bsocial media integration\b|\bsocial login\b|\bsocial sharing\b", ("include", "add", "need", "want", "support", "enable")),
    "chat": ("Live chat", r"\blive chat\b|\bchat widget\b|\bchat support\b", ("include", "add", "need", "want", "provide", "support")),
    "maps": ("Maps and location", r"\b(?:google )?maps? integration\b|\blocation map\b|\bstore locator\b", ("include", "add", "need", "want", "show", "provide")),
    "multi_language": ("Multiple languages", r"\b(?:multi[- ]language|multiple languages|language switcher|locali[sz]ation)\b", ("include", "add", "need", "want", "support")),
    "accessibility": ("Accessibility support", r"\baccessibility\b|\bwcag\b|\bscreen reader support\b", ("include", "add", "need", "want", "meet", "support")),
    "security": ("Security requirements", r"\b(?:two[- ]factor|2fa|multi[- ]factor|encryption|security controls?|data protection)\b", ("include", "add", "need", "needs", "want", "require", "requires", "ensure", "implement")),
    "api": ("API integration", r"\bapi integrations?\b|\bthird[- ]party integrations?\b", ("include", "add", "need", "want", "connect", "integrate", "support")),
}

# These are people/roles or unrelated uses, not a product booking capability.
_EXCLUSIONS = {
    "booking": re.compile(r"\bbooking\s+(?:consultant|agent|coordinator|manager|clerk|staff|team)\b", I),
    "reviews": re.compile(r"\b(?:performance|employee|annual) reviews?\b", I),
    "search": re.compile(r"\bjob search\b", I),
    "login": re.compile(r"\b(?:two[- ]factor|multi[- ]factor|2fa) authentication\b", I),
    "payments": re.compile(r"\bpayment provider\b", I),
}

_VAGUE = {
    "style": (r"\b(?:modern|simple|minimal|clean|nice|professional|attractive|user[- ]friendly|intuitive|beautiful)\b", "Visual style", "VAGUE_STYLE"),
    "deadline": (r"\b(?:quickly|soon|asap|urgently|as soon as possible)\b", "Deadline", "VAGUE_TIME"),
    "performance": (r"\bfast\b|\bquick[- ]loading\b", "Speed (delivery or site?)", "VAGUE_FAST"),
    "budget": (r"\b(?:cheap|affordable|low budget|budget[- ]friendly)\b", "Budget", "VAGUE_BUDGET"),
    "contact_method": (r"\bcontact us\b|\bget in touch\b", "Contact method", "VAGUE_CONTACT"),
    "scale": (r"\b(?:scalable|high traffic|large scale)\b", "Expected scale", "VAGUE_SCALE"),
}

_DATE = r"(?:\d{1,2}(?:st|nd|rd|th)?(?:\s+(?:of\s+)?(?:jan\w*|feb\w*|mar\w*|apr\w*|may|jun\w*|jul\w*|aug\w*|sep\w*|oct\w*|nov\w*|dec\w*))?|(?:next )?(?:mon|tues|wednes|thurs|fri|satur|sun)day|next (?:week|month)|(?:january|february|march|april|may|june|july|august|september|october|november|december)(?:\s+\d{1,2})?|\d{4}-\d{2}-\d{2})"
_FIELDS = {
    "pages": ("Pages", r"\b(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten|single)[- ]pages?\b|\b(?:home|about|contact|services|pricing|landing) page\b"),
    "deadline": ("Deadline", r"\b(?:by|before|deadline is|due(?: on)?)\s+" + _DATE),
    "budget": ("Budget", r"\b(?:budget|spend|cost|price range)\b[^.!?;\n]*?(?:(?:₹|rs\.?|inr|\$|usd)\s*[\d,]+(?:\.\d+)?|[\d,]+(?:\.\d+)?\s*(?:rupees|inr|usd))"),
    "content_owner": ("Content provider", r"\b(?:I|we|you)(?:['’]ll| will) (?:provide|send|supply|write)\b[^.!?;\n]*"),
    "acceptance": ("Acceptance criteria", r"\b(?:acceptance criteria|done when|complete when|considered complete|success means)\b[^.!?;\n]*"),
    "platform": ("Target platform", r"\b(?:android|ios|windows|macos|linux|web browser)\b"),
}

_PROJECT_TYPES = {
    "mobile_app": r"\b(?:mobile app|android app|ios app|iphone app)\b",
    "desktop_app": r"\b(?:desktop app|desktop application)\b",
    "web_app": r"\b(?:web app|web application|saas platform)\b",
    "website": r"\b(?:website|web site|webpage|web pages)\b",
    "api": r"\b(?:api service|backend api|rest api|graphql api)\b",
    "ecommerce": r"\b(?:e[- ]commerce store|online store|ecommerce website)\b",
    "software": r"\b(?:software|system|platform|application)\b",
    "design": r"\b(?:brand identity|logo design|ui design|ux design|graphic design)\b",
}

_REQUIRED = {
    "features": "Features", "content_owner": "Content provider",
    "deadline": "Deadline", "acceptance": "Definition of done",
}
_QUESTIONS = {
    "pages": ("P1", "How many pages do you need, and what should each one contain?", "The page structure is not settled."),
    "gallery": ("P4", "Should a photo gallery be included in the first version?", "The gallery was mentioned tentatively."),
    "features": ("P1", "What must users be able to do in the first version?", "No recognised core feature is confirmed."),
    "scope": ("P1", "What exactly are we being asked to build, and what is included in the first version?", "The main project type or scope is unclear."),
    "contact_method": ("P1", "Which contact method should the project provide: form, email, phone, or chat?", "The contact channel is not specified."),
    "deadline": ("P2", "What exact delivery date should we plan around, and is it fixed?", "No clear deadline was recognised."),
    "performance": ("P2", "By “fast”, do you mean quick delivery or a fast-loading product? Can you give a measurable target?", "The speed wording is ambiguous."),
    "budget": ("P2", "What budget range and currency should we plan within?", "No numeric budget was recognised."),
    "content_owner": ("P3", "Who will provide the final text, images, logo and other assets?", "Content ownership was not recognised."),
    "acceptance": ("P3", "What must work for you to consider this project complete?", "No acceptance criteria were recognised."),
    "style": ("P4", "Can you share a reference product or describe the visual style you prefer?", "The style wording is open to interpretation."),
    "scale": ("P2", "What expected number of users or requests should the system support?", "The scale target is not measurable."),
}


def _split_scopes(text: str) -> Iterator[tuple[str, int, int]]:
    """Yield trimmed clauses while retaining exact source offsets."""
    for sentence in _SENTENCE.finditer(text):
        raw = sentence.group()
        cursor = 0
        for boundary in _CONTRAST.finditer(raw):
            piece = raw[cursor:boundary.start()]
            if piece.strip():
                left = len(piece) - len(piece.lstrip())
                right = len(piece.rstrip())
                yield piece.strip(), sentence.start() + cursor + left, sentence.start() + cursor + right
            cursor = boundary.end()
        piece = raw[cursor:]
        if piece.strip():
            left = len(piece) - len(piece.lstrip())
            right = len(piece.rstrip())
            yield piece.strip(), sentence.start() + cursor + left, sentence.start() + cursor + right


def clauses(text: str) -> Iterator[tuple[str, int, int]]:
    """Compatibility wrapper retained for existing tests and integrations."""
    yield from _split_scopes(text)


def _span(text: str, start: int, end: int) -> dict:
    return {"evidence": text[start:end], "source_start": start, "source_end": end}


def _local_prefix(clause: str, start: int, window: int = 90) -> str:
    prefix = clause[max(0, start - window):start]
    # The latest independent list connector bounds a previous item's scope.
    pieces = re.split(r"\b(?:and|or|,|also)\b", prefix, flags=I)
    return pieces[-1]


def _is_negated(clause: str, start: int) -> bool:
    prefix = _local_prefix(clause, start, 75)
    if not _NEGATOR.search(prefix):
        return False
    # Negation only governs a nearby noun phrase; a new affirmative action cancels it.
    last_neg = list(_NEGATOR.finditer(prefix))[-1]
    tail = prefix[last_neg.end():]
    if re.search(r"\b(?:but|however|instead|except)\b", tail, I):
        return False
    # If a different recognised feature already follows the negator, the negation
    # belongs to that list item, not the current feature ("no payments and ordering").
    if any(re.search(pattern, tail, I) for _, pattern, _ in _FEATURES.values()):
        return False
    return len(tail.split()) <= 5


def _is_hedged(clause: str, start: int) -> bool:
    # A hedge governs a coordinated list until a sentence/contrast boundary.
    # This correctly treats both items in "maybe a gallery and contact form" as
    # tentative, while clauses after "but" are analysed independently.
    prefix = clause[max(0, start - 85):start]
    return bool(_HEDGE.search(prefix))


def _feature_classification(clause: str, match: re.Match, verbs: tuple[str, ...]):
    start = match.start()
    if _is_negated(clause, start):
        return "excluded", "excluded", "NEGATED", 0.96, "A nearby exclusion phrase governs this feature mention."
    before = clause[max(0, start - 90):start]
    after = clause[match.end():match.end() + 45]
    if re.match(r"\s+(?:is|are|must be|should be)?\s*(?:required|mandatory|essential|needed)\b", after, I):
        return "supported", "required", "DIRECT", 0.91, "The wording explicitly states that this feature is required."
    if _is_hedged(clause, start):
        return "needs_review", "unclear", "HEDGED", 0.58, "The feature is expressed tentatively or as a possibility."
    action = re.search(r"\b(?:" + "|".join(map(re.escape, verbs)) + r")\b(?:\s+\w+){0,5}\s*$", before, I)
    with_scope = bool(re.search(r"\bwith\s+(?:a|an|the)?\s*$", before, I))
    list_scope = bool(re.search(r"\band\s*$", before, I) and re.search(r"\b(?:with|include|including|need|want|must have)\b", clause[:start], I))
    required_after = bool(re.match(r"\s+(?:is|are|must be|should be)?\s*(?:required|mandatory|essential|needed)\b", after, I))
    explicit = bool(action or with_scope or list_scope or required_after or re.search(r"\b(?:must|should|will)\s+(?:have|include|support|provide|allow|offer)\b", before, I))
    if explicit:
        return "supported", "required", "DIRECT", 0.91, "The wording directly requests or requires this feature."
    return "needs_review", "unclear", "CANDIDATE", 0.55, "The feature is mentioned, but the request does not clearly establish whether it is in scope."


def _finding(field: str, label: str, status: str, polarity: str, rule_id: str,
             confidence: float, rationale: str, text: str, start: int, end: int) -> dict:
    return {
        "id": f"F-{start:04d}-{field}", "field": field, "label": label,
        "status": status, "polarity": polarity, "rule_id": rule_id,
        "confidence": round(confidence, 2), "rationale": rationale,
        **_span(text, start, end),
    }


def _project_type(text: str) -> str:
    """Infer only a clearly requested primary artefact; otherwise return unknown."""
    direct = []
    mentions = []
    for kind, pattern in _PROJECT_TYPES.items():
        for match in re.finditer(pattern, text, I):
            prefix = text[max(0, match.start() - 80):match.start()]
            mentions.append(kind)
            direct_request = re.search(r"\b(?:build|create|make|design|develop|deliver|need|want)\s+(?:a|an|the|me|us)?(?:\s+\w+){0,3}\s*$", prefix, I)
            coordinated_target = re.search(r"\b(?:and|or)\s+(?:a|an|the)\s*$", prefix, I)
            if direct_request or coordinated_target:
                direct.append(kind)
    unique_direct = list(dict.fromkeys(direct))
    if len(unique_direct) == 1:
        return unique_direct[0]
    if len(unique_direct) > 1:
        return "unknown"
    unique_mentions = list(dict.fromkeys(mentions))
    return unique_mentions[0] if len(unique_mentions) == 1 else "unknown"


def _extract(text: str) -> list[dict]:
    findings: list[dict] = []
    for clause, base, _ in _split_scopes(text):
        for field, (label, pattern, verbs) in _FEATURES.items():
            for match in re.finditer(pattern, clause, I):
                if field in _EXCLUSIONS and _EXCLUSIONS[field].search(clause[max(0, match.start() - 12):match.end() + 35]):
                    continue
                status, polarity, suffix, confidence, rationale = _feature_classification(clause, match, verbs)
                # Evidence contains the smallest exact phrase needed to verify the match.
                start, end = base + match.start(), base + match.end()
                findings.append(_finding(field, label, status, polarity, f"{field.upper()}_{suffix}", confidence, rationale, text, start, end))

        for field, (pattern, label, rule) in _VAGUE.items():
            for match in re.finditer(pattern, clause, I):
                start, end = base + match.start(), base + match.end()
                findings.append(_finding(field, label, "needs_review", "unclear", rule, 0.62,
                                         "The wording is subjective or lacks a measurable target.", text, start, end))

        for field, (label, pattern) in _FIELDS.items():
            for match in re.finditer(pattern, clause, I):
                status = "needs_review" if _is_hedged(clause, match.start()) else "supported"
                confidence = 0.61 if status == "needs_review" else 0.88
                start, end = base + match.start(), base + match.end()
                findings.append(_finding(field, label, status, "stated", f"{field.upper()}_EXPLICIT", confidence,
                                         "A matching detail is stated in the request." if status == "supported" else "The detail is stated tentatively.", text, start, end))

        if not any(item["source_start"] >= base and item["source_end"] <= base + len(clause) for item in findings):
            kind = "context_only" if _CONTEXT.search(clause) else "not_recognised"
            findings.append(_finding("none", "Other wording", kind, "none", "NONE", 0.0,
                                     "No known extraction pattern matched this clause.", text, base, base + len(clause)))

    # Stable ordering and exact duplicate removal. Repeated mentions remain when
    # their source spans differ because they may be important for conflict review.
    findings.sort(key=lambda item: (item["source_start"], item["field"], item["source_end"]))
    unique = []
    seen = set()
    for item in findings:
        key = (item["field"], item["source_start"], item["source_end"])
        if key not in seen:
            unique.append(item)
            seen.add(key)
    return unique


def _conflicts(findings: list[dict]) -> list[dict]:
    grouped = defaultdict(list)
    for item in findings:
        if item["field"] in _FEATURES:
            grouped[item["field"]].append(item)
    conflicts = []
    for field, items in grouped.items():
        included = [item for item in items if item["status"] == "supported"]
        excluded = [item for item in items if item["status"] == "excluded"]
        if included and excluded:
            label = included[0]["label"]
            conflicts.append({
                "field": field, "label": label,
                "message": f"The request both includes and excludes {label.lower()}. Ask the client to decide; BriefReady has not chosen a side.",
                "included": [item["evidence"] for item in included],
                "excluded": [item["evidence"] for item in excluded],
                "finding_ids": [item["id"] for item in included + excluded],
            })
            for item in included + excluded:
                item.update(status="needs_review", polarity="conflict", confidence=0.35,
                            rationale="Conflicting inclusion and exclusion statements were found; human resolution is required.",
                            rule_id=item["rule_id"] + "_CONFLICT")
    return conflicts


def analyse(text: str) -> dict:
    """Analyse a client request and return a backward-compatible structured draft."""
    if not isinstance(text, str):
        raise TypeError("text must be a string")
    if not text.strip():
        return {"ok": True, "findings": [], "gaps": [
            {"field": field, "label": label, "note": "Not found in the request."} for field, label in _REQUIRED.items()
        ], "questions": [_question(field) for field in ("scope", "features", "deadline", "acceptance")],
            "conflicts": [], "project_type": "unknown", "review_notice": "No request text was supplied. Add a brief before relying on analysis.",
            "summary": {"supported": 0, "needs_review": 0, "excluded": 0, "missing": len(_REQUIRED)},
            "readiness": {"score": 0, "covered": 0, "total": len(_REQUIRED),
                          "label": "Brief coverage", "method": "Share of tracked brief areas with recognised evidence."},
            "brief_status": "draft_for_human_review", "engine_version": "2.0.0"}

    findings = _extract(text)
    project_type = _project_type(text)
    conflicts = _conflicts(findings)
    seen = {item["field"] for item in findings}
    required = dict(_REQUIRED)
    if project_type in {"website", "ecommerce"}:
        required = {"pages": "Pages", **required}
    gaps = [{"field": field, "label": label, "note": "Not found in the request."}
            for field, label in required.items() if field not in seen]
    tracked_fields = set(required)
    covered_fields = tracked_fields.intersection(seen)
    readiness_total = len(tracked_fields)
    readiness_score = round(100 * len(covered_fields) / readiness_total) if readiness_total else 0

    wanted = [gap["field"] for gap in gaps]
    wanted.extend(item["field"] for item in findings if item["status"] == "needs_review" and item["field"] in _QUESTIONS)
    if project_type == "unknown":
        wanted.append("scope")
    if conflicts:
        wanted.append("features")
    questions = []
    for field in dict.fromkeys(wanted):
        if field in _QUESTIONS:
            question = _question(field)
            related = [item["id"] for item in findings if item["field"] == field and item["status"] == "needs_review"]
            question["linked_finding_ids"] = related
            questions.append(question)
    questions.sort(key=lambda item: (item["priority"], item["field"]))

    counts = {status: sum(item["status"] == status for item in findings) for status in ("supported", "needs_review", "excluded")}
    notice = "Rule-based draft, not a final specification. Verify every finding and resolve all questions with the client."
    if not findings:
        notice = "No known patterns matched. This does not mean the request has no requirements; review it manually."
    elif any(item["field"] == "none" for item in findings):
        notice += " Some wording was not recognised by the current catalogue; review it manually."

    return {
        "ok": True, "findings": findings, "gaps": gaps, "questions": questions,
        "conflicts": conflicts, "project_type": project_type,
        "review_notice": notice,
        "summary": {**counts, "missing": len(gaps), "total_findings": len(findings)},
        "readiness": {"score": readiness_score, "covered": len(covered_fields),
                      "total": readiness_total, "label": "Brief coverage",
                      "method": "Share of tracked brief areas with recognised evidence. This is not an AI confidence score or client approval."},
        "brief_status": "draft_for_human_review", "engine_version": "2.0.0",
    }


def _question(field: str) -> dict:
    priority, text, reason = _QUESTIONS[field]
    return {"field": field, "priority": priority, "text": text, "reason": reason}
