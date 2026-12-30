"""Deterministic requirement extraction with exact evidence and human-review flags.

BriefReady deliberately does not guess client intent. Rules identify candidate statements;
ambiguous wording and contradictions are surfaced for a person to resolve.
"""
import re

I = re.IGNORECASE
CLAUSE = re.compile(r"[^.!?;\n]+")
SPLIT_BUT = re.compile(r"\bbut\b", I)
HEDGE = re.compile(r"\b(?:maybe|perhaps|might|possibly|if|not sure|later|could|would like to consider|thinking about)\b", I)
CONTEXT = re.compile(r"\b(?:has been|have been|opened|founded|since \d{4}|years? ago)\b", I)

FEATURES = {
    "menu": ("Menu display", r"\bmenus?\b", ("show", "display", "include", "add", "need", "want", "feature", "with")),
    "contact_form": ("Contact form", r"\bcontact forms?\b", ("show", "include", "add", "need", "want", "provide")),
    "gallery": ("Photo gallery", r"\b(?:photo |image )?galleries\b|\bgallery\b", ("show", "include", "add", "need", "want", "have")),
    "login": ("User login", r"\b(?:user )?log-?in\b|\bauthentication\b", ("include", "add", "need", "want", "require", "have")),
    "ordering": ("Online ordering", r"\bonline order(?:ing|s)?\b|\border placement\b", ("include", "add", "need", "want", "allow", "enable", "support", "with")),
    "payments": ("Online payments", r"\b(?:online )?payments?\b|\bpayment gateway\b|\bcheckout\b", ("include", "add", "need", "want", "accept", "enable", "support")),
    "booking": ("Booking", r"\b(?:online )?(?:booking|reservations?)\b|\bappointment scheduling\b", ("include", "add", "need", "want", "allow", "enable", "support", "with")),
    "search": ("Search", r"\b(?:site )?search(?: bar| function)?\b", ("include", "add", "need", "want", "allow", "enable", "support", "with")),
    "profiles": ("User profiles", r"\buser profiles?\b|\bcustomer accounts?\b", ("include", "add", "need", "want", "allow", "enable", "support", "with")),
    "admin": ("Admin dashboard", r"\badmin(?:istrator)? dashboard\b", ("include", "add", "need", "want", "provide", "build", "with")),
    "notifications": ("Notifications", r"\bnotifications?\b|\bemail alerts?\b|\bsms alerts?\b", ("include", "add", "need", "want", "send", "provide")),
    "catalogue": ("Product catalogue", r"\b(?:product|service) catalog(?:ue)?\b|\bproduct listings?\b", ("include", "add", "need", "want", "show", "display", "with")),
    "reviews": ("Reviews and ratings", r"\b(?:reviews?|ratings?)\b", ("include", "add", "need", "want", "show", "display", "allow", "with")),
    "uploads": ("File uploads", r"\b(?:file|document|image) uploads?\b", ("include", "add", "need", "want", "allow", "support", "with")),
    "analytics": ("Analytics", r"\banalytics\b|\breporting dashboard\b", ("include", "add", "need", "want", "provide", "track", "with")),
    "subscriptions": ("Subscriptions", r"\bsubscriptions?\b|\brecurring billing\b", ("include", "add", "need", "want", "support", "enable", "with")),
    "social": ("Social media integration", r"\bsocial media integration\b|\bsocial login\b|\bsocial sharing\b", ("include", "add", "need", "want", "support", "enable", "with")),
}

