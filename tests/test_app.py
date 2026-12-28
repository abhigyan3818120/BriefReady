import pytest
from app import app
from rules import analyse

def statuses(text, field):
    return [f["status"] for f in analyse(text)["findings"] if f["field"] == field]

@pytest.mark.parametrize("text,field,expected", [
    ("Show the menu.", "menu", "supported"),
    ("Make it modern.", "style", "needs_review"),
    ("Do not include login.", "login", "excluded"),
    ("Do not forget to include the menu.", "menu", "needs_review"),
    ("Maybe add a gallery.", "gallery", "needs_review"),
    ("People should see what we serve.", "none", "not_recognised"),
    ("The café opened five years ago.", "none", "context_only"),
])
def test_classification(text, field, expected):
    assert statuses(text, field) == [expected]

def test_quotes_are_exact_and_gap_is_reported():
    text = "Build a modern website for my café quickly. It should show our menu and let customers contact us."
    result = analyse(text)
    assert all(f["evidence"] in text for f in result["findings"])
    assert [g["field"] for g in result["gaps"]] == ["pages", "content_owner", "acceptance"]

@pytest.mark.parametrize("body,code", [("{bad", 400), ('{"request_text":"  "}', 400),
                                       ('{"request_text":"%s"}' % ("a" * 6000), 413)])
def test_invalid_input(body, code):
    r = app.test_client().post("/api/analyse", data=body, content_type="application/json")
    assert r.status_code == code

def test_problem_statement_example():
    result = analyse("Build a modern website quickly.")
    assert {g["field"] for g in result["gaps"]} == {"pages", "features", "content_owner", "deadline", "acceptance"} - {"deadline"}
    assert {"style", "deadline"} <= {f["field"] for f in result["findings"] if f["status"] == "needs_review"}
