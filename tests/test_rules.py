"""Regression and adversarial tests for the BriefReady analysis engine."""
from rules import analyse, clauses


def by_field(result, field):
    return [item for item in result["findings"] if item["field"] == field]


def test_clause_offsets_refer_to_original_text():
    source = "Build a website with booking, but exclude online payments."
    parts = list(clauses(source))
    assert [source[start:end] for _, start, end in parts] == [part for part, _, _ in parts]
    assert len(parts) == 2


def test_negation_does_not_leak_across_and():
    result = analyse("Build a website with no online payments and online ordering.")
    assert by_field(result, "payments")[0]["status"] == "excluded"
    assert by_field(result, "ordering")[0]["status"] == "supported"


def test_explicit_no_feature_is_excluded():
    result = analyse("Build a website. No contact form is required.")
    assert by_field(result, "contact_form")[0]["status"] == "excluded"


def test_negation_without_phrase_is_excluded():
    result = analyse("Build a website without online booking.")
    assert by_field(result, "booking")[0]["status"] == "excluded"


def test_hedge_is_scoped_to_feature():
    result = analyse("Build a website with online booking and maybe a gallery.")
    assert by_field(result, "booking")[0]["status"] == "supported"
    assert by_field(result, "gallery")[0]["status"] == "needs_review"


def test_hedge_does_not_leak_between_sentences():
    result = analyse("Maybe add a gallery later. The contact form is required.")
    assert by_field(result, "gallery")[0]["status"] == "needs_review"
    assert by_field(result, "contact_form")[0]["status"] == "supported"


def test_contrast_scope_keeps_second_clause_confirmed():
    result = analyse("We might want online booking, but the gallery is required.")
    assert by_field(result, "booking")[0]["status"] == "needs_review"
    assert by_field(result, "gallery")[0]["status"] == "supported"


def test_conflict_is_flagged_without_choosing_side():
    result = analyse("Build a website with online booking, but do not include online booking.")
    assert len(result["conflicts"]) == 1
    assert all(item["status"] == "needs_review" for item in by_field(result, "booking"))
    assert all(item["polarity"] == "conflict" for item in by_field(result, "booking"))


def test_booking_consultant_is_not_feature():
    result = analyse("Build a website with a booking consultant; no booking feature is needed.")
    booking = by_field(result, "booking")
    assert len(booking) == 1
    assert booking[0]["status"] == "excluded"
    assert "consultant" not in booking[0]["evidence"].lower()


def test_mobile_app_target_wins_over_website_context():
    result = analyse("Build a mobile app for our website.")
    assert result["project_type"] == "mobile_app"
    assert "pages" not in {gap["field"] for gap in result["gaps"]}


def test_website_target_is_detected():
    assert analyse("Please develop a website with a menu.")["project_type"] == "website"


def test_ecommerce_target_is_detected():
    assert analyse("Build an online store for our products.")["project_type"] == "ecommerce"


def test_ambiguous_project_types_are_not_guessed():
    result = analyse("Build a mobile app and a desktop app.")
    assert result["project_type"] == "unknown"


def test_unknown_project_type_is_not_guessed():
    assert analyse("Create something for our business.")["project_type"] == "unknown"


def test_performance_vagueness_is_flagged():
    result = analyse("We need a fast website. It should load in under two seconds.")
    assert by_field(result, "performance")[0]["status"] == "needs_review"


def test_explicit_deadline_is_extracted():
    result = analyse("Deliver the website by 15 January.")
    assert by_field(result, "deadline")
    item = by_field(result, "deadline")[0]
    assert item["status"] == "supported"


def test_iso_deadline_is_extracted():
    assert by_field(analyse("The deadline is 2027-02-15."), "deadline")


def test_budget_with_currency_is_extracted():
    assert by_field(analyse("Our budget is ₹50,000."), "budget")


