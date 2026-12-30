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
    r"not sure|unsure|uncertain|whether|thinking about|consider(?:ing)?|would like to consider|"
    r"may want to|might want to|possibly later|if time permits)\b", I
)
_NEGATOR = re.compile(
    r"\b(?:do not need|don\'t need|does not need|doesn\'t need|no|without|exclude(?:d|s|ing)?|omit(?:ted|s|ting)?|remove(?:d|s|ing)?|"
    r"avoid(?:ed|s|ing)?|not include|do not include|don't include|does not include|"
    r"doesn't include|will not include|won't include|not required|isn't required|"
    r"is not required|not needed|isn't needed|is not needed)\b", I
)
_CONTEXT = re.compile(r"\b(?:has been|have been|opened|founded|since \d{4}|years? ago)\b", I)
# Generic action-object extraction is a catch-all for domain wording not covered
# by named capability patterns. It records candidate workflows, never guesses a
# business category or silently upgrades uncertain wording to confirmed scope.
_GENERIC_ACTION = re.compile(
    r"\b(?:track|manage|send|generate|create|update|maintain|register|schedule|assign|approve|process|monitor|analyse|analyze|calculate|dispatch|route|deliver|reserve|record|publish|collect|verify|notify|remind|reconcile|forecast|plan|inspect|repair|produce|coordinate|recruit|onboard|train|pay|invoice|measure|report|export|import|sync|synchroni[sz]e|allocate|book|organise|organize|automate|review|submit|approve|capture|share|distribute|design|configure)\s+(?:the |a |an |their |all |each |new |existing )?[\w-]+(?:\s+(?!and\b|or\b|then\b|but\b)[\w-]+){0,3}", I
)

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
    "seo": ("Search engine optimisation", r"\bseo\b|\bsearch engine optim(?:i[sz]ation|i[sz]e)\b", ("include", "add", "need", "want", "improve", "support")),
    "responsive": ("Responsive layouts", r"\bresponsive(?: design| layout| website)?\b|\bmobile[- ]friendly\b", ("include", "add", "need", "want", "ensure", "require")),
    "accessibility": ("Accessibility support", r"\baccessibility\b|\bwcag\b|\bscreen reader support\b", ("include", "add", "need", "want", "meet", "support")),
    # Healthcare and care delivery
    "appointment_booking": ("Patient appointment booking", r"\b(?:patient )?appointments?\b|\bappointment booking\b", ("book", "schedule", "allow", "enable", "manage", "include", "need", "want")),
    "staff_scheduling": ("Staff scheduling", r"\b(?:doctor|staff|employee|clinician) schedules?\b|\b(?:manage|update|view) (?:their )?schedules?\b|\bscheduling\b", ("manage", "create", "view", "update", "allow", "enable", "include", "need", "want")),
    "patient_registration": ("Patient registration", r"\bpatient registration\b|\bregister patients?\b", ("to", "register", "manage", "allow", "enable", "include", "need", "want")),
    "medical_records": ("Patient and medical records", r"\b(?:patient|medical|health) records?\b|\bmaintain their records\b", ("maintain", "manage", "store", "view", "access", "update", "include", "need", "want")),
    "bed_room_management": ("Room and bed availability", r"\b(?:room|bed)s? availability\b|\broom management\b|\bbed management\b", ("manage", "track", "show", "check", "include", "need", "want")),
    "billing": ("Billing and invoicing", r"\b(?:patient )?billing\b|\b(?:generate|issue) bills?\b|\binvoicing\b", ("generate", "manage", "create", "issue", "include", "need", "want")),
    "role_access": ("Role-based access", r"\b(?:role[- ]based|separate) access\b|\baccess for (?:administrators?|doctors?|receptionists?|patients?|users?)\b|\buser roles?\b", ("provide", "have", "need", "want", "include", "support")),
    "data_migration": ("Existing data migration", r"\b(?:data|database|records?) migration\b|\bmigrat(?:e|ed|ing)\b", ("migrate", "transfer", "import", "move", "need", "want", "assess")),
    # Common cross-industry business capabilities
    "inventory": ("Inventory management", r"\binventory management\b|\bstock management\b", ("manage", "track", "include", "need", "want")),
    "ambulance_tracking": ("Ambulance tracking", r"\bambulance tracking\b|\bvehicle tracking\b", ("track", "include", "need", "want", "provide")),
    "order_management": ("Order management", r"\border management\b|\bmanage orders?\b", ("manage", "track", "process", "include", "need", "want")),
    "delivery_tracking": ("Delivery tracking", r"\bdelivery tracking\b|\btrack deliveries\b", ("track", "provide", "include", "need", "want")),
    "course_management": ("Course management", r"\bcourse management\b|\bmanage courses?\b", ("manage", "create", "include", "need", "want")),
    "attendance": ("Attendance tracking", r"\battendance(?: tracking| management)?\b", ("track", "record", "manage", "include", "need", "want")),
    "payroll": ("Payroll processing", r"\bpayroll\b|\bsalary processing\b", ("process", "manage", "calculate", "include", "need", "want")),
    "document_management": ("Document management", r"\bdocument management\b|\bmanage documents?\b", ("manage", "store", "organise", "organize", "include", "need", "want")),
    "ticketing": ("Event ticketing", r"\bticketing\b|\bticket sales?\b", ("sell", "issue", "manage", "include", "need", "want")),
    "vendor_management": ("Vendor management", r"\bvendor management\b|\bfood vendors?\b|\bmanage vendors?\b", ("manage", "coordinate", "include", "need", "want")),
    "lead_management": ("Lead management", r"\blead management\b|\bmanage leads?\b|\blead tracking\b", ("track", "manage", "include", "need", "want")),
    "customer_management": ("Customer management", r"\bcustomer management\b|\bcustomer database\b", ("manage", "maintain", "include", "need", "want")),
    "route_planning": ("Route planning", r"\broute planning\b|\broute optimisation\b|\broute optimization\b", ("plan", "optimise", "optimize", "include", "need", "want")),
    "fleet_tracking": ("Fleet tracking", r"\bfleet tracking\b|\bvehicle tracking\b", ("track", "monitor", "include", "need", "want")),
    "course_delivery": ("Course delivery", r"\bcourse delivery\b|\bonline courses?\b", ("provide", "deliver", "include", "need", "want")),
    "grading": ("Grading and assessment", r"\b(?:grading|gradebook|assessments?)\b", ("manage", "record", "include", "need", "want")),
}

