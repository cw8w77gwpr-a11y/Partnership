"""Mail-Benachrichtigungen (Teil 15a: Postfächer, Teil 15b: Regeln).

Beide Konten verwalten Postfächer und Regeln gemeinsam. Gespeichert wird in der Tabelle eintraege
(art 'postfach' und 'mailregel'), verschlüsselt mit dem Datenschlüssel, auch das App-Passwort.
Das Passwort geht nie zurück an den Browser. Das Nachschauen übernimmt mail_abholen.py (Timer).
"""
import base64
import imaplib
import json
import re
import secrets
import socket
import ssl
from urllib.parse import urlsplit

from flask import Blueprint, jsonify

from datenbank import DATENBANK_PFAD, verbindung
from konten import aktuelles_konto, fehler, jetzt, json_daten, nur_json_von_eigener_seite, zeit_text
from verschluesselung import entschluesseln, verschluesseln

bp = Blueprint("mail", __name__, url_prefix="/api/mail")
bp.before_request(nur_json_von_eigener_seite)

# Quellen: Apple https://support.apple.com/102525, Google https://knowledge.workspace.google.com
# (Set up Gmail with a third-party email client)
ANBIETER = {
    "gmail": {"name": "Gmail", "server": "imap.gmail.com", "port": 993},
    "icloud": {"name": "iCloud", "server": "imap.mail.me.com", "port": 993},
    "andere": {"name": "Anderer Anbieter", "server": "", "port": 993},
}
ZEITLIMIT = 8           # Sekunden, die auf den Mailserver gewartet wird (je Schritt)
MAX_TEXT = 200
STATUS_PFAD = DATENBANK_PFAD.parent / "mail_status.json"   # Teil 15b: schreibt mail_abholen.py


# ---------- IMAP ----------

def utf7_lesen(name):
    """IMAP-Ordnernamen (modified UTF-7, RFC 3501 Abschnitt 5.1.3) lesbar machen: "Pl&AOQ-ttform" -> "Plättform"."""
    def teil(treffer):
        inhalt = treffer.group(1)
        if inhalt == "":
            return "&"
        roh = base64.b64decode(inhalt.replace(",", "/") + "=" * (-len(inhalt) % 4))
        return roh.decode("utf-16-be")
    try:
        return re.sub(r"&([A-Za-z0-9+,]*)-", teil, name)
    except (ValueError, UnicodeDecodeError):
        return name


def imap_verbinden(p, zeitlimit=ZEITLIMIT):   # Teil 22: Zeitlimit wählbar
    """Meldet sich am Postfach an. Gibt die Verbindung zurück oder wirft ValueError mit verständlichem Text."""
    try:
        imap = imaplib.IMAP4_SSL(p["server"], p["port"], ssl_context=ssl.create_default_context(), timeout=zeitlimit)
    except socket.gaierror:
        raise ValueError(f"Den Server {p['server']} gibt es nicht. Bitte die Schreibweise prüfen.")
    except ssl.SSLError as e:
        raise ValueError(f"Keine sichere Verbindung zum Server möglich ({e.reason or e}).")
    except TimeoutError:
        raise ValueError(f"Der Server antwortet nicht (nach {zeitlimit} Sekunden).")
    except (OSError, imaplib.IMAP4.error) as e:
        raise ValueError(f"Keine Verbindung zum Server ({type(e).__name__}).")
    try:
        imap.login(p["benutzer"], p["passwort"])
    except imaplib.IMAP4.error:
        imap.shutdown()
        raise ValueError("Anmeldung fehlgeschlagen. Bitte Benutzername und App-Passwort prüfen.")
    except OSError as e:
        imap.shutdown()
        raise ValueError(f"Verbindung abgebrochen ({type(e).__name__}).")
    return imap


def ordner_lesen(imap):
    """Alle Ordner, in die man Mails verschieben kann: [{"name": wie auf dem Server, "anzeige": lesbar}]"""
    typ, zeilen = imap.list()
    if typ != "OK":
        raise ValueError("Der Server hat die Ordnerliste nicht geschickt.")
    ordner = []
    for zeile in zeilen:
        if not isinstance(zeile, bytes):
            continue                   # sehr seltene Sonderform (Name als Literal): auslassen
        treffer = re.match(rb'\((?P<flags>[^)]*)\) (?:"(?:[^"\\]|\\.)*"|NIL) (?P<name>.+)$', zeile)
        if not treffer:
            continue
        flags = treffer.group("flags").decode(errors="replace").lower()
        if "\\noselect" in flags or "\\nonexistent" in flags:
            continue                   # z. B. "[Gmail]": nur ein Oberordner, keine Mails darin
        name = treffer.group("name").decode(errors="replace")
        if name.startswith('"') and name.endswith('"'):
            name = re.sub(r'\\(.)', r'\1', name[1:-1])
        if name.upper() == "INBOX":
            continue                   # dorthin wird nie verschoben
        ordner.append({"name": name, "anzeige": utf7_lesen(name)})
    ordner.sort(key=lambda o: o["anzeige"].casefold())
    return ordner