VAGUE = {
    "style": (r"\b(?:modern|simple|minimal|clean|nice|professional|attractive|user-friendly|intuitive|beautiful)\b", "Visual style", "VAGUE_STYLE"),
    "deadline": (r"\b(?:quickly|soon|asap|urgently|as soon as possible)\b", "Deadline", "VAGUE_TIME"),
    "performance": (r"\bfast\b|\bquick[- ]loading\b", "Speed (delivery or site?)", "VAGUE_FAST"),
    "budget": (r"\b(?:cheap|affordable|low budget|budget-friendly)\b", "Budget", "VAGUE_BUDGET"),
    "contact_method": (r"\bcontact us\b|\bget in touch\b", "Contact method", "VAGUE_CONTACT"),
}
DATE = r"(?:\d{1,2}(?:st|nd|rd|th)?(?:\s+(?:of\s+)?(?:jan\w*|feb\w*|mar\w*|apr\w*|may|jun\w*|jul\w*|aug\w*|sep\w*|oct\w*|nov\w*|dec\w*))?|(?:next )?(?:mon|tues|wednes|thurs|fri|satur|sun)day|next (?:week|month)|(?:january|february|march|april|may|june|july|august|september|october|november|december)(?:\s+\d{1,2})?)"
FIELDS = {
    "pages": ("Pages", r"\b(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten|single)[- ]pages?\b|\b(?:home|about|contact|services|pricing|landing) page\b"),
    "deadline": ("Deadline", r"\b(?:by|before|deadline is|due(?: on)?)\s+" + DATE + r"[^.!?;\n]*"),
    "budget": ("Budget", r"\b(?:budget|spend|cost|price range)\b[^.!?;\n]*?(?:(?:₹|rs\.?|inr|\$|usd)\s*[\d,]+(?:\.\d+)?|[\d,]+(?:\.\d+)?\s*(?:rupees|inr|usd))"),
    "content_owner": ("Content provider", r"\b(?:I|we|you)(?:['’]ll| will) (?:provide|send|supply|write)\b[^.!?;\n]*"),
    "acceptance": ("Acceptance criteria", r"\b(?:acceptance criteria|done when|complete when|considered complete|success means)\b[^.!?;\n]*"),
}
QUESTIONS = {
    "pages": ("P1", "How many pages do you need, and what should each one contain?", "The page structure is not settled."),
    "features": ("P1", "What must visitors be able to do in the first version?", "No recognised core feature is confirmed."),
    "scope": ("P1", "Which pages and functions must be included in the first version?", "The core project scope needs confirmation."),
    "contact_method": ("P1", "What contact method should the website provide (form, email, phone, or chat)?", "The contact channel is not specified."),
    "deadline": ("P2", "What exact delivery date should we plan around, and is it fixed?", "No clear deadline was recognised."),
    "performance": ("P2", "By “fast”, do you mean quick delivery or a fast-loading website?", "“Fast” has more than one meaning."),
    "budget": ("P2", "What budget range and currency should we plan within?", "No numeric budget was recognised."),
    "content_owner": ("P3", "Who will provide the final text, images, logo and other brand assets?", "Content ownership was not recognised."),
    "acceptance": ("P4", "What must work for you to consider this project complete?", "No acceptance criteria were recognised."),
    "style": ("P5", "Can you share a reference website or describe the visual style you prefer?", "The style wording is open to interpretation."),
}
REQUIRED = {"pages": "Pages", "features": "Features", "content_owner": "Content provider", "deadline": "Deadline", "acceptance": "Definition of done"}


def clauses(text):
    for chunk in CLAUSE.finditer(text):
        raw = chunk.group()
        # Split contrastive clauses while retaining exact source offsets.
        matches = list(SPLIT_BUT.finditer(raw))
        pos = 0
        for m in matches:
            if raw[pos:m.start()].strip():
                yield raw[pos:m.start()].strip()
            pos = m.end()
        if raw[pos:].strip():
            yield raw[pos:].strip()


def finding(field, label, status, evidence, rule, polarity="unclear"):
    return dict(field=field, label=label, status=status, evidence=evidence.strip(), rule_id=rule, polarity=polarity)


def _feature_status(clause, match, verbs):
    before = clause[:match.start()]
    # Negation must be close to the feature and must not be part of “don't forget”.
    window = before[-65:]
    if re.search(r"\b(?:do not forget|don't forget|does not forget)\b", window, I):
        return "needs_review", "unclear", "NEGATION_EXCEPTION"
    neg = re.search(r"\b(?:do not|don't|doesn't|does not|won't|will not|no need to|without|exclude|excluding|not include|not add)\b(?:\s+\w+){0,4}\s*$", window, I)
    if neg:
        return "excluded", "excluded", "NEGATED"
    if HEDGE.search(clause):
        return "needs_review", "unclear", "HEDGED"
    # A feature named as a requirement/action is supported; a bare mention remains a candidate.
    action = re.search(r"\b(?:" + "|".join(map(re.escape, verbs)) + r")\b(?:\s+\w+){0,5}\s*$", before, I)
    list_context = re.search(r"\bwith\b", before, I) and not re.search(r"\b(?:but|except|unless)\b", before, I)
    if action or list_context or re.search(r"\b(?:must|should|will|can)\s+(?:have|include|support|provide|allow|offer)\b", before, I):
        return "supported", "required", "FEATURE_DIRECT"
    return "needs_review", "unclear", "FEATURE_CANDIDATE"