def test_acceptance_criteria_is_extracted():
    assert by_field(analyse("The project is complete when checkout works."), "acceptance")


def test_content_owner_is_extracted():
    assert by_field(analyse("We will provide the text and images."), "content_owner")


def test_confidence_and_rationale_are_present():
    item = by_field(analyse("Build a website with a gallery."), "gallery")[0]
    assert 0 <= item["confidence"] <= 1
    assert item["rationale"]
    assert item["id"].startswith("F-")


def test_evidence_offsets_match_original_input_exactly():
    source = "Please build a website with online booking and live chat."
    result = analyse(source)
    for item in result["findings"]:
        assert source[item["source_start"]:item["source_end"]] == item["evidence"]


def test_questions_link_to_unclear_findings():
    result = analyse("Maybe add a gallery to the website.")
    question = next(q for q in result["questions"] if q["field"] == "gallery")
    assert by_field(result, "gallery")[0]["id"] in question["linked_finding_ids"]


def test_missing_fields_are_reported_even_without_known_features():
    result = analyse("We are a small accounting company.")
    assert {"features", "deadline", "acceptance"}.issubset({g["field"] for g in result["gaps"]})


def test_empty_request_is_safe_and_structured():
    result = analyse("   ")
    assert result["ok"] is True
    assert result["brief_status"] == "draft_for_human_review"
    assert result["summary"]["missing"] > 0


def test_unrecognised_text_is_preserved_as_other_wording():
    result = analyse("Our company was founded in 2018.")
    assert any(item["field"] == "none" for item in result["findings"])
    assert "manually" in result["review_notice"].lower()


def test_repeated_feature_mentions_keep_separate_evidence():
    result = analyse("Build a website with a gallery. Add a second gallery section.")
    items = by_field(result, "gallery")
    assert len(items) == 2
    assert items[0]["source_start"] != items[1]["source_start"]


def test_summary_counts_match_findings():
    result = analyse("Build a website with a gallery but no payments.")
    assert result["summary"]["total_findings"] == len(result["findings"])
    assert result["summary"]["supported"] + result["summary"]["needs_review"] + result["summary"]["excluded"] <= len(result["findings"])


def test_api_project_type_and_engine_version_are_returned():
    result = analyse("Develop an Android app.")
    assert result["project_type"] == "mobile_app"
    assert result["engine_version"] == "3.2.0"


def test_tentative_coordinated_features_remain_unclear():
    result = analyse("Maybe add a gallery and contact form.")
    assert by_field(result, "gallery")[0]["status"] == "needs_review"
    assert by_field(result, "contact_form")[0]["status"] == "needs_review"


def test_explicit_required_phrase_overrides_prior_hedge():
    result = analyse("Maybe add a gallery, but the contact form is required.")
    assert by_field(result, "gallery")[0]["status"] == "needs_review"
    assert by_field(result, "contact_form")[0]["status"] == "supported"


def test_llm_evidence_validator_rejects_fabricated_quotes():
    from llm_service import _validate_and_normalise

    source = "Build a website with online booking."
    payload = {
        "project_summary": "A booking website", "objectives": [],
        "requirements": [
            {"requirement": "Online booking", "category": "feature", "status": "explicit",
             "evidence": "online booking", "rationale": "Directly stated."},
            {"requirement": "Online payments", "category": "feature", "status": "explicit",
             "evidence": "secure online payments", "rationale": "Invented evidence."},
        ],
        "assumptions": [], "risks": [], "clarification_questions": [],
    }
    result = _validate_and_normalise(payload, source)
    assert len(result["requirements"]) == 1
    item = result["requirements"][0]
    assert source[item["source_start"]:item["source_end"]] == item["evidence"]
    assert item["review_required"] is True