def postfach_pruefen_und_ordner(p):
    """Anmelden, Ordner lesen, abmelden. Wirft ValueError bei Problemen."""
    imap = imap_verbinden(p)
    try:
        return ordner_lesen(imap)
    except (OSError, imaplib.IMAP4.error) as e:
        raise ValueError(f"Fehler beim Lesen der Ordner ({type(e).__name__}).")
    finally:
        try:
            imap.logout()
        except (OSError, imaplib.IMAP4.error):
            pass


# ---------- Speichern ----------

def postfaecher_lesen(v):
    """Alle Postfächer, mit Passwort (nur für den Server)."""
    liste = []
    for zeile in v.execute("SELECT id, inhalt FROM eintraege WHERE art = 'postfach' AND geloescht = 0"):
        p = entschluesseln(zeile["inhalt"])
        p["id"] = zeile["id"]
        liste.append(p)
    liste.sort(key=lambda p: p["benutzer"].casefold())
    return liste


def status_lesen():
    """Teil 15b: Ergebnis des letzten Nachschauens je Postfach (von mail_abholen.py)."""
    try:
        return json.loads(STATUS_PFAD.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def fuer_browser(v):
    status = status_lesen()
    return {
        "postfaecher": [{"id": p["id"], "anbieter": p["anbieter"], "server": p["server"], "port": p["port"],
                         "benutzer": p["benutzer"], "ordner": p["ordner"], "geprueft_am": p["geprueft_am"],
                         "status": status.get(p["id"])}
                        for p in postfaecher_lesen(v)],
        "anbieter": ANBIETER,
        "regeln": regeln_lesen(v),                                             # Teil 15b
        "konten": [{"id": k["id"], "name": k["benutzername"], "emoji": k["emoji"], "rolle": k["rolle"]}
                   for k in v.execute("SELECT id, benutzername, emoji, rolle FROM konten ORDER BY erstellt_am")],
    }


def postfach_speichern(v, pid, p, konto_id):
    v.execute(
        "INSERT INTO eintraege (id, art, inhalt, geaendert_am, geaendert_von, geloescht)"
        " VALUES (?, 'postfach', ?, ?, ?, 0)"
        " ON CONFLICT(id) DO UPDATE SET inhalt = excluded.inhalt,"
        " geaendert_am = excluded.geaendert_am, geaendert_von = excluded.geaendert_von",
        (pid, verschluesseln(p), zeit_text(jetzt()), konto_id),
    )


def postfach_daten_pruefen(daten, alt):
    """Gibt (postfach, None) oder (None, Fehlertext) zurück. Leeres Passwort beim Ändern = altes behalten."""
    anbieter = daten.get("anbieter")
    server = daten.get("server")
    port = daten.get("port")
    benutzer = daten.get("benutzer")
    passwort = daten.get("passwort", "")
    if anbieter not in ANBIETER:
        return None, "Bitte einen Anbieter wählen."
    if not isinstance(server, str) or not re.fullmatch(r"[A-Za-z0-9.-]{1,253}", server.strip()):
        return None, "Bitte einen gültigen Servernamen angeben, z. B. imap.gmail.com."
    if not isinstance(port, int) or not 1 <= port <= 65535:
        return None, "Bitte einen gültigen Port angeben (meist 993)."
    if not isinstance(benutzer, str) or not benutzer.strip() or len(benutzer.strip()) > MAX_TEXT:
        return None, "Bitte den Benutzernamen angeben (meist die Mailadresse)."
    if not isinstance(passwort, str) or len(passwort) > MAX_TEXT:
        return None, "Ungültiges Passwort."
    if not passwort:
        if alt is None:
            return None, "Bitte das App-Passwort angeben."
        passwort = alt["passwort"]
    return {"anbieter": anbieter, "server": server.strip().lower(), "port": port,
            "benutzer": benutzer.strip(), "passwort": passwort}, None


def konto_oder_none():
    with verbindung() as v:
        return aktuelles_konto(v)


def eintragen(pid, daten, alt, konto):
    """Prüft die Angaben, meldet sich zur Probe an und speichert mit der Ordnerliste."""
    p, text = postfach_daten_pruefen(daten, alt)
    if text:
        return fehler(text, 400)
    try:
        p["ordner"] = postfach_pruefen_und_ordner(p)
    except ValueError as e:
        return fehler(str(e), 400)
    p["geprueft_am"] = zeit_text(jetzt())
    with verbindung() as v:
        postfach_speichern(v, pid, p, konto["id"])
        return jsonify(fuer_browser(v))


def postfach_holen(v, pid):
    zeile = v.execute("SELECT inhalt FROM eintraege WHERE id = ? AND art = 'postfach' AND geloescht = 0",
                      (pid,)).fetchone()
    return entschluesseln(zeile["inhalt"]) if zeile else None


# ---------- Schnittstelle für die App ----------

@bp.get("")
def anzeigen():
    with verbindung() as v:
        if aktuelles_konto(v) is None:
            return fehler("Nicht angemeldet.", 401)
        return jsonify(fuer_browser(v))


@bp.post("/postfach")
def postfach_anlegen():
    konto = konto_oder_none()
    if konto is None:
        return fehler("Nicht angemeldet.", 401)
    return eintragen(secrets.token_hex(16), json_daten(), None, konto)


@bp.post("/postfach/<pid>")
def postfach_aendern(pid):
    konto = konto_oder_none()
    if konto is None:
        return fehler("Nicht angemeldet.", 401)
    with verbindung() as v:
        alt = postfach_holen(v, pid)
    if alt is None:
        return fehler("Dieses Postfach gibt es nicht mehr.", 404)
    return eintragen(pid, json_daten(), alt, konto)


@bp.post("/postfach/<pid>/ordner")
def ordner_neu_laden(pid):
    """Verbindung prüfen und die Ordnerliste neu holen (z. B. nach einem neuen Ordner im Postfach)."""
    konto = konto_oder_none()
    if konto is None:
        return fehler("Nicht angemeldet.", 401)
    with verbindung() as v:
        alt = postfach_holen(v, pid)
    if alt is None:
        return fehler("Dieses Postfach gibt es nicht mehr.", 404)
    return eintragen(pid, {**alt, "passwort": ""}, alt, konto)


@bp.post("/postfach/<pid>/loeschen")
def postfach_loeschen(pid):
    with verbindung() as v:
        if aktuelles_konto(v) is None:
            return fehler("Nicht angemeldet.", 401)
        v.execute("DELETE FROM eintraege WHERE id = ? AND art = 'postfach'", (pid,))
        for r in regeln_lesen(v):                     # Teil 15b: Regeln dieses Postfachs auch
            if r["postfach"] == pid:
                v.execute("DELETE FROM eintraege WHERE id = ? AND art = 'mailregel'", (r["id"],))
        return jsonify(fuer_browser(v))


# ---------- Teil 15b: Regeln ----------

ABSENDER = re.compile(r"[A-Za-z0-9._%+@-]{3,100}")     # Adresse oder Teil davon, z. B. "@plattform.de"
MAX_LISTE = 20


def regeln_lesen(v):
    liste = []
    for zeile in v.execute("SELECT id, inhalt FROM eintraege WHERE art = 'mailregel' AND geloescht = 0"):
        r = entschluesseln(zeile["inhalt"])
        r["id"] = zeile["id"]
        liste.append(r)
    liste.sort(key=lambda r: r["name"].casefold())
    return liste


def regel_daten_pruefen(v, daten):
    """Gibt (regel, None) oder (None, Fehlertext) zurück."""
    name = daten.get("name")
    postfach = daten.get("postfach")
    absender = daten.get("absender")
    zielordner = daten.get("zielordner")
    schlagwoerter = daten.get("schlagwoerter", [])
    text = daten.get("text", "")
    website = daten.get("website", "")
    empfaenger = daten.get("empfaenger")
    aktiv = daten.get("aktiv", True)
    if not isinstance(name, str) or not name.strip() or len(name.strip()) > 60:
        return None, "Der Name muss zwischen 1 und 60 Zeichen haben. Er steht als Überschrift in der Mitteilung."
    p = postfach_holen(v, postfach) if isinstance(postfach, str) else None
    if p is None:
        return None, "Bitte ein Postfach wählen."
    if not isinstance(absender, list) or not absender or len(absender) > MAX_LISTE:
        return None, f"Bitte 1 bis {MAX_LISTE} Absender angeben, einen pro Zeile."
    absender = [a.strip().lower() for a in absender if isinstance(a, str) and a.strip()]
    if not absender:
        return None, "Bitte mindestens einen Absender angeben."
    if not all(ABSENDER.fullmatch(a) and ("@" in a or "." in a) for a in absender):
        return None, "Ein Absender ist ungültig. Erlaubt sind Adressen wie info@plattform.de oder @plattform.de."
    if zielordner not in [o["name"] for o in p["ordner"]]:
        return None, "Bitte einen Zielordner aus der Liste wählen (sonst beim Postfach „Ordner neu laden“)."
    if not isinstance(schlagwoerter, list) or len(schlagwoerter) > MAX_LISTE:
        return None, f"Höchstens {MAX_LISTE} Schlagwörter."
    schlagwoerter = [s.strip() for s in schlagwoerter if isinstance(s, str) and s.strip()]
    if any(len(s) > 50 for s in schlagwoerter):
        return None, "Ein Schlagwort darf höchstens 50 Zeichen haben."
    if not isinstance(text, str) or len(text.strip()) > MAX_TEXT:
        return None, f"Der Text darf höchstens {MAX_TEXT} Zeichen haben."
    if not isinstance(website, str) or len(website.strip()) > 300:
        return None, "Die Website-Adresse ist zu lang."
    website = website.strip()
    if website and (urlsplit(website).scheme not in ("http", "https") or not urlsplit(website).netloc):
        return None, "Die Website muss mit https:// beginnen (oder leer bleiben)."
    konten = {k["id"] for k in v.execute("SELECT id FROM konten")}
    if not isinstance(empfaenger, list) or not empfaenger or not set(empfaenger) <= konten:
        return None, "Bitte mindestens ein Konto wählen, das die Mitteilung bekommt."
    if not isinstance(aktiv, bool):
        return None, "Ungültige Angabe."
    return {"name": name.strip(), "postfach": postfach, "absender": sorted(set(absender)), "zielordner": zielordner,
            "schlagwoerter": schlagwoerter, "text": text.strip(), "website": website,
            "empfaenger": sorted(set(empfaenger)), "aktiv": aktiv}, None


def regel_eintragen(rid, daten):
    with verbindung() as v:
        konto = aktuelles_konto(v)
        if konto is None:
            return fehler("Nicht angemeldet.", 401)
        r, text = regel_daten_pruefen(v, daten)
        if text:
            return fehler(text, 400)
        v.execute(
            "INSERT INTO eintraege (id, art, inhalt, geaendert_am, geaendert_von, geloescht)"
            " VALUES (?, 'mailregel', ?, ?, ?, 0)"
            " ON CONFLICT(id) DO UPDATE SET inhalt = excluded.inhalt,"
            " geaendert_am = excluded.geaendert_am, geaendert_von = excluded.geaendert_von",
            (rid, verschluesseln(r), zeit_text(jetzt()), konto["id"]),
        )
        return jsonify(fuer_browser(v))


@bp.post("/regel")
def regel_anlegen():
    return regel_eintragen(secrets.token_hex(16), json_daten())


@bp.post("/regel/<rid>")
def regel_aendern(rid):
    with verbindung() as v:
        vorhanden = v.execute("SELECT 1 FROM eintraege WHERE id = ? AND art = 'mailregel'", (rid,)).fetchone()
    if vorhanden is None:
        return fehler("Diese Regel gibt es nicht mehr.", 404)
    return regel_eintragen(rid, json_daten())


@bp.post("/regel/<rid>/loeschen")
def regel_loeschen(rid):
    with verbindung() as v:
        if aktuelles_konto(v) is None:
            return fehler("Nicht angemeldet.", 401)
        v.execute("DELETE FROM eintraege WHERE id = ? AND art = 'mailregel'", (rid,))
        return jsonify(fuer_browser(v))
# ---------- Teil 15c: Verlauf (Knopf 📬 oben) ----------

@bp.get("/verlauf")
def verlauf():
    """Die letzten Mitteilungen, neueste zuerst. Ohne Mailtext, der wird gar nicht gespeichert."""
    with verbindung() as v:
        if aktuelles_konto(v) is None:
            return fehler("Nicht angemeldet.", 401)
        konten = {k["id"]: k["emoji"] for k in v.execute("SELECT id, emoji FROM konten")}
        meldungen = []
        for z in v.execute("SELECT inhalt, geaendert_am FROM eintraege WHERE art = 'mailmeldung' AND geloescht = 0"
                           " ORDER BY geaendert_am DESC, rowid DESC LIMIT 20"):
            m = entschluesseln(z["inhalt"])
            meldungen.append({"zeit": z["geaendert_am"], "regel": m["regel"], "betreff": m["betreff"],
                              "text": m["text"], "website": m["website"],
                              "an": [konten[k] for k in m["empfaenger"] if k in konten]})
        hat_regeln = v.execute("SELECT 1 FROM eintraege WHERE art = 'mailregel' LIMIT 1").fetchone() is not None
        return jsonify({"meldungen": meldungen, "hat_regeln": hat_regeln})
