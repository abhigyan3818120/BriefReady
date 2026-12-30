"""Flask entry point for BriefReady's evidence-first analysis API."""
from __future__ import annotations

import hmac
import logging
import os
import re
import secrets
from datetime import datetime, timezone
from uuid import uuid4

from flask import (
    Flask,
    Response,
    flash,
    g,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from jinja2 import TemplateNotFound
from werkzeug.exceptions import HTTPException
from werkzeug.security import check_password_hash, generate_password_hash

import db as database

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from rules import analyse
from llm_service import analyse_with_openai, is_configured

MAX_CHARS = 5000
MAX_CONTENT_BYTES = 32 * 1024
API_VERSION = "3.0.0"

app = Flask(__name__)
app.config.update(
    MAX_CONTENT_LENGTH=MAX_CONTENT_BYTES,
    JSON_SORT_KEYS=False,
    PROPAGATE_EXCEPTIONS=False,
    SECRET_KEY=os.getenv("SECRET_KEY", "development-only-change-this-secret"),
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=(os.getenv("COOKIE_SECURE", "0") == "1" or os.getenv("APP_ENV", "development").lower() == "production"),
    PERMANENT_SESSION_LIFETIME=60 * 60 * 8,
)

if os.getenv("APP_ENV", "development").lower() == "production" and not os.getenv("SECRET_KEY"):
    raise RuntimeError("SECRET_KEY must be configured in production.")

database.init_db()
logger = logging.getLogger("briefready")

# A shared Redis-compatible store is recommended for multi-worker deployments.
# The in-memory default is suitable only for local development/single-process use.
try:
    from flask_limiter import Limiter
    from flask_limiter.util import get_remote_address

    limiter = Limiter(
        key_func=get_remote_address,
        app=app,
        default_limits=[os.getenv("GLOBAL_RATE_LIMIT", "120 per hour")],
        storage_uri=os.getenv("RATELIMIT_STORAGE_URI", "memory://"),
        headers_enabled=True,
    )
except ImportError as exc:  # pragma: no cover - dependency installation is deployment-specific.
    raise RuntimeError(
        "Flask-Limiter is required. Install dependencies from requirements.txt."
    ) from exc


@app.before_request
def assign_request_id():
    g.request_id = uuid4().hex[:12]
    g.current_user = database.get_user_by_id(session["user_id"]) if session.get("user_id") else None
    if request.method == "POST":
        if request.path.startswith("/api/workspace/"):
            supplied = request.headers.get("X-CSRF-Token", "")
        elif request.path.startswith("/api/"):
            supplied = None  # Public stateless API; browser workspace endpoints are protected below.
        else:
            supplied = request.form.get("csrf_token", "")
        if supplied is not None:
            expected = session.get("csrf_token", "")
            if not supplied or not expected or not hmac.compare_digest(supplied, expected):
                if request.path.startswith("/api/"):
                    return error(400, "CSRF_FAILED", "Refresh the page and try again.", g.request_id)
                return "Your session token expired. Refresh the page and try again.", 400


@app.context_processor
def inject_template_context():
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_urlsafe(32)
    return {"csrf_token": session["csrf_token"], "current_user": getattr(g, "current_user", None)}


def login_required(view):
    from functools import wraps

    @wraps(view)
    def wrapped(*args, **kwargs):
        if not getattr(g, "current_user", None):
            flash("Sign in to access your workspace.", "info")
            return redirect(url_for("login", next=request.path))
        return view(*args, **kwargs)
    return wrapped


def valid_email(value: str) -> bool:
    return bool(re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", value)) and len(value) <= 254



def error(status: int, code: str, message: str, request_id: str | None = None):
    response = {"ok": False, "error": code, "message": message}
    if request_id:
        response["request_id"] = request_id
    return jsonify(response), status


@app.after_request
def add_response_headers(response):
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Cache-Control", "no-store")
    response.headers.setdefault("X-API-Version", API_VERSION)
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    response.headers.setdefault("Content-Security-Policy", "default-src 'self'; style-src 'self' https://fonts.googleapis.com; font-src 'self' https://fonts.gstatic.com; script-src 'self'; img-src 'self' data:; base-uri 'self'; frame-ancestors 'none'; form-action 'self'")
    if getattr(g, "request_id", None):
        response.headers.setdefault("X-Request-ID", g.request_id)
    return response


@app.get("/")
def home():
    if getattr(g, "current_user", None):
        return redirect(url_for("dashboard"))
    try:
        return render_template("index.html", max_chars=MAX_CHARS, llm_available=is_configured())
    except TemplateNotFound:
        # Backend-only distributions remain runnable without overwriting a
        # separately maintained frontend template.
        return jsonify(ok=True, service="briefready", message="Backend is running. Use POST /api/analyse.",
                       api_version=API_VERSION)


@app.get("/register")
def register():
    if g.current_user:
        return redirect(url_for("dashboard"))
    return render_template("auth.html", heading="Make room for clarity", form_title="Create your workspace", form_subtitle="Start organising client requests with confidence.", mode="register", button_label="Create account")


@app.post("/register")
@limiter.limit("5 per hour")
def register_post():
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")
    if not valid_email(email) or len(password) < 10 or len(password) > 128:
        flash("Enter a valid email and a password between 10 and 128 characters.", "error")
        return redirect(url_for("register"))
    if request.form.get("consent") != "yes":
        flash("Please confirm the data-use notice to continue.", "error")
        return redirect(url_for("register"))
    try:
        user_id = database.create_user(email, generate_password_hash(password, method="scrypt"))
    except Exception as exc:
        # SQLite unique constraint; do not expose database details.
        if "UNIQUE" in str(exc).upper():
            flash("An account with that email already exists.", "error")
            return redirect(url_for("login"))
        logger.exception("Account creation failed; request_id=%s", g.request_id)
        flash("We could not create the account. Please try again.", "error")
        return redirect(url_for("register"))
    session.clear()
    session["user_id"] = user_id
    session["csrf_token"] = secrets.token_urlsafe(32)
    session.permanent = True
    return redirect(url_for("dashboard"))


@app.get("/login")
def login():
    if g.current_user:
        return redirect(url_for("dashboard"))
    return render_template("auth.html", heading="Welcome back", form_title="Sign in", form_subtitle="Pick up where your team left off.", mode="login", button_label="Sign in")


@app.post("/login")
@limiter.limit("10 per 15 minutes")
def login_post():
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")
    user = database.get_user_by_email(email) if valid_email(email) else None
    if not user or not check_password_hash(user["password_hash"], password):
        flash("Email or password was not recognised.", "error")
        return redirect(url_for("login"))
    session.clear()
    session["user_id"] = user["id"]
    session["csrf_token"] = secrets.token_urlsafe(32)
    session.permanent = True
    return redirect(url_for("dashboard"))


@app.post("/logout")
def logout():
    session.clear()
    flash("You have signed out.", "info")
    return redirect(url_for("home"))


@app.get("/workspace")
@login_required
def dashboard():
    return render_template("dashboard.html", briefs=database.list_briefs(g.current_user["id"]))


@app.post("/api/workspace/analyse")
@login_required
@limiter.limit("10 per minute")
def workspace_analyse():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return error(400, "INVALID_JSON", "Send a valid JSON object.", g.request_id)
    source = data.get("request_text")
    use_llm = data.get("use_llm", False)
    if not isinstance(source, str) or not source.strip() or len(source) > MAX_CHARS:
        return error(400, "INVALID_REQUEST", f"Enter a client request under {MAX_CHARS} characters.", g.request_id)
    if not isinstance(use_llm, bool):
        return error(400, "INVALID_LLM_OPTION", "use_llm must be a boolean.", g.request_id)
    result = analyse(source)
    result.update(analysis_mode="rules", llm_analysis=None, llm_status="not_requested", request_id=g.request_id)
    if use_llm:
        if not is_configured():
            result["llm_status"] = "not_configured"
        else:
            try:
                result["llm_analysis"] = analyse_with_openai(source)
                result["llm_status"] = "success"
                result["analysis_mode"] = "hybrid"
            except Exception:  # noqa: BLE001 - keep deterministic analysis available.
                logger.exception("Workspace LLM analysis failed; request_id=%s", g.request_id)
                result["llm_status"] = "unavailable_fallback"
    return jsonify(result)


@app.post("/api/workspace/briefs")
@login_required
def create_saved_brief():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return error(400, "INVALID_JSON", "Send a valid JSON object.", g.request_id)
    source, result = data.get("request_text"), data.get("analysis")
    if not isinstance(source, str) or not source.strip() or len(source) > MAX_CHARS or not isinstance(result, dict):
        return error(400, "INVALID_BRIEF", "A valid request and analysis are required.", g.request_id)
    title = str(data.get("title") or "Untitled brief").strip()[:120] or "Untitled brief"
    brief_id = database.save_brief(g.current_user["id"], title, source, result)
    return jsonify(ok=True, id=brief_id, url=url_for("view_brief", brief_id=brief_id)), 201


@app.get("/settings/export")
@login_required
def export_account_data():
    payload = database.export_user_data(g.current_user["id"])
    if payload is None:
        return "Account not found", 404
    import json
    filename = "briefready-account-export-" + datetime.now(timezone.utc).strftime("%Y%m%d") + ".json"
    return Response(json.dumps(payload, ensure_ascii=False, indent=2), mimetype="application/json",
                    headers={"Content-Disposition": f'attachment; filename="{filename}"'})


@app.post("/settings/delete-account")
@login_required
@limiter.limit("3 per hour")
def delete_account():
    password = request.form.get("password", "")
    user = database.get_user_by_email(g.current_user["email"])
    if not user or not check_password_hash(user["password_hash"], password):
        flash("Password confirmation failed. Your account was not deleted.", "error")
        return redirect(url_for("dashboard"))
    user_id = g.current_user["id"]
    if not database.delete_user(user_id):
        flash("We could not delete the account. Please try again.", "error")
        return redirect(url_for("dashboard"))
    session.clear()
    flash("Your account and saved briefs have been deleted from this application database.", "info")
    return redirect(url_for("home"))


@app.get("/briefs/<int:brief_id>")
@login_required
def view_brief(brief_id):
    brief = database.get_brief(g.current_user["id"], brief_id)
    if brief is None:
        return "Brief not found", 404
    return render_template("brief.html", brief=brief)


@app.post("/briefs/<int:brief_id>/delete")
@login_required
def delete_brief(brief_id):
    if not database.delete_brief(g.current_user["id"], brief_id):
        return "Brief not found", 404
    flash("Brief deleted.", "info")
    return redirect(url_for("dashboard"))


@app.get("/api/health")
def health():
    # Liveness only: never expose secrets, environment values or provider diagnostics.
    return jsonify(
        ok=True,
        service="briefready",
        status="healthy",
        api_version=API_VERSION,
        engine_version="2.2.0",
        llm_available=is_configured(),
    )


@app.post("/api/analyse")
@limiter.limit(os.getenv("ANALYSE_RATE_LIMIT", "10 per minute"), exempt_when=lambda: app.testing)
def api_analyse():
    request_id = g.request_id
    if not request.is_json:
        return error(415, "UNSUPPORTED_MEDIA_TYPE", "Send the request as JSON.", request_id)
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return error(400, "INVALID_JSON", "Send a valid JSON object.", request_id)
    text = data.get("request_text")
    if not isinstance(text, str) or not text.strip():
        return error(400, "INVALID_REQUEST", "Paste a client request first.", request_id)
    if len(text) > MAX_CHARS:
        return error(413, "REQUEST_TOO_LARGE", f"Keep the request under {MAX_CHARS} characters.", request_id)
    try:
        result = analyse(text)
        use_llm = data.get("use_llm", False)
        if not isinstance(use_llm, bool):
            return error(400, "INVALID_LLM_OPTION", "use_llm must be a boolean.", request_id)
        result["analysis_mode"] = "rules"
        result["llm_analysis"] = None
        result["llm_status"] = "not_requested"
        if use_llm:
            if not is_configured():
                result["llm_status"] = "not_configured"
            else:
                try:
                    result["llm_analysis"] = analyse_with_openai(text)
                    result["llm_status"] = "success"
                    result["analysis_mode"] = "hybrid"
                except Exception:  # noqa: BLE001 - optional provider must not break deterministic analysis.
                    logger.exception("Optional LLM analysis failed; request_id=%s", request_id)
                    result["llm_status"] = "unavailable_fallback"
        result["request_id"] = request_id
        return jsonify(result)
    except (TypeError, ValueError):
        # Input-related validation errors should be safe and explicit.
        logger.exception("Invalid analysis input; request_id=%s", request_id)
        return error(400, "INVALID_REQUEST", "The request could not be analysed.", request_id)
    except Exception:  # noqa: BLE001 - API boundary; details stay in server logs.
        logger.exception("Unexpected analysis failure; request_id=%s", request_id)
        return error(500, "INTERNAL_ERROR", "Something went wrong. Try again.", request_id)


@app.errorhandler(429)
def handle_rate_limit(exc):
    if request.path.startswith("/api/"):
        return error(
            429, "RATE_LIMITED", "Too many requests. Please wait and try again.",
            getattr(g, "request_id", None),
        )
    return exc


@app.errorhandler(HTTPException)
def handle_http_error(exc):
    if request.path.startswith("/api/"):
        if exc.code == 413:
            return error(
                413, "REQUEST_TOO_LARGE", "The request is too large.",
                getattr(g, "request_id", None),
            )
        if exc.code == 405:
            return error(
                405, "METHOD_NOT_ALLOWED", "This API endpoint does not support that method.",
                getattr(g, "request_id", None),
            )
        return error(
            exc.code or 500, "HTTP_ERROR", "The requested API resource could not be found.",
            getattr(g, "request_id", None),
        )
    return exc


if __name__ == "__main__":
    app.run(host=os.getenv("HOST", "127.0.0.1"), port=int(os.getenv("PORT", "5000")), debug=False)