def test_llm_validator_maps_tentative_and_excluded_statuses():
    from llm_service import _validate_and_normalise

    source = "Maybe add a gallery, but do not add payments."
    payload = {
        "project_summary": "", "objectives": [],
        "requirements": [
            {"requirement": "Gallery", "category": "feature", "status": "tentative",
             "evidence": "Maybe add a gallery", "rationale": "Tentative wording."},
            {"requirement": "Payments", "category": "feature", "status": "excluded",
             "evidence": "do not add payments", "rationale": "Explicit exclusion."},
        ],
        "assumptions": [], "risks": [], "clarification_questions": [],
    }
    result = _validate_and_normalise(payload, source)
    assert [item["status"] for item in result["requirements"]] == ["needs_review", "excluded"]


def test_readiness_is_transparent_coverage_not_confidence():
    result = analyse("Build a website with a menu.")
    readiness = result["readiness"]
    assert readiness["label"] == "Brief coverage"
    assert readiness["total"] == readiness["covered"] + result["summary"]["missing"]
    assert readiness["score"] == round(100 * readiness["covered"] / readiness["total"])
    assert "not an AI confidence" in readiness["method"]


def test_readiness_handles_empty_request():
    readiness = analyse(" ")["readiness"]
    assert readiness["score"] == 0
    assert readiness["covered"] == 0
    assert readiness["total"] > 0


def test_feature_evidence_counts_toward_feature_coverage():
    result = analyse("Build a website quickly. It should show our menu.")
    assert result["readiness"]["covered"] >= 2  # feature scope + vague deadline are recognised
    assert result["readiness"]["total"] == result["readiness"]["covered"] + result["summary"]["missing"]


def test_project_overview_is_grounded_in_extracted_evidence():
    result = analyse("Build a modern website quickly. Show our menu. Do not include online ordering.")
    overview = result["project_overview"]
    assert overview["title"] == "Website"
    assert any("Menu display" in item for item in overview["objectives"])
    assert any("Online ordering" in item for item in overview["objectives"])
    assert any("acceptance criteria" in item.lower() for item in overview["risks"])


def test_contextual_discovery_questions_are_prioritised_and_capped():
    result = analyse("Build a modern website for a café. Show the menu but exclude online ordering.")
    fields = {question["field"] for question in result["questions"]}
    assert "audience" in fields
    assert "responsive" in fields
    assert "acceptance" in fields
    assert len(result["questions"]) <= 10


def test_project_overview_separates_scope_and_context():
    result = analyse("The café opened in 2020. Build a website with a menu, but no online ordering.")
    overview = result["project_overview"]
    assert overview["in_scope"] == ["Menu display"]
    assert overview["out_of_scope"] == ["Online ordering"]
    assert overview["context_notes"] == ["The café opened in 2020"]


def test_ai_evidence_validator_maps_repeated_quotes_to_distinct_spans():
    from llm_service import _validate_and_normalise

    source = "add a gallery. Later, add a gallery to the homepage."
    payload = {
        "project_summary": "Gallery website", "objectives": [],
        "requirements": [
            {"requirement": "Gallery section", "category": "feature", "status": "explicit",
             "evidence": "add a gallery", "rationale": "First request."},
            {"requirement": "Homepage gallery", "category": "feature", "status": "explicit",
             "evidence": "add a gallery", "rationale": "Repeated request."},
        ],
        "assumptions": [], "risks": [], "clarification_questions": [],
    }
    result = _validate_and_normalise(payload, source)
    assert len(result["requirements"]) == 2
    spans = [(item["source_start"], item["source_end"]) for item in result["requirements"]]
    assert spans[0] != spans[1]
    assert all(source[start:end] == "add a gallery" for start, end in spans)


