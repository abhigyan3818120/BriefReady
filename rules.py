"""Deterministic phrase rules. Evidence is always an exact slice of the original text."""
import re

I = re.IGNORECASE
CLAUSE = re.compile(r"[^.!?;,\n]+")
SPLIT_BUT = re.compile(r"\bbut\b", I)
NEGATION = re.compile(r"\b(?:no|not|never|without|don['’]?t|doesn['’]?t|won['’]?t)\b", I)
SIMPLE_NEG = re.compile(
    r"\b(?:do not|don['’]t|no need to|no|without)\s+(?:(?:include|add|need|want|have)\s+)?(?:(?:a|an|any)\s+)?$", I)
HEDGE = re.compile(r"\b(?:maybe|perhaps|might|possibly|if|not sure|later)\b", I)
VERB = r"\b(?:show|display|include|add|need|want|have|list|with)s?\s+(?:(?:a|an|the|our|my)\s+)?"
CONTEXT = re.compile(r"\b(?:has been|have been|opened|founded|since \d{4}|years? ago)\b", I)

FEATURES = {  # id: (label, term)
    "menu": ("Menu display", r"menu\b"),
    "contact_form": ("Contact form", r"contact form\b"),
    "gallery": ("Photo gallery", r"(?:photo )?gallery\b"),
    "login": ("User login", r"(?:user )?log-?in\b"),
    "ordering": ("Online ordering", r"online order(?:ing|s)?\b"),
    "payments": ("Online payments", r"(?:online )?payments?\b"),
    "booking": ("Booking", r"(?:online )?(?:booking|reservation)s?\b"),
}
VAGUE = {  # field: (pattern, label, rule_id)
    "style": (r"\b(?:modern|simple|clean|nice|professional|attractive|user-friendly)\b", "Visual style", "VAGUE_STYLE"),
    "deadline": (r"\b(?:quickly|soon|asap|urgently|as soon as possible)\b", "Deadline", "VAGUE_TIME"),
    "performance": (r"\bfast\b", "Speed (delivery or site?)", "VAGUE_FAST"),
    "budget": (r"\b(?:cheap|affordable|low budget)\b", "Budget", "VAGUE_BUDGET"),
    "contact_method": (r"\bcontact us\b", "Contact method", "VAGUE_CONTACT"),
}
DATE = r"(?:\d{1,2}(?:st|nd|rd|th)?\b|(?:next )?(?:mon|tues|wednes|thurs|fri|satur|sun)day\b|next (?:week|month)\b|(?:january|february|march|april|may|june|july|august|september|october|november|december)\b)"
FIELDS = {  # stated details: (label, pattern)
    "pages": ("Pages", r"\b(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten|single)[- ]pages?\b|\b(?:home|about|contact|services|pricing|landing) page\b"),
    "deadline": ("Deadline", r"\b(?:by|before|deadline is|due(?: on)?)\s+" + DATE + r"[^.!?;,\n]*"),
    "budget": ("Budget", r"\bbudget\b[^.!?;\n]*?\d[\d,]*\d?"),
    "content_owner": ("Content provider", r"\b(?:I|we|you)(?:['’]ll| will) (?:provide|send|supply|write)\b[^.!?;,\n]*"),
    "acceptance": ("Acceptance criteria", r"\b(?:acceptance criteria|done when|complete when|considered complete)\b[^.!?;\n]*"),
}
QUESTIONS = {  # field: (priority, question, reason)
    "pages": ("P1", "How many pages do you need, and what should each one contain?", "The pages are not settled."),
    "features": ("P1", "What must visitors be able to do on the site?", "No features are confirmed."),
    "scope": ("P1", "Which pages or functions must be in the first version?", "No core deliverable is clearly supported."),
    "contact_method": ("P1", "What contact method should the website provide?", "The contact channel is not specified."),
    "deadline": ("P2", "What date should we plan around, and is it fixed?", "No clear deadline was recognised."),
    "performance": ("P2", "By “fast”, do you mean quick delivery or a fast-loading site?", "“Fast” has two meanings."),
    "budget": ("P2", "What budget range should we plan within?", "No clear budget was recognised."),
    "content_owner": ("P3", "Who will provide final text, images and brand assets?", "Content ownership was not recognised."),
    "acceptance": ("P4", "What must work for you to consider this complete?", "No acceptance criteria were recognised."),
    "style": ("P5", "Can you share a reference website or describe the style you prefer?", "The style wording is open to interpretation."),
}

