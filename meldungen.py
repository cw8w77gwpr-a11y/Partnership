"""Tägliches Update und Mitteilung bei Periodenbeginn (Teil 7b)."""
import hashlib
import random
from datetime import date, datetime

from flask import Blueprint, jsonify

import hinweise
from datenbank import verbindung
from konten import aktuelles_konto, fehler, nur_json_von_eigener_seite, zeit_text
from perioden import alle_tage
from push import an_konto_senden
from verschluesselung import eintrag_id
from zyklus import ist_neuer_periodenbeginn, stand

bp = Blueprint("meldungen", __name__, url_prefix="/api/heute")
bp.before_request(nur_json_von_eigener_seite)


def heute():
    return date.today()   # Ortszeit des Servers


def tage_text(n):
    return "1 Tag" if n == 1 else f"{n} Tagen"



# Teil 19: Datum statt "in so und so vielen Tagen"
MONATE = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli",
          "August", "September", "Oktober", "November", "Dezember"]
HINWEIS_VORLAUF = 2     # so viele Tage vor dem ersten möglichen Tag kommt der Hinweis


def datum_text(iso):
    """ "2026-12-18" -> "18. Dezember" (wie kurzDatum in vorhersage.js)"""
    d = date.fromisoformat(iso)
    return f"{d.day}. {MONATE[d.month - 1]}"

def hinweis_waehlen(rolle, gruppe, tag):
    """Wählt einen Hinweis. Alle kommen der Reihe nach dran, bevor sich einer wiederholt."""
    alle = hinweise.BESITZERIN if rolle == "besitzerin" else hinweise.PARTNER
    pool = alle.get(gruppe) or alle.get("allgemein") or []   # Teil 19: leere Gruppe -> allgemein
    if not pool:
        return ""
    reihenfolge = list(pool)
    # feste Mischung je Gruppe, damit die Reihenfolge jeden Tag gleich bleibt
    random.Random(int(hashlib.sha256(f"{rolle}|{gruppe}".encode()).hexdigest(), 16)).shuffle(reihenfolge)
    return reihenfolge[tag.toordinal() % len(reihenfolge)]


def tagesmeldung(rolle, tage, tag):
    """Gibt {titel, text, hinweis} für ein Konto und einen Tag zurück."""
    s = stand(tage, tag)
    art = s["art"]
    besitzerin = rolle == "besitzerin"
    titel = "Partnership · Heute"
    gruppe = "allgemein"

    if art == "keine_daten":
        text = "Noch keine Periode eingetragen."
    elif art == "periode":
        if s["heute_eingetragen"]:
            text = f"Periode, Tag {s['periodentag']}."
        else:   # gestern eingetragen, heute noch nicht: läuft vermutlich noch
            text = f"Periode vermutlich noch, Tag {s['periodentag']}."
        gruppe = "periode"
    elif art == "ab_heute":
        text = "Periode voraussichtlich ab heute."
        gruppe = "kurz_davor"
    elif art == "vorher":
        voraussichtlich = datum_text(s["naechster_start"])
        bis_moeglich = (date.fromisoformat(s["moeglich_ab"]) - tag).days
        if bis_moeglich == HINWEIS_VORLAUF:
            titel = "Periode bald möglich"
            text = f"Periode möglich ab {datum_text(s['moeglich_ab'])}, voraussichtlich ab {voraussichtlich}."
        else:
            text = f"Nächste Periode voraussichtlich ab {voraussichtlich}."
        if bis_moeglich <= HINWEIS_VORLAUF:
            gruppe = "kurz_davor"
    else:   # überfällig
        if besitzerin:
            text = f"Periode wäre seit {tage_text(s['tage_ueber'])} fällig."
        else:
            text = ""   # Teil 19: Partnerkonto bekommt dann nur den Hinweis

    if besitzerin and s.get("fruchtbar"):
        text += " Fruchtbarer Tag, grob geschätzt. Nicht zur Verhütung geeignet."

    return {"titel": titel, "text": text, "hinweis": hinweis_waehlen(rolle, gruppe, tag),
            "zyklustag": s.get("zyklustag")}   # Teil 19: nur für die App, nicht für die Mitteilung


def schon_gesendet(v, art, konto_id, tag):
    """Merkt sich, was schon gesendet wurde. True, wenn es schon einmal gesendet wurde."""
    schluessel = eintrag_id(art, f"{konto_id}|{tag.isoformat()}")
    eingefuegt = v.execute(
        "INSERT OR IGNORE INTO push_protokoll (id, gesendet_am) VALUES (?, ?)",
        (schluessel, zeit_text(datetime.now().astimezone())),
    ).rowcount
    return eingefuegt == 0


def tagesupdate_senden():
    """Für den Timer um 8 Uhr: schickt jedem Konto sein Update, höchstens einmal am Tag."""
    tag = heute()
    with verbindung() as v:
        tage = alle_tage(v)
        konten = v.execute("SELECT id, rolle FROM konten").fetchall()
        offen = [k for k in konten if not schon_gesendet(v, "tagesupdate", k["id"], tag)]
    for konto in offen:
        m = tagesmeldung(konto["rolle"], tage, tag)
        text = " ".join(t for t in (m["text"], m["hinweis"]) if t)
        gesendet, fehlerliste = an_konto_senden(konto["id"], m["titel"], text)
        print(f"{konto['rolle']}: an {gesendet} Gerät(e) gesendet", *fehlerliste)


def periodenbeginn_melden(tage, datum_text):
    """Nach einem neuen Eintrag: Partner benachrichtigen, wenn heute eine neue Periode beginnt."""
    tag = heute()
    if datum_text != tag.isoformat() or not ist_neuer_periodenbeginn(tage, datum_text):
        return
    with verbindung() as v:
        partner = v.execute("SELECT id FROM konten WHERE rolle = 'partner'").fetchone()
        if partner is None or schon_gesendet(v, "periodenbeginn", partner["id"], tag):
            return
    an_konto_senden(partner["id"], "Periode hat begonnen",
                    "Heute ist der erste Tag der Periode. " + hinweis_waehlen("partner", "periode", tag))


@bp.get("")
def heute_anzeigen():
    with verbindung() as v:
        konto = aktuelles_konto(v)
        if konto is None:
            return fehler("Nicht angemeldet.", 401)
        tage = alle_tage(v)
    tag = heute()
    m = tagesmeldung(konto["rolle"], tage, tag)
    return jsonify(text=m["text"], hinweis=m["hinweis"], zyklustag=m["zyklustag"],
                   datum=datum_text(tag.isoformat()))   # Teil 20: Datum für die Startseite