def test_cafe_website_questions_use_request_context():
    source = (
        "The café has been operating for five years. Build a modern website for my café quickly. "
        "It should show our menu and let customers contact us. Do not include online ordering."
    )
    result = analyse(source)
    questions = {item["field"]: item for item in result["questions"]}
    assert "café" in questions["contact_method"]["text"].lower()
    assert "menu names" in questions["content_owner"]["text"].lower()
    assert "hard launch date" in questions["deadline"]["text"].lower()
    assert "modern" in questions["style"]["text"].lower()
    assert "online ordering" in questions["features"]["text"].lower() if "features" in questions else True
    assert result["project_overview"]["suggested_checks"]
    assert "not confirmed requirements" in result["project_overview"]["scope_guardrail"]


def test_hospital_management_request_extracts_workflows_roles_security_and_exclusions():
    source = (
        "We run a small private hospital with 40 beds and want to develop a hospital management system. "
        "The system should allow patients to book appointments online, doctors to manage their schedules, "
        "and receptionists to register patients and maintain their records. We also need a way to manage "
        "room availability and generate bills for patients. The system should have separate access for "
        "administrators, doctors, receptionists and patients. Patient information must remain secure, "
        "and only authorised staff should be able to access medical records. We would prefer a simple, "
        "modern interface that works on computers and mobile phones. We want the first version ready "
        "within three months. Our budget is around ₹5 lakh. We already have a basic patient database "
        "in Excel, but we're unsure whether it can be migrated. We do not need pharmacy inventory "
        "management or ambulance tracking in the first version."
    )
    result = analyse(source)
    assert result["project_type"] == "healthcare_software"
    assert {"appointment_booking", "staff_scheduling", "patient_registration", "bed_room_management", "billing", "role_access", "security"}.issubset({f["field"] for f in result["findings"]})
    assert by_field(result, "budget")
    assert "₹5 lakh" in by_field(result, "budget")[0]["evidence"]
    assert "within three months" in by_field(result, "deadline")[0]["evidence"]
    assert by_field(result, "data_migration")[0]["status"] == "needs_review"
    assert {f["field"] for f in result["findings"] if f["status"] == "excluded"} >= {"inventory", "ambulance_tracking"}
    assert "Ambulance tracking" not in result["project_overview"]["in_scope"]
    assert "Ambulance tracking" in result["project_overview"]["out_of_scope"]
    assert any("role" in q["text"].lower() for q in result["questions"])
    assert any("excel" in q["text"].lower() for q in result["questions"])


def test_domain_specific_project_types_take_precedence_over_generic_system_word():
    assert analyse("Develop a hospital management system for a clinic.")["project_type"] == "healthcare_software"
    assert analyse("Build a learning management system for a college.")["project_type"] == "education_software"


def test_exclusion_scope_carries_across_or_list():
    result = analyse("We do not need pharmacy inventory management or ambulance tracking.")
    assert by_field(result, "inventory")[0]["status"] == "excluded"
    assert by_field(result, "ambulance_tracking")[0]["status"] == "excluded"


def test_currency_budget_keeps_indian_lakh_unit():
    item = by_field(analyse("Our budget is around ₹5 lakh."), "budget")[0]
    assert "₹5 lakh" in item["evidence"]


def test_relative_delivery_window_is_recognised():
    item = by_field(analyse("The first release should be ready within three months."), "deadline")[0]
    assert item["status"] == "supported"


def test_generic_action_object_fallback_extracts_unlisted_business_workflows():
    result = analyse("We need a CRM system for sales teams. It should track leads and send reminders.")
    workflows = [item["evidence"] for item in result["findings"] if item["field"] == "workflow"]
    assert "track leads" in workflows
    assert "send reminders" in workflows
    assert result["project_type"] == "crm_software"


def test_explicit_suffix_exclusion_is_respected():
    result = analyse("Build a website, but online ordering is explicitly excluded.")
    assert by_field(result, "ordering")[0]["status"] == "excluded"


def test_event_request_is_not_forced_into_website_categories():
    result = analyse("Organise a three-day community music festival for 500 people with food vendors and ticketing.")
    assert result["project_type"] == "event_project"
    assert any(item["field"] == "workflow" and item["status"] == "supported" for item in result["findings"])