REQUIRED = {"pages": "Pages", "features": "Features", "content_owner": "Content provider",
            "deadline": "Deadline", "acceptance": "Definition of done"}

def clauses(text):
    for chunk in CLAUSE.finditer(text):
        start = chunk.start()
        cuts = [m.span() for m in SPLIT_BUT.finditer(chunk.group())]
        pos = 0
        for a, b in cuts + [(len(chunk.group()),) * 2]:
            part = chunk.group()[pos:a]
            if part.strip():
                yield part.strip()
            pos = b

def finding(field, label, status, evidence, rule, polarity="unclear"):
    return dict(field=field, label=label, status=status, evidence=evidence, rule_id=rule, polarity=polarity)

def analyse_clause(c):
    out = []
    def certainty(before):
        return not NEGATION.search(before) and not HEDGE.search(c)

    site = re.search(r"\b(?:build|create|make|design|need|want)\b.{0,40}?\bwebsite\b(?:\s+for\s+(?:my|our|a|the)\s+\w+)?", c, I)
    if site:
        ok = certainty(c[:site.end()])
        out.append(finding("website", "Website", "supported" if ok else "needs_review",
                           site.group(), "SITE_01", "required" if ok else "unclear"))
    for key, (label, term) in FEATURES.items():
        m = re.search(r"\b" + term, c, I)
        if not m:
            continue
        neg = SIMPLE_NEG.search(c[:m.start()])
        direct = re.search(VERB + term, c, I)
        rid = key.upper()
        if neg and not HEDGE.search(c):
            out.append(finding(key, label, "excluded", c[neg.start():m.end()], rid + "_NEG", "excluded"))
        elif direct and certainty(c[:m.start()]):
            out.append(finding(key, label, "supported", direct.group(), rid + "_01", "required"))
        else:
            out.append(finding(key, label, "needs_review", c, rid + "_CAND"))
    for key, (pattern, label, rid) in VAGUE.items():
        for m in re.finditer(pattern, c, I):
            out.append(finding(key, label, "needs_review", m.group(), rid))
    for key, (label, pattern) in FIELDS.items():
        for m in re.finditer(pattern, c, I):
            ok = certainty(c[:m.start()])
            out.append(finding(key, label, "supported" if ok else "needs_review", m.group(),
                               key.upper() + "_01", "stated" if ok else "unclear"))
    if not out:
        kind = "context_only" if CONTEXT.search(c) else "not_recognised"
        out.append(finding("none", "Other wording", kind, c, "NONE", "none"))
    return out

def analyse(text):
    findings = [f for c in clauses(text) for f in analyse_clause(c)]
    seen = {f["field"] for f in findings}
    if seen & set(FEATURES):
        seen.add("features")
    gaps = [dict(field=k, label=label, note="Not found in the request.")
            for k, label in REQUIRED.items() if k not in seen]
    wanted = [g["field"] for g in gaps]
    wanted += [f["field"] for f in findings if f["status"] == "needs_review" and f["field"] in QUESTIONS]
    if not any(f["status"] == "supported" and f["field"] == "website" for f in findings):
        wanted.append("scope")
    questions = []
    for field in dict.fromkeys(wanted):
        p, q, why = QUESTIONS[field]
        questions.append(dict(field=field, priority=p, text=q, reason=why))
    questions.sort(key=lambda q: q["priority"])
    notice = "Only supported patterns were checked. This is not proof the request is complete."
    if all(f["field"] == "none" for f in findings):
        notice = "No supported phrases matched. Review the request manually; nothing is confirmed as absent."
    return dict(ok=True, findings=findings, gaps=gaps, questions=questions, review_notice=notice)
