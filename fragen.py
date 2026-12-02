"""Frage des Tages (Teil 7c).

- Beide bekommen jeden Tag dieselbe Frage und antworten in der App.
- Die Antwort des anderen sieht man erst, wenn man selbst geantwortet hat.
- Selbst hinzugefügte Fragen kommen ab dem Folgetag dran, mehrere der Reihe nach.
- Sonst wird bunt gemischt: einmalige Fragen, die noch nie dran waren, und
  wiederkehrende Fragen je nach Wiederholungsfaktor (1 = selten, 10 = oft).
- Fragen, Antwortmöglichkeiten und Antworten werden verschlüsselt gespeichert.
"""
import random
import threading
from datetime import date, datetime, timedelta

from flask import Blueprint, jsonify

from datenbank import verbindung
from konten import aktuelles_konto, fehler, json_daten, nur_json_von_eigener_seite, zeit_text
from verschluesselung import entschluesseln, verschluesseln

GEWICHT_EINMALIG = 5          # einmalige Fragen zählen wie Faktor 5
MAX_TEXT = 300                # Länge einer Frage
MAX_ANTWORT = 2000            # Länge einer freien Antwort
MAX_MOEGLICHKEITEN = 8


def heute():
    return date.today()   # Ortszeit des Servers


def jetzt_text():
    return zeit_text(datetime.now().astimezone())


def pause_tage(faktor):
    """So viele Tage muss eine wiederkehrende Frage mindestens Pause machen.
    Faktor 10: 3 Tage, Faktor 5: 18 Tage, Faktor 1: 30 Tage."""
    return max(3, 33 - 3 * faktor)


# ---------------------------------------------------------------- Pool laden

def pool_laden():
    """Lädt beim allerersten Start die Fragen aus fragen_pool.py in die Datenbank.

    Danach nie wieder, auch wenn ihr alle Fragen löscht (Merker fragen_pool_geladen).
    Alles in einem Schritt, damit die beiden Gunicorn-Prozesse den Pool nicht doppelt laden.
    """
    with verbindung() as v:
        v.execute("BEGIN IMMEDIATE")
        merker = v.execute("SELECT wert FROM einstellungen WHERE name = 'fragen_pool_geladen'").fetchone()
        if merker and merker["wert"] == "1":
            return
        from fragen_pool import FRAGEN
        for f in FRAGEN:
            v.execute(
                "INSERT INTO fragen (inhalt, wiederkehrend, faktor, erstellt_am) VALUES (?, ?, ?, ?)",
                (verschluesseln({"text": f["text"], "antworten": f.get("antworten")}),
                 1 if f.get("wiederkehrend") else 0, f.get("faktor", 5), "1970-01-01"),
            )
        v.execute("INSERT INTO einstellungen (name, wert) VALUES ('fragen_pool_geladen', '1') "
                  "ON CONFLICT(name) DO UPDATE SET wert = '1'")


# ---------------------------------------------------------------- Frage des Tages

def frage_waehlen(v, tag):
    """Sucht die Frage für einen Tag aus (ohne zu speichern). Gibt die id oder None zurück."""
    # 1. Eigene Fragen, die noch nie dran waren und vor diesem Tag hinzugefügt wurden: älteste zuerst
    eigene = v.execute(
        "SELECT id FROM fragen WHERE geloescht = 0 AND von_konto IS NOT NULL AND gestellt_anzahl = 0"
        " AND substr(erstellt_am, 1, 10) < ? ORDER BY erstellt_am, id LIMIT 1",
        (tag.isoformat(),),
    ).fetchone()
    if eigene:
        return eigene["id"]

    # 2. Bunt gemischt nach Gewicht
    kandidaten, gewichte = [], []
    for f in v.execute("SELECT id, wiederkehrend, faktor, gestellt_anzahl, zuletzt_gestellt FROM fragen WHERE geloescht = 0"):
        if not f["wiederkehrend"]:
            if f["gestellt_anzahl"] == 0:
                kandidaten.append(f["id"])
                gewichte.append(GEWICHT_EINMALIG)
        else:
            zuletzt = date.fromisoformat(f["zuletzt_gestellt"]) if f["zuletzt_gestellt"] else None
            if zuletzt is None or (tag - zuletzt).days >= pause_tage(f["faktor"]):
                kandidaten.append(f["id"])
                gewichte.append(f["faktor"])
    if kandidaten:
        return random.choices(kandidaten, weights=gewichte)[0]

    # 3. Alles in der Pause: die wiederkehrende Frage, die am längsten nicht dran war
    aelteste = v.execute(
        "SELECT id FROM fragen WHERE geloescht = 0 AND wiederkehrend = 1"
        " ORDER BY zuletzt_gestellt IS NOT NULL, zuletzt_gestellt LIMIT 1"
    ).fetchone()
    return aelteste["id"] if aelteste else None


