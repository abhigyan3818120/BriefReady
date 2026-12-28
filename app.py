from flask import Flask, jsonify, render_template, request
from werkzeug.exceptions import HTTPException

from rules import analyse

MAX_CHARS = 5000
app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 32 * 1024

def error(status, code, message):
    return jsonify(ok=False, error=code, message=message), status

@app.get("/")
def home():
    return render_template("index.html", max_chars=MAX_CHARS)

@app.post("/api/analyse")
def api_analyse():
    if not request.is_json:
        return error(400, "INVALID_JSON", "Send a JSON request.")
    data = request.get_json(silent=True)
    if data is None:
        return error(400, "INVALID_JSON", "The JSON could not be read.")
    if not isinstance(data, dict):
        return error(400, "INVALID_REQUEST", "Send a JSON object.")
    text = data.get("request_text")
    if not isinstance(text, str) or not text.strip():
        return error(400, "INVALID_REQUEST", "Paste a client request first.")
    if len(text) > MAX_CHARS:
        return error(413, "REQUEST_TOO_LARGE", f"Keep the request under {MAX_CHARS} characters.")
    return jsonify(analyse(text))

@app.errorhandler(Exception)
def on_error(e):
    if isinstance(e, HTTPException):
        if e.code == 413:
            return error(413, "REQUEST_TOO_LARGE", "The request is too large.")
        return e
    return error(500, "INTERNAL_ERROR", "Something went wrong. Try again.")

if __name__ == "__main__":
    app.run(debug=False)