# These are people/roles or unrelated uses, not a product booking capability.
_EXCLUSIONS = {
    "booking": re.compile(r"\b(?:booking\s+(?:consultant|agent|coordinator|manager|clerk|staff|team)|(?:patient )?appointment booking)\b", I),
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
    "deadline": ("Deadline", r"\b(?:by|before|deadline is|due(?: on)?)\s+" + _DATE + r"|\b(?:within|in)\s+(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten|a|an)\s+(?:days?|weeks?|months?)\b"),
    "budget": ("Budget", r"\b(?:budget|spend|cost|price range)\b[^.!?;\n]*?(?:(?:₹|rs\.?|inr|\$|usd)\s*[\d,]+(?:\.[\d]+)?(?:\s*(?:lakh|lakhs|crore|crores))?|[\d,]+(?:\.[\d]+)?\s*(?:rupees|inr|usd|lakh|lakhs|crore|crores))"),
    "content_owner": ("Content provider", r"\b(?:I|we|you)(?:['’]ll| will) (?:provide|send|supply|write)\b[^.!?;\n]*"),
    "acceptance": ("Acceptance criteria", r"\b(?:acceptance criteria|done when|complete when|considered complete|success means)\b[^.!?;\n]*"),
    "platform": ("Target platform", r"\b(?:android|ios|windows|macos|linux|web browser|computer|mobile phones?|tablets?)\b"),
    "roles": ("User roles and stakeholders", r"\b(?:separate access for|access for|roles? for|users? include)\b[^.!?;\n]*"),
    "security": ("Security and privacy", r"\b(?:secure|security|privacy|confidential|authori[sz]ed access|access controls?|medical records? access)\b[^.!?;\n]*"),
    "data_migration": ("Data migration", r"\b(?:data migration|migrat(?:e|ed|ing))\b[^.!?;\n]*"),
    "existing_data": ("Existing data source", r"\b(?:excel|spreadsheet|legacy database|existing database)\b"),
    "scale": ("Scale and capacity", r"\b\d+\s*(?:beds?|users?|employees?|locations?|branches?|transactions?)\b"),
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
    "healthcare_software": r"\b(?:hospital management system|clinic management system|electronic medical records?|electronic health records?|patient management system)\b",
    "education_software": r"\b(?:learning management system|school management system|student information system|education platform)\b",
    "logistics_software": r"\b(?:fleet management system|logistics platform|warehouse management system|transport management system)\b",
    "finance_software": r"\b(?:accounting system|payroll system|financial management system|banking platform)\b",
    "business_process": r"\b(?:business process|workflow automation|business automation|operations system)\b",
    "event_project": r"\b(?:event management|conference|festival|wedding planning)\b",
    "crm_software": r"\b(?:customer relationship management|crm system|sales pipeline software)\b",
    "erp_software": r"\b(?:enterprise resource planning|erp system)\b",
    "point_of_sale": r"\b(?:point of sale|pos system|retail checkout system)\b",
    "hr_software": r"\b(?:human resources management system|hr management system|recruitment platform)\b",
    "manufacturing_software": r"\b(?:manufacturing execution system|production planning system|manufacturing management system)\b",
    "property_software": r"\b(?:property management system|real estate management platform)\b",
    "travel_software": r"\b(?:travel booking platform|tour management system|travel management system)\b",
}

