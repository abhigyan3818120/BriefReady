"""API contract and validation tests."""
import pytest
from app import app


@pytest.fixture()
def client():
    app.config.update(TESTING=True)
    with app.test_client() as test_client:
        yield test_client


def test_analyse_accepts_valid_json(client):
    response = client.post("/api/analyse", json={"request_text": "Build a website with online booking."})
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["ok"] is True
    assert payload["findings"]
    assert payload["engine_version"] == "2.0.0"
    assert payload["request_id"]


def test_health_endpoint(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.get_json()["service"] == "briefready"


def test_analyse_rejects_non_json(client):
    response = client.post("/api/analyse", data="request")
    assert response.status_code == 415
    assert response.get_json()["error"] == "UNSUPPORTED_MEDIA_TYPE"


@pytest.mark.parametrize("payload", [None, [], "text", {"request_text": ""}, {"request_text": 123}])
def test_analyse_rejects_invalid_payloads(client, payload):
    response = client.post("/api/analyse", json=payload)
    assert response.status_code == 400
    assert response.get_json()["ok"] is False


def test_analyse_rejects_oversized_text(client):
    response = client.post("/api/analyse", json={"request_text": "x" * 5001})
    assert response.status_code == 413
    assert response.get_json()["error"] == "REQUEST_TOO_LARGE"


def test_wrong_method_on_api_returns_json(client):
    response = client.get("/api/analyse")
    assert response.status_code == 405
    assert response.get_json()["error"] == "METHOD_NOT_ALLOWED"


def test_response_security_headers(client):
    response = client.get("/api/health")
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["Cache-Control"] == "no-store"


def test_llm_is_opt_in_and_rules_remain_default(client):
    response = client.post("/api/analyse", json={"request_text": "Build a website."})
    payload = response.get_json()
    assert response.status_code == 200
    assert payload["analysis_mode"] == "rules"
    assert payload["llm_status"] == "not_requested"
    assert payload["llm_analysis"] is None


def test_llm_option_must_be_boolean(client):
    response = client.post("/api/analyse", json={"request_text": "Build a website.", "use_llm": "yes"})
    assert response.status_code == 400
    assert response.get_json()["error"] == "INVALID_LLM_OPTION"


def test_llm_not_configured_falls_back_to_rules(client, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    response = client.post("/api/analyse", json={"request_text": "Build a website.", "use_llm": True})
    payload = response.get_json()
    assert response.status_code == 200
    assert payload["analysis_mode"] == "rules"
    assert payload["llm_status"] == "not_configured"
    assert payload["findings"]


def test_request_id_header_matches_payload(client):
    response = client.post("/api/analyse", json={"request_text": "Build a website."})
    assert response.status_code == 200
    assert response.headers["X-Request-ID"] == response.get_json()["request_id"]


def test_additional_security_headers(client):
    response = client.get("/api/health")
    assert response.headers["X-Frame-Options"] == "DENY"
    assert response.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"
    assert response.headers["Permissions-Policy"] == "camera=(), microphone=(), geolocation=()"


def test_health_does_not_expose_api_key(client):
    response = client.get("/api/health")
    payload = response.get_json()
    assert payload["status"] == "healthy"
    assert "OPENAI_API_KEY" not in response.get_data(as_text=True)


def test_public_landing_page_analysis_works_without_login(client):
    page = client.get("/")
    assert page.status_code == 200
    assert 'name="briefready-authenticated" content="false"' in page.get_data(as_text=True)

    response = client.post(
        "/api/analyse",
        json={"request_text": "Build a modern website for my café. Show our menu and let customers contact us. Do not include online ordering."},
    )
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["findings"]
    assert payload["readiness"]["total"] > 0
    assert any(item["field"] == "menu" for item in payload["findings"])
    assert any(item["field"] == "ordering" and item["status"] == "excluded" for item in payload["findings"])


def test_workspace_analysis_requires_login_but_public_analysis_does_not(client):
    protected = client.post("/api/workspace/analyse", json={"request_text": "Build a website."})
    assert protected.status_code in (301, 302)
    assert "/login" in protected.headers["Location"]

    public = client.post("/api/analyse", json={"request_text": "Build a website."})
    assert public.status_code == 200
    assert public.is_json