def analyse_clause(c):
    out = []
    site = re.search(r"\b(?:build|create|make|design|need|want|develop)\b.{0,55}?\bwebsite\b", c, I)
    if site:
        status = "needs_review" if HEDGE.search(c) else "supported"
        out.append(finding("website", "Website", status, site.group(), "SITE_01", "required" if status == "supported" else "unclear"))
    for key, (label, pattern, verbs) in FEATURES.items():
        for m in re.finditer(pattern, c, I):
            status, polarity, suffix = _feature_status(c, m, verbs)
            # Include a short exact phrase around the feature, including its action/negation where possible.
            start = max(0, m.start() - 55)
            evidence = c[start:m.end()].strip()
            out.append(finding(key, label, status, evidence, key.upper() + "_" + suffix, polarity))
    for key, (pattern, label, rid) in VAGUE.items():
        for m in re.finditer(pattern, c, I):
            out.append(finding(key, label, "needs_review", m.group(), rid))
    for key, (label, pattern) in FIELDS.items():
        for m in re.finditer(pattern, c, I):
            out.append(finding(key, label, "needs_review" if HEDGE.search(c[:m.start()+1]) else "supported", m.group(), key.upper() + "_01", "stated"))
    if not out:
        kind = "context_only" if CONTEXT.search(c) else "not_recognised"
        out.append(finding("none", "Other wording", kind, c, "NONE", "none"))
    return out


def analyse(text):
    findings = [f for c in clauses(text) for f in analyse_clause(c)]
    seen = {f["field"] for f in findings}
    if any(f["field"] in FEATURES and f["status"] == "supported" for f in findings):
        seen.add("features")
    # Missing-field checks are unconditional: lack of a recognised feature must not suppress gaps.
    gaps = [dict(field=k, label=label, note="Not found in the request.") for k, label in REQUIRED.items() if k not in seen]

    conflicts = []
    for key in FEATURES:
        positive = [f for f in findings if f["field"] == key and f["status"] == "supported"]
        negative = [f for f in findings if f["field"] == key and f["status"] == "excluded"]
        if positive and negative:
            conflicts.append(dict(field=key, label=positive[0]["label"],
                message=f"The request both includes and excludes {positive[0]['label'].lower()}. Ask the client to decide; BriefReady has not chosen a side.",
                included=[f["evidence"] for f in positive], excluded=[f["evidence"] for f in negative]))
            # Keep both findings visible but mark their status as needs_review for the UI grouping.
            for f in positive + negative:
                f["status"] = "needs_review"
                f["polarity"] = "conflict"
                f["rule_id"] += "_CONFLICT"

    wanted = [g["field"] for g in gaps]
    wanted += [f["field"] for f in findings if f["status"] == "needs_review" and f["field"] in QUESTIONS]
    if not any(f["status"] == "supported" and f["field"] == "website" for f in findings):
        wanted.append("scope")
    for conflict in conflicts:
        wanted.append("features")
    questions = []
    for field in dict.fromkeys(wanted):
        if field in QUESTIONS:
            p, q, why = QUESTIONS[field]
        elif field == "features":
            p, q, why = ("P1", "The request contains conflicting feature instructions. Which version should we follow?", "A feature is both included and excluded.")
        else:
            continue
        questions.append(dict(field=field, priority=p, text=q, reason=why))
    questions.sort(key=lambda q: (q["priority"], q["field"]))
    notice = "Rule-based review only. Check every finding with the client; unrecognised wording may still contain requirements."
    if all(f["field"] == "none" for f in findings):
        notice = "No supported phrases matched. Review the request manually; nothing is confirmed absent."
    return dict(ok=True, findings=findings, gaps=gaps, questions=questions, conflicts=conflicts, review_notice=notice)
