import os
from datetime import timedelta
from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory
from werkzeug.middleware.proxy_fix import ProxyFix

from datenbank import einrichten
from konten import bp as konten_bp
from perioden import bp as perioden_bp
from push import bp as push_bp
from meldungen import bp as meldungen_bp
from sicherung import bp as sicherung_bp
from fragen import bp as fragen_bp, pool_laden
from tageseintraege import bp as tageseintraege_bp
from meilensteine import bp as meilensteine_bp
from orte import bp as orte_bp
from mail import bp as mail_bp
from verschluesselung import schluessel_pruefen

GEHEIMER_SCHLUESSEL = Path(os.environ.get("PARTNERSHIP_SECRET", "/etc/partnership/secret_key"))

app = Flask(__name__, static_folder="static", static_url_path="/static")
app.config["SECRET_KEY"] = GEHEIMER_SCHLUESSEL.read_text().strip()
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = True
app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(days=30)
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1)

einrichten()
schluessel_pruefen()
pool_laden()
app.register_blueprint(konten_bp)
app.register_blueprint(perioden_bp)
app.register_blueprint(push_bp)
app.register_blueprint(meldungen_bp)
app.register_blueprint(sicherung_bp)
app.register_blueprint(fragen_bp)
app.register_blueprint(tageseintraege_bp)
app.register_blueprint(meilensteine_bp)
app.register_blueprint(orte_bp)
app.register_blueprint(mail_bp)

@app.after_request
def sicherheits_kopfzeilen(antwort):
    antwort.headers["Content-Security-Policy"] = "default-src 'self'"
    antwort.headers["X-Content-Type-Options"] = "nosniff"
    antwort.headers["Referrer-Policy"] = "no-referrer"
    antwort.headers["X-Frame-Options"] = "DENY"
    if request.path.startswith("/api/"):
        antwort.headers["Cache-Control"] = "no-store"
    return antwort


@app.route("/")
def startseite():
    return send_from_directory(app.static_folder, "index.html")

@app.route("/sw.js")
def service_worker():
    antwort = send_from_directory(app.static_folder, "sw.js")
    antwort.headers["Cache-Control"] = "no-cache"
    return antwort


@app.route("/manifest.webmanifest")
def manifest():
    return send_from_directory(app.static_folder, "manifest.webmanifest",
                               mimetype="application/manifest+json")

@app.route("/api/status")
def status():
    return jsonify(status="ok")