def tagesfrage(tag):
    """Gibt (frage_id, inhalt) für den Tag zurück und legt sie beim ersten Aufruf fest."""
    with verbindung() as v:
        v.execute("BEGIN IMMEDIATE")   # zwei gleichzeitige Aufrufe wählen nicht zwei Fragen
        zeile = v.execute("SELECT frage_id FROM tagesfragen WHERE datum = ?", (tag.isoformat(),)).fetchone()
        if zeile:
            frage_id = zeile["frage_id"]
        else:
            frage_id = frage_waehlen(v, tag)
            if frage_id is None:
                return None, None
            v.execute("INSERT INTO tagesfragen (datum, frage_id) VALUES (?, ?)", (tag.isoformat(), frage_id))
            v.execute("UPDATE fragen SET gestellt_anzahl = gestellt_anzahl + 1, zuletzt_gestellt = ? WHERE id = ?",
                      (tag.isoformat(), frage_id))
        inhalt = entschluesseln(v.execute("SELECT inhalt FROM fragen WHERE id = ?", (frage_id,)).fetchone()["inhalt"])
    return frage_id, inhalt


def frage_senden():
    """Für den Timer um 6 Uhr: Frage des Tages an beide Konten, höchstens einmal am Tag."""
    from meldungen import schon_gesendet
    from push import an_konto_senden
    tag = heute()
    frage_id, inhalt = tagesfrage(tag)
    if frage_id is None:
        print("Keine Frage vorhanden.")
        return
    with verbindung() as v:
        konten = v.execute("SELECT id, rolle FROM konten").fetchall()
        offen = [k for k in konten if not schon_gesendet(v, "tagesfrage", k["id"], tag)]
    for konto in offen:
        gesendet, fehlerliste = an_konto_senden(konto["id"], "Frage des Tages", inhalt["text"])
        print(f"{konto['rolle']}: an {gesendet} Gerät(e) gesendet", *fehlerliste)

def antwort_melden(konto):
    """Teil 11: Dem anderen Bescheid geben, dass hier gerade geantwortet wurde.

    Die Antwort selbst steht nicht in der Mitteilung, sie ist ja erst nach der eigenen
    Antwort sichtbar. Gesendet wird im Hintergrund, damit die eigene Antwort sofort erscheint.
    """
    from push import an_konto_senden
    with verbindung() as v:
        partner = v.execute("SELECT id FROM konten WHERE id != ?", (konto["id"],)).fetchone()
        if partner is None:
            return
        schon = v.execute("SELECT 1 FROM frage_antworten WHERE datum = ? AND konto_id = ?",
                          (heute().isoformat(), partner["id"])).fetchone()
    name = f"{konto['emoji']} {konto['benutzername']}"
    if schon:
        text = f"{name} hat auch geantwortet. Jetzt seht ihr beide Antworten."
    else:
        text = f"{name} hat die Frage des Tages beantwortet. Antworte auch, dann siehst du die Antwort."

    def senden():
        try:
            gesendet, fehlerliste = an_konto_senden(partner["id"], "Frage des Tages", text)
            if fehlerliste:
                print("Antwort melden:", *fehlerliste, flush=True)
        except Exception as e:
            print("Antwort melden fehlgeschlagen:", type(e).__name__, e, flush=True)

    threading.Thread(target=senden, daemon=True).start()



# ---------------------------------------------------------------- Schnittstelle für die App

bp = Blueprint("fragen", __name__, url_prefix="/api/fragen")
bp.before_request(nur_json_von_eigener_seite)


def konto_oder_none():
    with verbindung() as v:
        return aktuelles_konto(v)


@bp.get("/heute")
def heute_anzeigen():
    konto = konto_oder_none()
    if konto is None:
        return fehler("Nicht angemeldet.", 401)
    tag = heute()
    frage_id, inhalt = tagesfrage(tag)
    if frage_id is None:
        return jsonify(frage=None)
    with verbindung() as v:
        antworten = {z["konto_id"]: entschluesseln(z["inhalt"])["antwort"] for z in v.execute(
            "SELECT konto_id, inhalt FROM frage_antworten WHERE datum = ?", (tag.isoformat(),))}
        partner = v.execute("SELECT id, benutzername, emoji FROM konten WHERE id != ?", (konto["id"],)).fetchone()
    meine = antworten.get(konto["id"])
    antwort_partner = {"name": partner["benutzername"], "emoji": partner["emoji"],
                       "beantwortet": partner["id"] in antworten} if partner else None
    if partner and meine is not None:
        # erst nach der eigenen Antwort sichtbar
        antwort_partner["antwort"] = antworten.get(partner["id"])
    return jsonify(frage={"text": inhalt["text"], "antworten": inhalt["antworten"]},
                   meine=meine, partner=antwort_partner)


