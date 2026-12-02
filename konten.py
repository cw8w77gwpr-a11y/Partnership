"""Konten: Einrichtung, Anmelden, Abmelden, Profil und Passwort ändern."""
import secrets
import sqlite3
import uuid
from datetime import datetime, timedelta, timezone
from functools import wraps

from flask import Blueprint, abort, g, jsonify, request, session
from werkzeug.security import check_password_hash, generate_password_hash

from datenbank import verbindung

bp = Blueprint("konten", __name__, url_prefix="/api")

MAX_FEHLVERSUCHE = 5
SPERRZEIT = timedelta(minutes=15)
MIN_PASSWORT_LAENGE = 12
MAX_NAME_LAENGE = 50
MAX_EMOJI_LAENGE = 16
_VERGLEICHS_HASH = generate_password_hash(secrets.token_hex(16))


def jetzt():
    return datetime.now(timezone.utc)


def zeit_text(zeitpunkt):
    return zeitpunkt.isoformat(timespec="seconds")


def passwort_pruefen(passwort):
    if len(passwort) < MIN_PASSWORT_LAENGE:
        return f"Das Passwort muss mindestens {MIN_PASSWORT_LAENGE} Zeichen haben."
    if len(passwort) > 200:
        return "Das Passwort ist zu lang."
    return None


def name_pruefen(name):
    if not name:
        return "Der Benutzername darf nicht leer sein."
    if len(name) > MAX_NAME_LAENGE:
        return f"Der Benutzername darf höchstens {MAX_NAME_LAENGE} Zeichen haben."
    return None


def emoji_pruefen(emoji):
    if not emoji or len(emoji) > MAX_EMOJI_LAENGE or any(ord(z) < 128 or z.isspace() for z in emoji):
        return "Bitte ein Emoji auswählen."
    return None


def konto_als_json(konto):
    return {
        "benutzername": konto["benutzername"],
        "emoji": konto["emoji"],
        "rolle": konto["rolle"],
    }


def json_daten():
    daten = request.get_json(silent=True)
    if not isinstance(daten, dict):
        abort(400)
    return daten


def fehler(text, status):
    return jsonify(fehler=text), status
@bp.before_request
def nur_json_von_eigener_seite():
    if request.method == "POST":
        if not request.is_json:
            abort(415)
        herkunft = request.headers.get("Origin")
        if herkunft and herkunft != request.host_url.rstrip("/"):
            abort(403)


def aktuelles_konto(v):
    konto_id = session.get("konto_id")
    if not konto_id:
        return None
    konto = v.execute("SELECT * FROM konten WHERE id = ?", (konto_id,)).fetchone()
    if konto is None or konto["sitzungs_version"] != session.get("sitzungs_version"):
        session.clear()
        return None
    return konto


def nur_besitzerin(funktion):
    """Für spätere Adressen, an denen der Partner nicht schreiben darf."""
    @wraps(funktion)
    def pruefen(*args, **kwargs):
        with verbindung() as v:
            konto = aktuelles_konto(v)
        if konto is None:
            return fehler("Nicht angemeldet.", 401)
        if konto["rolle"] != "besitzerin":
            return fehler("Dafür hat dein Konto keine Berechtigung.", 403)
        g.konto = konto
        return funktion(*args, **kwargs)
    return pruefen
@bp.get("/einrichtung")
def einrichtung_status():
    with verbindung() as v:
        anzahl = v.execute("SELECT COUNT(*) FROM konten").fetchone()[0]
    return jsonify(noetig=(anzahl == 0))


@bp.post("/einrichtung")
def einrichtung():
    daten = json_daten()
    neue_konten = []
    for rolle in ("besitzerin", "partner"):
        eintrag = daten.get(rolle)
        if not isinstance(eintrag, dict):
            abort(400)
        benutzername = str(eintrag.get("benutzername", "")).strip()
        emoji = str(eintrag.get("emoji", "")).strip()
        passwort = str(eintrag.get("passwort", ""))
        meldung = name_pruefen(benutzername) or emoji_pruefen(emoji) or passwort_pruefen(passwort)
        if meldung:
            bezeichnung = "Hauptkonto" if rolle == "besitzerin" else "Partnerkonto"
            return fehler(f"{bezeichnung}: {meldung}", 400)
        neue_konten.append((rolle, benutzername, emoji, passwort))
    if neue_konten[0][1].lower() == neue_konten[1][1].lower():
        return fehler("Die beiden Benutzernamen müssen verschieden sein.", 400)
    zeit = zeit_text(jetzt())
    with verbindung() as v:
        v.execute("BEGIN IMMEDIATE")
        if v.execute("SELECT COUNT(*) FROM konten").fetchone()[0] > 0:
            return fehler("Partnership ist schon eingerichtet.", 409)
        for rolle, benutzername, emoji, passwort in neue_konten:
            v.execute(
                "INSERT INTO konten (id, benutzername, emoji, rolle, passwort_hash, erstellt_am, geaendert_am)"
                " VALUES (?, ?, ?, ?, ?, ?, ?)",
                (str(uuid.uuid4()), benutzername, emoji, rolle,
                 generate_password_hash(passwort), zeit, zeit),
            )
    return jsonify(ok=True)
