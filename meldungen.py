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


def hinweis_waehlen(rolle, gruppe, tag):
    """Wählt einen Hinweis. Alle kommen der Reihe nach dran, bevor sich einer wiederholt."""
    pool = (hinweise.BESITZERIN if rolle == "besitzerin" else hinweise.PARTNER).get(gruppe) or []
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
        if s["tage_bis"] == 1:
            text = f"Zyklustag {s['zyklustag']}. Periode voraussichtlich ab morgen."
            gruppe = "kurz_davor"
        elif s["tage_bis"] == 2:
            titel = "Periode voraussichtlich in 2 Tagen"
            text = f"Zyklustag {s['zyklustag']}. Periode voraussichtlich in 2 Tagen."
            gruppe = "kurz_davor"
        else:
            text = f"Zyklustag {s['zyklustag']}. Nächste Periode voraussichtlich in {tage_text(s['tage_bis'])}."
    else:   # überfällig
        if besitzerin:
            text = f"Zyklustag {s['zyklustag']}. Periode wäre seit {tage_text(s['tage_ueber'])} fällig."
        else:
            text = f"Zyklustag {s['zyklustag']}."

    if besitzerin and s.get("fruchtbar"):
        text += " Fruchtbarer Tag, grob geschätzt. Nicht zur Verhütung geeignet."

    return {"titel": titel, "text": text, "hinweis": hinweis_waehlen(rolle, gruppe, tag)}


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
        text = m["text"] + (" " + m["hinweis"] if m["hinweis"] else "")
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
    m = tagesmeldung(konto["rolle"], tage, heute())
    return jsonify(text=m["text"], hinweis=m["hinweis"])