@bp.post("/heute")
def heute_beantworten():
    konto = konto_oder_none()
    if konto is None:
        return fehler("Nicht angemeldet.", 401)
    antwort = json_daten().get("antwort")
    if not isinstance(antwort, str) or not antwort.strip():
        return fehler("Bitte eine Antwort eingeben.", 400)
    antwort = antwort.strip()
    tag = heute()
    frage_id, inhalt = tagesfrage(tag)
    if frage_id is None:
        return fehler("Heute gibt es keine Frage.", 404)
    if inhalt["antworten"]:
        if antwort not in inhalt["antworten"]:
            return fehler("Bitte eine der Antwortmöglichkeiten wählen.", 400)
    elif len(antwort) > MAX_ANTWORT:
        return fehler(f"Die Antwort darf höchstens {MAX_ANTWORT} Zeichen haben.", 400)
    with verbindung() as v:
        neu = v.execute(
            "INSERT OR IGNORE INTO frage_antworten (datum, konto_id, inhalt, beantwortet_am) VALUES (?, ?, ?, ?)",
            (tag.isoformat(), konto["id"], verschluesseln({"antwort": antwort}), jetzt_text()),
        ).rowcount
    if not neu:
        return fehler("Du hast heute schon geantwortet.", 409)
    antwort_melden(konto)
    return heute_anzeigen()


@bp.get("")
def liste():
    konto = konto_oder_none()
    if konto is None:
        return fehler("Nicht angemeldet.", 401)
    # Vorschläge aus dem Pool sehen beide, eigene Fragen nur, wer sie hinzugefügt hat
    with verbindung() as v:
        zeilen = v.execute(
            "SELECT f.*, k.benutzername FROM fragen f LEFT JOIN konten k ON k.id = f.von_konto"
            " WHERE f.geloescht = 0 AND (f.von_konto IS NULL OR f.von_konto = ?)"
            " ORDER BY f.von_konto IS NULL, f.erstellt_am DESC, f.id",
            (konto["id"],),
        ).fetchall()
    fragen = []
    for z in zeilen:
        inhalt = entschluesseln(z["inhalt"])
        fragen.append({
            "id": z["id"], "text": inhalt["text"], "antworten": inhalt["antworten"],
            "wiederkehrend": bool(z["wiederkehrend"]), "faktor": z["faktor"],
            "von": z["benutzername"] if z["von_konto"] else None,
            "eigene": z["von_konto"] is not None,
            "gestellt": z["gestellt_anzahl"], "zuletzt": z["zuletzt_gestellt"],
        })
    return jsonify(fragen=fragen)


@bp.post("")
def hinzufuegen():
    konto = konto_oder_none()
    if konto is None:
        return fehler("Nicht angemeldet.", 401)
    daten = json_daten()
    text = daten.get("text")
    antworten = daten.get("antworten")
    wiederkehrend = daten.get("wiederkehrend")
    faktor = daten.get("faktor", 5)
    if not isinstance(text, str) or not text.strip() or len(text.strip()) > MAX_TEXT:
        return fehler(f"Die Frage muss zwischen 1 und {MAX_TEXT} Zeichen haben.", 400)
    if antworten is not None:
        if (not isinstance(antworten, list) or not all(isinstance(a, str) for a in antworten)):
            return fehler("Ungültige Antwortmöglichkeiten.", 400)
        antworten = [a.strip() for a in antworten if a.strip()]
        if len(antworten) == 0:
            antworten = None
        elif not 2 <= len(antworten) <= MAX_MOEGLICHKEITEN or len(set(antworten)) != len(antworten) \
                or any(len(a) > 100 for a in antworten):
            return fehler(f"Bitte 2 bis {MAX_MOEGLICHKEITEN} verschiedene Antwortmöglichkeiten "
                          "mit höchstens 100 Zeichen.", 400)
    if not isinstance(wiederkehrend, bool):
        return fehler("Ungültige Angabe.", 400)
    if isinstance(faktor, bool) or not isinstance(faktor, int) or not 1 <= faktor <= 10:
        return fehler("Der Wiederholungsfaktor muss zwischen 1 und 10 liegen.", 400)
    with verbindung() as v:
        v.execute(
            "INSERT INTO fragen (inhalt, wiederkehrend, faktor, von_konto, erstellt_am) VALUES (?, ?, ?, ?, ?)",
            (verschluesseln({"text": text.strip(), "antworten": antworten}),
             1 if wiederkehrend else 0, faktor, konto["id"], jetzt_text()),
        )
    return liste()


@bp.post("/<int:frage_id>/loeschen")
def loeschen(frage_id):
    konto = konto_oder_none()
    if konto is None:
        return fehler("Nicht angemeldet.", 401)
    # Nur ausblenden: frühere Antworten bleiben erhalten, die Frage kommt nie wieder.
    # Eigene Fragen des anderen sind unsichtbar und können deshalb auch nicht gelöscht werden.
    with verbindung() as v:
        geaendert = v.execute(
            "UPDATE fragen SET geloescht = 1 WHERE id = ? AND geloescht = 0"
            " AND (von_konto IS NULL OR von_konto = ?)",
            (frage_id, konto["id"]),
        ).rowcount
    if not geaendert:
        return fehler("Diese Frage gibt es nicht.", 404)
    return liste()