@bp.post("/anmelden")
def anmelden():
    daten = json_daten()
    benutzername = str(daten.get("benutzername", "")).strip()
    passwort = str(daten.get("passwort", ""))
    with verbindung() as v:
        konto = v.execute(
            "SELECT * FROM konten WHERE benutzername = ?", (benutzername,)
        ).fetchone()
        if konto is None:
            check_password_hash(_VERGLEICHS_HASH, passwort)
            return fehler("Benutzername oder Passwort falsch.", 401)
        if konto["gesperrt_bis"] and datetime.fromisoformat(konto["gesperrt_bis"]) > jetzt():
            return fehler("Zu viele Fehlversuche. Bitte in 15 Minuten erneut versuchen.", 429)
        if not check_password_hash(konto["passwort_hash"], passwort):
            fehlversuche = konto["fehlversuche"] + 1
            gesperrt_bis = None
            if fehlversuche >= MAX_FEHLVERSUCHE:
                gesperrt_bis = zeit_text(jetzt() + SPERRZEIT)
                fehlversuche = 0
            v.execute(
                "UPDATE konten SET fehlversuche = ?, gesperrt_bis = ? WHERE id = ?",
                (fehlversuche, gesperrt_bis, konto["id"]),
            )
            return fehler("Benutzername oder Passwort falsch.", 401)
        v.execute(
            "UPDATE konten SET fehlversuche = 0, gesperrt_bis = NULL WHERE id = ?",
            (konto["id"],),
        )
    session.clear()
    session.permanent = True
    session["konto_id"] = konto["id"]
    session["sitzungs_version"] = konto["sitzungs_version"]
    return jsonify(konto=konto_als_json(konto))


@bp.post("/abmelden")
def abmelden():
    session.clear()
    return jsonify(ok=True)


@bp.get("/ich")
def ich():
    with verbindung() as v:
        konto = aktuelles_konto(v)
    if konto is None:
        return fehler("Nicht angemeldet.", 401)
    return jsonify(konto=konto_als_json(konto))

@bp.post("/konto/emoji")
def emoji_aendern():
    daten = json_daten()
    emoji = str(daten.get("emoji", "")).strip()
    meldung = emoji_pruefen(emoji)
    if meldung:
        return fehler(meldung, 400)
    with verbindung() as v:
        konto = aktuelles_konto(v)
        if konto is None:
            return fehler("Nicht angemeldet.", 401)
        v.execute(
            "UPDATE konten SET emoji = ?, geaendert_am = ? WHERE id = ?",
            (emoji, zeit_text(jetzt()), konto["id"]),
        )
        konto = v.execute("SELECT * FROM konten WHERE id = ?", (konto["id"],)).fetchone()
    return jsonify(konto=konto_als_json(konto))


@bp.post("/konto/benutzername")
def benutzername_aendern():
    daten = json_daten()
    benutzername = str(daten.get("benutzername", "")).strip()
    passwort = str(daten.get("aktuelles_passwort", ""))
    meldung = name_pruefen(benutzername)
    if meldung:
        return fehler(meldung, 400)
    with verbindung() as v:
        konto = aktuelles_konto(v)
        if konto is None:
            return fehler("Nicht angemeldet.", 401)
        if not check_password_hash(konto["passwort_hash"], passwort):
            return fehler("Das aktuelle Passwort ist falsch.", 403)
        try:
            v.execute(
                "UPDATE konten SET benutzername = ?, geaendert_am = ? WHERE id = ?",
                (benutzername, zeit_text(jetzt()), konto["id"]),
            )
        except sqlite3.IntegrityError:
            return fehler("Dieser Benutzername ist schon vergeben.", 409)
        konto = v.execute("SELECT * FROM konten WHERE id = ?", (konto["id"],)).fetchone()
    return jsonify(konto=konto_als_json(konto))


@bp.post("/konto/passwort")
def passwort_aendern():
    daten = json_daten()
    altes_passwort = str(daten.get("aktuelles_passwort", ""))
    neues_passwort = str(daten.get("neues_passwort", ""))
    meldung = passwort_pruefen(neues_passwort)
    if meldung:
        return fehler(meldung, 400)
    with verbindung() as v:
        konto = aktuelles_konto(v)
        if konto is None:
            return fehler("Nicht angemeldet.", 401)
        if not check_password_hash(konto["passwort_hash"], altes_passwort):
            return fehler("Das aktuelle Passwort ist falsch.", 403)
        neue_version = konto["sitzungs_version"] + 1
        v.execute(
            "UPDATE konten SET passwort_hash = ?, sitzungs_version = ?, geaendert_am = ? WHERE id = ?",
            (generate_password_hash(neues_passwort), neue_version, zeit_text(jetzt()), konto["id"]),
        )
    session["sitzungs_version"] = neue_version
    return jsonify(ok=True)