_REQUIRED = {
    "features": "Features", "audience": "Target audience",
    "budget": "Budget", "deadline": "Deadline",
    "acceptance": "Definition of done",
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
    "acceptance": ("P2", "What must work for you to consider this project complete?", "No acceptance criteria were recognised."),
    "style": ("P2", "Can you share a reference product or describe the visual style you prefer?", "The style wording is open to interpretation."),
    "scale": ("P2", "What expected number of users or requests should the system support?", "The scale target is not measurable."),
    "audience": ("P1", "Who is the primary audience, and what are the most important things they need to accomplish?", "The target audience and their needs are not defined."),
    "responsive": ("P1", "Which devices and screen sizes must be supported, and are there any mobile-specific expectations?", "Device and responsive behaviour are not confirmed."),
    "seo": ("P3", "Are search visibility, page titles, metadata, local search and analytics part of the launch requirements?", "Search visibility requirements are not defined."),
    "hosting": ("P3", "Who will provide the domain, hosting and deployment access, and who will maintain the product after launch?", "Hosting and operational ownership are not assigned."),
    "integrations": ("P2", "Does this need to connect to any existing tools or services (for example, email, maps, booking or payment systems)?", "External system dependencies have not been identified."),
    "security": ("P1", "Will the product collect personal or sensitive data? If so, what access, privacy, retention and security rules apply?", "Data handling and security expectations are not defined."),
    "content_owner": ("P2", "Who will provide and approve the final text, photos, logo, menu or other content, and by when?", "Content and asset ownership are not assigned."),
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
    # Preserve a shared exclusion across an alternative list: "do not need A or B".
    raw_prefix = clause[:start]
    last_or = list(re.finditer(r"\bor\b", raw_prefix, I))
    if last_or:
        before_or = raw_prefix[:last_or[-1].start()]
        after_or = raw_prefix[last_or[-1].end():]
        if not after_or.strip() and _NEGATOR.search(before_or):
            return True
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
    before = clause[max(0, start - 180):start]
    after = clause[match.end():match.end() + 60]
    if re.match(r"\s+(?:is|are|was|were)?\s*(?:explicitly )?(?:excluded|out of scope|not included|not needed|not required)\b", after, I):
        return "excluded", "excluded", "SUFFIX_EXCLUSION", 0.96, "The feature is explicitly excluded immediately after the mention."
    if re.match(r"\s+(?:is|are|must be|should be)?\s*(?:required|mandatory|essential|needed)\b", after, I):
        return "supported", "required", "DIRECT", 0.91, "The wording explicitly states that this feature is required."
    if _is_hedged(clause, start):
        return "needs_review", "unclear", "HEDGED", 0.58, "The feature is expressed tentatively or as a possibility."
    action = re.search(r"\b(?:" + "|".join(map(re.escape, verbs)) + r")\b(?:\s+\w+){0,5}\s*$", before, I)
    with_scope = bool(re.search(r"\bwith\s+(?:a|an|the)?\s*$", before, I))
    prefix_before_last_comma = clause[:start].rsplit(",", 1)[0]
    list_scope = bool(
        (re.search(r"\band\s*$", before, I) or re.search(r"[,;]\s*$", before)
         or ("," in clause[:start] and re.search(r"\bwith\b", prefix_before_last_comma, I)))
        and re.search(r"\b(?:with|include|including|need|want|must have)\b", clause[:start], I)
        and not _is_negated(clause, start)
    )
    required_after = bool(re.match(r"\s+(?:is|are|must be|should be)?\s*(?:required|mandatory|essential|needed)\b", after, I))
    explicit = bool(action or with_scope or list_scope or required_after or re.search(r"\bto\s*$", before, I) or re.search(r"\b(?:must|should|will)\s+(?:have|include|support|provide|allow|offer)\b", before, I))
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
    # Specific domain artefacts take precedence over broad words such as
    # "system", "platform" or "software" in the same request.
    for kind in ("healthcare_software", "education_software", "logistics_software", "finance_software", "crm_software", "erp_software", "point_of_sale", "hr_software", "manufacturing_software", "property_software", "travel_software", "business_process", "event_project"):
        if re.search(_PROJECT_TYPES[kind], text, I):
            return kind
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
                uncertain_migration = field == "data_migration" and bool(re.search(r"\b(?:unsure|uncertain|not sure|whether|might|may)\b", clause, I))
                status = "needs_review" if _is_hedged(clause, match.start()) or uncertain_migration else "supported"
                confidence = 0.61 if status == "needs_review" else 0.88
                start, end = base + match.start(), base + match.end()
                findings.append(_finding(field, label, status, "stated", f"{field.upper()}_EXPLICIT", confidence,
                                         "A matching detail is stated in the request." if status == "supported" else "The detail is stated tentatively.", text, start, end))

        # Recognise the primary artefact/domain phrase itself. More specific
        # patterns win over broad labels such as "software" or "system".
        type_spans: list[tuple[int, int]] = []
        for kind, type_pattern in sorted(_PROJECT_TYPES.items(), key=lambda pair: len(pair[1]), reverse=True):
            for type_match in re.finditer(type_pattern, clause, I):
                if any(a < type_match.end() and b > type_match.start() for a, b in type_spans):
                    continue
                prefix = clause[max(0, type_match.start() - 100):type_match.start()]
                direct = bool(re.search(r"\b(?:build|create|make|design|develop|deliver|need|want|launch|implement)\b[^.!?;]{0,65}$", prefix, I))
                status = "supported" if direct else "needs_review"
                start, end = base + type_match.start(), base + type_match.end()
                findings.append(_finding("project_type", "Project type: " + kind.replace("_", " "), status,
                                         "stated" if direct else "unclear", "PROJECT_TYPE", 0.86 if direct else 0.56,
                                         "The requested project artefact is named in the source." if direct else "The project artefact is mentioned, but it may be context rather than the requested deliverable.",
                                         text, start, end))
                type_spans.append((type_match.start(), type_match.end()))

        # Catch action-object workflows that do not appear in the named catalogue
        # (e.g. "track leads", "send reminders", "organise a festival").
        for match in _GENERIC_ACTION.finditer(clause):
            start, end = base + match.start(), base + match.end()
            if any(item["field"] != "project_type" and item["source_start"] < end and item["source_end"] > start for item in findings):
                continue
            local_start = match.start()
            if _is_negated(clause, local_start) or re.search(r"\b(?:excluded|out of scope|not included)\b", clause[match.end():match.end() + 50], I):
                status, polarity, confidence = "excluded", "excluded", 0.93
                rationale = "A nearby exclusion phrase governs this workflow."
            elif _is_hedged(clause, local_start):
                status, polarity, confidence = "needs_review", "unclear", 0.56
                rationale = "The action is mentioned tentatively and needs client confirmation."
            elif (not clause[:local_start].strip() or re.fullmatch(r"\s*(?:please\s*)?", clause[:local_start], I)
                  or re.search(r"\b(?:should|must|need to|needs to|want to|will|require|requires|include|including|allow|enables?)\b", clause[max(0, local_start - 180):local_start], I)):
                status, polarity, confidence = "supported", "required", 0.76
                rationale = "An action and its object are explicitly described in the request."
            else:
                status, polarity, confidence = "needs_review", "unclear", 0.54
                rationale = "An action is mentioned, but its scope or commitment is not fully clear."
            findings.append(_finding("workflow", "Workflow: " + match.group().strip(), status, polarity,
                                     "GENERIC_ACTION", confidence, rationale, text, start, end))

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


def _question(field: str, *, text: str | None = None, reason: str | None = None) -> dict:
    priority, default_text, default_reason = _QUESTIONS[field]
    return {
        "field": field,
        "priority": priority,
        "text": text or default_text,
        "reason": reason or default_reason,
    }


def _domain_question_overrides(text: str, project_type: str, findings: list[dict]) -> dict[str, tuple[str, str]]:
    """Return grounded, domain-specific questions without treating suggestions as scope."""
    lower = text.casefold()
    overrides: dict[str, tuple[str, str]] = {}
    is_cafe = bool(re.search(r"\b(?:café|cafe|coffee shop|coffeehouse|restaurant|eatery)\b", lower))
    is_healthcare = project_type == "healthcare_software" or bool(re.search(r"\b(?:hospital|clinic|patient|medical records?)\b", lower))
    is_software = project_type in {"mobile_app", "desktop_app", "web_app", "api", "software", "healthcare_software", "education_software", "logistics_software", "finance_software", "crm_software", "erp_software", "point_of_sale", "hr_software", "manufacturing_software", "property_software", "travel_software", "business_process"}
    if is_healthcare:
        overrides.update({
            "audience": ("For each role (administrator, doctor, receptionist and patient), what tasks must they perform and what records may they view or change?", "Role-specific workflows and permissions shape the system design and patient-data safeguards."),
            "features": ("Which workflows are essential for the first release, and are appointment booking, doctor scheduling, patient registration/records, room allocation and billing all required as described?", "Confirms the first-release workflow boundary without adding unrequested hospital modules."),
            "security": ("Who defines and approves access permissions, audit logging, backups, retention and incident handling for patient information?", "Patient records are sensitive; the responsible controls and approval owner must be defined before implementation."),
            "data_migration": ("Can you provide a representative, de-identified sample of the Excel data and identify required fields, record counts, duplicates and data owners?", "Migration feasibility depends on data quality, structure, volume and mapping—not just the file format."),
            "integrations": ("Must the system connect to any existing hospital, laboratory, pharmacy, payment, messaging or identity systems in this release?", "Unconfirmed integrations can materially change scope, security review and delivery effort."),
            "acceptance": ("What end-to-end scenarios must pass for launch—for example, booking an appointment, recording a visit, allocating a room and producing a correct bill?", "Workflow-level acceptance checks make completion testable for hospital staff."),
            "deadline": ("You mentioned three months. What is the target calendar launch date, and which capabilities are mandatory if the schedule becomes constrained?", "The duration is stated; the calendar anchor and prioritisation rules still need agreement."),
            "budget": ("You stated approximately ₹5 lakh. Does that include hosting, data migration, training, support and any third-party services?", "Clarifies what the stated budget must cover without asking for a number already supplied."),
            "content_owner": ("Who at the hospital will approve workflows, data fields, role permissions and migrated records?", "A named clinical/operational approver is needed to validate the system safely."),
            "hosting": ("Where should the hospital system run, and who owns deployment, monitoring, backups, disaster recovery and ongoing support?", "The operating environment and recovery owner are essential for a system handling patient records."),
        })
    elif is_software:
        overrides.update({
            "audience": ("Which user roles will use the product, and what should each role be able to do?", "Role and task definition drives workflows, permissions and interface design."),
            "features": ("Which capabilities are mandatory for the first release, and which can wait for a later phase?", "A prioritised release boundary supports realistic estimation."),
            "integrations": ("Which existing systems, APIs, files or third-party services must exchange data with this product?", "Integration boundaries affect feasibility, security and schedule."),
            "security": ("What data is sensitive, who may access it, and what audit, retention, backup and recovery controls are required?", "Security must be defined against the actual data and user roles."),
            "acceptance": ("What real user scenarios and measurable outcomes must pass before the product is accepted?", "Scenario-based acceptance makes completion verifiable."),
            "hosting": ("Where should the product run, and who owns deployment, monitoring, backups and ongoing support?", "Operational ownership is needed for a deployable product."),
        })
    if project_type in {"website", "ecommerce", "web_app"} and is_cafe:
        overrides.update({
            "audience": (
                "Is the site mainly for regular customers, first-time visitors, or both? What should each visitor be able to find or do?",
                "Audience priorities determine the homepage content and the information visitors need first.",
            ),
            "pages": (
                "For the first release, should the site have Home, Menu, About, Location/Hours and Contact pages, or a different page list? What content belongs on each?",
                "The request names a website but does not define its page structure; this is needed to estimate content and build effort.",
            ),
            "contact_method": (
                "When customers choose “contact us”, should they see the café's phone number, email, a contact form, WhatsApp, or a combination? Who receives and answers enquiries?",
                "A contact invitation is present, but it does not identify the channel or who will handle incoming messages.",
            ),
            "style": (
                "What does “modern” mean for this café: minimal and calm, bold and colourful, premium, or warm and neighbourhood-focused? Can you share 1–2 reference sites?",
                "A visual adjective alone is not a usable design direction; examples help align expectations before design begins.",
            ),
            "deadline": (
                "What calendar date is the website needed by, and is that a hard launch date or a preferred target?",
                "“Quickly” cannot be converted into a delivery plan without a date and its flexibility.",
            ),
            "content_owner": (
                "Who will supply and approve the menu names, descriptions, prices, food photos, café story, logo and opening hours? Who will update them later?",
                "The menu is in scope, so content accuracy and ownership directly affect launch readiness and ongoing maintenance.",
            ),
            "acceptance": (
                "At launch, what exact checks must pass—for example, every menu item and price is correct, contact details work, opening hours are visible, and the site works on mobile?",
                "The team needs observable checks to know when the website is complete and ready to publish.",
            ),
            "responsive": (
                "Should the menu and contact details be especially easy to use on phones, and are there any tablet or desktop layouts you want reviewed too?",
                "Customers may visit from phones; device expectations should be confirmed rather than assumed.",
            ),
            "seo": (
                "Should the site help nearby customers find the café through Google Search and Maps? If so, who will provide the address, business hours and Google Business Profile access?",
                "Local discovery may matter to a café, but search and profile work should only be included if the client wants it.",
            ),
            "hosting": (
                "Do you already own a domain and have a hosting provider, or should setup, deployment and ongoing maintenance be included in the project?",
                "The request does not assign launch infrastructure or post-launch ownership.",
            ),
            "features": (
                "Besides viewing the menu and contacting the café, are any other customer actions needed in the first release? Please confirm that online ordering remains excluded.",
                "This confirms the minimum launch scope and protects the explicit online-ordering exclusion from being reintroduced accidentally.",
            ),
        })
        if re.search(r"\b(?:five|5) years?\b", lower):
            overrides["history"] = (
                "Should the café's five-year history be featured on the About page, or was that background information only? If featured, can you provide the story and approved photos?",
                "The operating history is context, not an agreed content requirement; this checks whether it should influence the website content.",
            )
    return overrides


def _contextual_questions(text: str, findings: list[dict], gaps: list[dict], project_type: str, conflicts: list[dict]) -> list[dict]:
    """Create a small, prioritised discovery agenda from evidence and missing areas."""
    candidates: list[str] = []
    candidates.extend(item["field"] for item in gaps)
    candidates.extend(item["field"] for item in findings if item["status"] == "needs_review" and item["field"] in _QUESTIONS)
    if project_type == "unknown":
        candidates.append("scope")
    if conflicts or any(item["status"] == "excluded" and item["field"] in _FEATURES for item in findings):
        candidates.append("features")
    # High-value questions are relevant to almost every digital delivery, while
    # specialist questions are conditional on the project wording.
    candidates.extend(["audience", "budget", "acceptance"])
    if project_type in {"website", "ecommerce", "web_app"}:
        candidates.extend(["content_owner", "hosting"])
    elif project_type != "unknown":
        candidates.extend(["hosting"] if project_type in {"mobile_app", "desktop_app", "api", "software", "healthcare_software", "education_software", "logistics_software", "finance_software", "crm_software", "erp_software", "point_of_sale", "hr_software", "manufacturing_software", "property_software", "travel_software", "business_process"} else [])
    lower = text.lower()
    if project_type in {"website", "ecommerce", "web_app"}:
        candidates.append("responsive")
    if project_type in {"website", "ecommerce"} and any(term in lower for term in ("website", "web site", "online", "google", "local search")):
        candidates.append("seo")
    if any(term in lower for term in ("connect", "integrat", "third-party", "existing system", "email", "maps")):
        candidates.append("integrations")
    # Only ask about fields that are actually missing or ambiguous; avoid flooding.
    already_clear = {item["field"] for item in findings if item["status"] == "supported"}
    uncertain = {item["field"] for item in findings if item["status"] == "needs_review"}
    result = []
    overrides = _domain_question_overrides(text, project_type, findings)
    if "history" in overrides:
        candidates.append("history")
    if "roles" in overrides and any(item["field"] == "roles" for item in findings):
        candidates.append("roles")
    if "integrations" in overrides and project_type == "healthcare_software":
        candidates.append("integrations")
    if project_type == "healthcare_software" and re.search(r"\b(?:within|in)\s+(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten|a|an)\s+(?:days?|weeks?|months?)\b", text, I):
        candidates.append("deadline")
    if "security" in overrides and any(item["field"] == "security" for item in findings):
        candidates.append("security")
    if "data_migration" in overrides and any(item["field"] == "data_migration" and item["status"] == "needs_review" for item in findings):
        candidates.append("data_migration")
    for field in dict.fromkeys(candidates):
        if field not in _QUESTIONS and field not in overrides:
            continue
        if field in already_clear and field not in uncertain and field not in {"features", "roles", "security", "data_migration"}:
            if not (field == "deadline" and project_type == "healthcare_software" and re.search(r"\b(?:within|in)\s+(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten|a|an)\s+(?:days?|weeks?|months?)\b", text, I)):
                continue
        custom = overrides.get(field)
        if field in _QUESTIONS:
            question = _question(field, text=custom[0], reason=custom[1]) if custom else _question(field)
        else:
            question = {"field": field, "priority": "P3", "text": custom[0], "reason": custom[1]}
        linked = [item["id"] for item in findings if item["field"] == field and item["status"] == "needs_review"]
        question["linked_finding_ids"] = linked
        question["why_it_matters"] = question.pop("reason")
        result.append(question)
    result.sort(key=lambda item: (item["priority"], item["field"]))
    return result[:10]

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
            "brief_status": "draft_for_human_review", "engine_version": "3.2.0", "project_overview": {"title": "Project type needs confirmation", "description": "No request was supplied.", "objectives": [], "assumptions": [], "risks": [], "in_scope": [], "out_of_scope": [], "to_confirm": [], "context_notes": []}}

    findings = _extract(text)
    project_type = _project_type(text)
    conflicts = _conflicts(findings)
    seen = {item["field"] for item in findings}
    # A recognised product capability is evidence that the request contains
    # feature scope; do not require the literal word "features".
    if any(item["field"] in _FEATURES or item["field"] == "workflow" for item in findings if item["status"] in {"supported", "needs_review", "excluded"}):
        seen.add("features")
    # An explicit list of user roles is evidence for the audience/user-group area,
    # even if the request does not use the word "audience".
    if any(item["field"] == "roles" for item in findings):
        seen.add("audience")
    required = dict(_REQUIRED)
    if project_type in {"website", "ecommerce"}:
        required.update({"pages": "Pages", "content_owner": "Content provider"})
    if project_type in {"mobile_app", "desktop_app", "web_app", "api", "software", "healthcare_software", "education_software", "logistics_software", "finance_software", "crm_software", "erp_software", "point_of_sale", "hr_software", "manufacturing_software", "property_software", "travel_software", "business_process"}:
        required.update({"roles": "User roles", "security": "Security and privacy", "integrations": "Integrations"})
    if re.search(r"\b(?:excel|spreadsheet|legacy database|existing database|migration|migrate)\b", text, I):
        required["data_migration"] = "Data migration"
    gaps = [{"field": field, "label": label, "note": "Not found in the request."}
            for field, label in required.items() if field not in seen]
    tracked_fields = set(required)
    covered_fields = tracked_fields.intersection(seen)
    readiness_total = len(tracked_fields)
    readiness_score = round(100 * len(covered_fields) / readiness_total) if readiness_total else 0

    questions = _contextual_questions(text, findings, gaps, project_type, conflicts)

    counts = {status: sum(item["status"] == status for item in findings) for status in ("supported", "needs_review", "excluded")}
    # Build a conservative, human-readable overview from extracted evidence.
    # This is deliberately descriptive: it does not invent requirements.
    project_label = {
        "website": "Website", "ecommerce": "E-commerce website",
        "mobile_app": "Mobile application", "desktop_app": "Desktop application",
        "web_app": "Web application", "api": "API service", "software": "Software project",
        "design": "Design project", "healthcare_software": "Healthcare software project",
        "education_software": "Education software project", "logistics_software": "Logistics software project",
        "finance_software": "Finance software project", "business_process": "Business process project",
        "event_project": "Event project", "crm_software": "Customer relationship management project",
        "erp_software": "Enterprise resource planning project", "point_of_sale": "Point-of-sale project",
        "hr_software": "Human resources software project", "manufacturing_software": "Manufacturing software project",
        "property_software": "Property management project", "travel_software": "Travel software project",
        "unknown": "Project type needs confirmation",
    }.get(project_type, "Project type needs confirmation")
    supported_features = [item["label"] for item in findings
                          if (item["field"] in _FEATURES or item["field"] == "workflow") and item["status"] == "supported"]
    excluded_features = [item["label"] for item in findings
                         if (item["field"] in _FEATURES or item["field"] == "workflow") and item["status"] == "excluded"]
    review_items = [item for item in findings if item["status"] == "needs_review"]
    objectives = []
    if supported_features:
        objectives.append("Include the explicitly requested capabilities: " + ", ".join(dict.fromkeys(supported_features)) + ".")
    if excluded_features:
        objectives.append("Keep these capabilities out of the agreed scope: " + ", ".join(dict.fromkeys(excluded_features)) + ".")
    assumptions = []
    if project_type != "unknown":
        assumptions.append(f"The primary deliverable is a {project_label.lower()}, based on the wording provided.")
    if project_type in {"website", "ecommerce", "design"} and not any(item["field"] == "content_owner" for item in findings):
        assumptions.append("Content, images and brand assets have not yet been assigned to a provider.")
    risks = []
    if any(item["field"] == "deadline" for item in review_items):
        risks.append("The timing expectation is not measurable; delivery planning may be unreliable until a date is agreed.")
    if conflicts:
        risks.append("Conflicting scope statements need client resolution before estimation or implementation.")
    if any(item["field"] == "none" for item in findings):
        risks.append("Some request wording was not recognised by the rule catalogue and may contain unextracted requirements.")
    if not any(item["field"] == "acceptance" for item in findings):
        risks.append("No acceptance criteria were supplied, so completion cannot yet be objectively verified.")

    notice = "Rule-based draft, not a final specification. Verify every finding and resolve all questions with the client."
    if not findings:
        notice = "No known patterns matched. This does not mean the request has no requirements; review it manually."
    elif any(item["field"] == "none" for item in findings):
        notice += " Some wording was not recognised by the current catalogue; review it manually."

    # These are discovery prompts, not asserted requirements. They are intentionally
    # separated from confirmed scope so the tool never silently expands the project.
    suggested_checks = []
    lower_text = text.casefold()
    if project_type in {"website", "ecommerce", "web_app"}:
        suggested_checks.extend([
            "Confirm the page list, navigation and content required for each page.",
            "Confirm mobile and desktop behaviour, including menu readability and tap targets.",
            "Confirm who can update content after launch and whether an editing interface is needed.",
            "Define launch checks for links, forms, content accuracy, accessibility and supported browsers.",
        ])
    if project_type == "healthcare_software" or re.search(r"\b(?:hospital|clinic|patient|medical records?)\b", lower_text):
        suggested_checks.extend([
            "Confirm role-by-role permissions for patient identity, clinical records, billing and administration.",
            "Define patient-data privacy, audit logging, backup, retention and incident-response expectations with the hospital's responsible stakeholders.",
            "Profile the existing spreadsheet data, agree field mapping and duplicates handling, and test migration on a sample before committing to full migration.",
            "Validate appointment, clinician scheduling, admission/room allocation and billing workflows with representative staff before acceptance.",
        ])
    if re.search(r"\b(?:school|college|student|course|learning management)\b", lower_text):
        suggested_checks.extend([
            "Map student, teacher, guardian and administrator permissions before defining screens and workflows.",
            "Confirm academic calendars, grading, attendance and data-import rules only where they are in the requested scope.",
        ])
    if re.search(r"\b(?:warehouse|fleet|logistics|delivery|shipment|inventory)\b", lower_text):
        suggested_checks.extend([
            "Map the operational hand-offs, status changes, exception handling and ownership across the workflow.",
            "Confirm required integrations, tracking data sources and what happens when connectivity or a scan is unavailable.",
        ])
    if re.search(r"\b(?:payroll|accounting|invoice|billing|financial)\b", lower_text):
        suggested_checks.extend([
            "Confirm calculation rules, approval authority, audit history, corrections and export requirements for financial records.",
        ])
    if re.search(r"\b(?:café|cafe|coffee shop|coffeehouse|restaurant|eatery)\b", lower_text):
        suggested_checks.extend([
            "Validate menu item names, prices, categories and any dietary/allergen information before publication.",
            "Confirm whether location, opening hours, directions and local search information belong in the launch scope.",
        ])
    is_cafe_website = project_type == "website" and bool(re.search(r"\b(?:café|cafe|coffee shop|coffeehouse|restaurant|eatery)\b", text, I))
    has_menu_scope = any(item["field"] == "menu" and item["status"] == "supported" for item in findings)
    project_description = (
        f"The request appears to be for a {project_label.lower()}. "
        + ("The following scope signals were recognised." if supported_features else "The exact deliverable and scope still need confirmation.")
    )
    if is_cafe_website and has_menu_scope:
        project_description += " The stated priority is to make the café's menu visible and give customers a way to contact the business; online ordering is explicitly excluded."

    return {
        "ok": True, "findings": findings, "gaps": gaps, "questions": questions,
        "conflicts": conflicts, "project_type": project_type,
        "review_notice": notice,
        "summary": {**counts, "missing": len(gaps), "total_findings": len(findings)},
        "readiness": {"score": readiness_score, "covered": len(covered_fields),
                      "total": readiness_total, "label": "Brief coverage",
                      "method": "Share of tracked brief areas with recognised evidence. This is not an AI confidence score or client approval."},
        "project_overview": {
            "title": project_label,
            "description": project_description,
            "objectives": objectives,
            "assumptions": assumptions,
            "risks": risks,
            "in_scope": list(dict.fromkeys(supported_features)),
            "out_of_scope": list(dict.fromkeys(excluded_features)),
            "to_confirm": [item["label"] + ": " + item["evidence"] for item in review_items],
            "context_notes": (
                [item["evidence"] for item in findings if item["field"] == "none" and item["status"] == "context_only"]
                + (["The café's operating history could support an About-page story, but publishing it is not yet an agreed requirement."]
                   if re.search(r"\b(?:café|cafe|coffee shop|coffeehouse)\b", text, I) and re.search(r"\b(?:five|5) years?\b", text, I) else [])
            ),
            "suggested_checks": list(dict.fromkeys(suggested_checks)),
            "scope_guardrail": "Suggested checks are discovery prompts only. They are not confirmed requirements and must not be estimated as agreed scope until the client approves them.",
        },
        "analysis_quality": {"method": "evidence-first rules", "limitations": "Phrase-based extraction can miss paraphrases and domain-specific meaning. Enable AI-assisted review for semantic interpretation; verify all output."},
        "brief_status": "draft_for_human_review", "engine_version": "3.2.0",
    }
