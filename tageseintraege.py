"""Tageseinträge: Stimmung, Symptome usw. für einen Tag (Teil 10a).

Jedes Konto trägt für sich selbst ein. Gespeichert wird in der Tabelle eintraege (art 'tag'),
verschlüsselt, mit einer ID aus Konto und Datum, die man nicht zurückrechnen kann.
"""
import json
from datetime import date, timedelta

from flask import Blueprint, jsonify, request

from datenbank import verbindung
from kategorien import NOTIZ_MAX, SEX, kategorien_fuer
from konten import aktuelles_konto, fehler, jetzt, json_daten, nur_json_von_eigener_seite, zeit_text
from perioden import alle_tage
from verschluesselung import eintrag_id, entschluesseln, verschluesseln

bp = Blueprint("tageseintraege", __name__, url_prefix="/api/eintraege")
bp.before_request(nur_json_von_eigener_seite)


def datum_pruefen(text):
    """Gibt das Datum zurück oder None. Zukunft geht nicht (1 Tag Spielraum für Zeitzonen wie in Teil 4)."""
    try:
        datum = date.fromisoformat(str(text))
    except ValueError:
        return None
    if datum.isoformat() != str(text) or datum > date.today() + timedelta(days=1):
        return None
    return datum


def inhalt_lesen(v, konto_id, datum_text):
    """Der ganze Tageseintrag eines Kontos: {"werte": {...}, "notiz": "..."}."""
    zeile = v.execute(
        "SELECT inhalt FROM eintraege WHERE id = ? AND art = 'tag' AND geloescht = 0",
        (eintrag_id("tag", f"{konto_id}|{datum_text}"),),
    ).fetchone()
    return entschluesseln(zeile["inhalt"]) if zeile else {}


def werte_lesen(v, konto_id, datum_text):
    return inhalt_lesen(v, konto_id, datum_text).get("werte", {})


def eintrag_schreiben(v, konto_id, datum_text, werte, notiz):
    """Speichert Auswahl und Notiz eines Tages. Ist beides leer, gilt der Eintrag als gelöscht."""
    v.execute(
        "INSERT INTO eintraege (id, art, inhalt, geaendert_am, geaendert_von, geloescht)"
        " VALUES (?, 'tag', ?, ?, ?, ?)"
        " ON CONFLICT(id) DO UPDATE SET inhalt = excluded.inhalt,"
        " geaendert_am = excluded.geaendert_am, geaendert_von = excluded.geaendert_von,"
        " geloescht = excluded.geloescht",
        (eintrag_id("tag", f"{konto_id}|{datum_text}"),
         verschluesseln({"datum": datum_text, "werte": werte, "notiz": notiz}),
         zeit_text(jetzt()), konto_id, 0 if (werte or notiz) else 1),
    )


def sex_lesen(v, datum_text):
    """Der gemeinsame Sex-Eintrag eines Tages (Teil 10c)."""
    zeile = v.execute(
        "SELECT inhalt FROM eintraege WHERE id = ? AND art = 'sex' AND geloescht = 0",
        (eintrag_id("sex", datum_text),),
    ).fetchone()
    if zeile is None:
        return []
    erlaubt = {o["schluessel"] for o in SEX["optionen"]}
    return [w for w in entschluesseln(zeile["inhalt"])["werte"] if w in erlaubt]   # z. B. früheres "kein" weglassen


def teilbar(rolle):
    """Alles, was man unter Einstellungen > Teilen freigeben kann: die Kategorien und die Notizen."""
    return [{"schluessel": k["schluessel"], "titel": k["titel"]} for k in kategorien_fuer(rolle)] \
        + [{"schluessel": "notiz", "titel": "Notizen"}]

def fuer_anzeige(werte, kategorien, periode):
    """Nur, was zu den Kategorien des Kontos passt. Fluss nur an Periodentagen."""
    erlaubt = {k["schluessel"]: k for k in kategorien}
    return {k: w for k, w in werte.items() if k in erlaubt and (periode or not erlaubt[k]["nur_periode"])}

def geteilt_lesen(v, konto_id):
    """Liste der Kategorien, die dieses Konto mit dem anderen teilt."""
    zeile = v.execute("SELECT wert FROM einstellungen WHERE name = ?", (f"teilen|{konto_id}",)).fetchone()
    return json.loads(zeile["wert"]) if zeile else []


def partner_anzeige(v, konto, datum_text, periode):
    """Was der andere an diesem Tag eingetragen und geteilt hat, mit Texten und Emojis."""
    partner = v.execute("SELECT id, benutzername, emoji, rolle FROM konten WHERE id != ?", (konto["id"],)).fetchone()
    if partner is None:
        return None
    geteilt = geteilt_lesen(v, partner["id"])
    kategorien = [k for k in kategorien_fuer(partner["rolle"]) if k["schluessel"] in geteilt]
    inhalt = inhalt_lesen(v, partner["id"], datum_text)
    werte = fuer_anzeige(inhalt.get("werte", {}), kategorien, periode)
    liste = []
    for k in kategorien:
        if k["schluessel"] in werte:
            optionen = [o for o in k["optionen"] if o["schluessel"] in werte[k["schluessel"]]]
            liste.append({"titel": k["titel"], "optionen": [{"text": o["text"], "emoji": o["emoji"]} for o in optionen]})
    notiz = inhalt.get("notiz", "") if "notiz" in geteilt else ""
    return {"name": partner["benutzername"], "emoji": partner["emoji"], "kategorien": liste, "notiz": notiz}

@bp.get("/teilen")
def teilen_lesen():
    with verbindung() as v:
        konto = aktuelles_konto(v)
        if konto is None:
            return fehler("Nicht angemeldet.", 401)
        geteilt = geteilt_lesen(v, konto["id"])
    return jsonify(kategorien=[{**k, "geteilt": k["schluessel"] in geteilt} for k in teilbar(konto["rolle"])])


@bp.post("/teilen")
def teilen_speichern():
    geteilt = json_daten().get("geteilt")
    with verbindung() as v:
        konto = aktuelles_konto(v)
        if konto is None:
            return fehler("Nicht angemeldet.", 401)
        erlaubt = {k["schluessel"] for k in teilbar(konto["rolle"])}
        if not isinstance(geteilt, list) or not all(isinstance(g, str) and g in erlaubt for g in geteilt):
            return fehler("Ungültige Angabe.", 400)
        v.execute(
            "INSERT INTO einstellungen (name, wert) VALUES (?, ?) ON CONFLICT(name) DO UPDATE SET wert = excluded.wert",
            (f"teilen|{konto['id']}", json.dumps(sorted(set(geteilt)))),
        )
    return teilen_lesen()

@bp.get("/kategorien")
def kategorien():
    with verbindung() as v:
        konto = aktuelles_konto(v)
    if konto is None:
        return fehler("Nicht angemeldet.", 401)
    return jsonify(kategorien=kategorien_fuer(konto["rolle"]), sex=SEX, notiz_max=NOTIZ_MAX)


@bp.get("/tag")
def tag_lesen():
    datum = datum_pruefen(request.args.get("datum", ""))
    with verbindung() as v:
        konto = aktuelles_konto(v)
        if konto is None:
            return fehler("Nicht angemeldet.", 401)
        if datum is None:
            return fehler("Ungültiges Datum.", 400)
        periode = datum.isoformat() in alle_tage(v)
        inhalt = inhalt_lesen(v, konto["id"], datum.isoformat())
        partner = partner_anzeige(v, konto, datum.isoformat(), periode)
        sex = sex_lesen(v, datum.isoformat())
    return jsonify(datum=datum.isoformat(), periode=periode,
                   werte=fuer_anzeige(inhalt.get("werte", {}), kategorien_fuer(konto["rolle"]), periode),
                   notiz=inhalt.get("notiz", ""), sex=sex, partner=partner)

@bp.post("/tag")
def tag_speichern():
    daten = json_daten()
    datum = datum_pruefen(daten.get("datum", ""))
    werte = daten.get("werte")
    with verbindung() as v:
        konto = aktuelles_konto(v)
        if konto is None:
            return fehler("Nicht angemeldet.", 401)
        if datum is None:
            return fehler("Ungültiges Datum.", 400)
        if not isinstance(werte, dict):
            return fehler("Ungültige Angabe.", 400)
        datum_text = datum.isoformat()
        periode = datum_text in alle_tage(v)
        kategorien = {k["schluessel"]: k for k in kategorien_fuer(konto["rolle"])}
        alt_inhalt = inhalt_lesen(v, konto["id"], datum_text)
        alt = alt_inhalt.get("werte", {})
        sauber = {}
        for schluessel, auswahl in werte.items():
            k = kategorien.get(schluessel)
            if k is None or not isinstance(auswahl, list) or not all(isinstance(a, str) for a in auswahl):
                return fehler("Ungültige Angabe.", 400)
            erlaubt = {o["schluessel"] for o in k["optionen"]}
            auswahl = sorted(set(auswahl))
            if any(a not in erlaubt for a in auswahl):
                return fehler("Ungültige Angabe.", 400)
            if len([a for a in auswahl if a in k["eins_aus"]]) > 1:
                return fehler(f"Bei {k['titel']} geht nur eins davon.", 400)
            # Eine Kombination, die schon vorher genau so gespeichert war, wird nicht abgelehnt
            if len(auswahl) > 1 and any(a in k["allein"] for a in auswahl) and auswahl != alt.get(schluessel):
                return fehler(f"Bei {k['titel']} passt das nicht zusammen.", 400)
            if auswahl and k["nur_periode"] and not periode:
                return fehler(f"{k['titel']} geht nur an Tagen mit Periode.", 400)
            if auswahl:
                sauber[schluessel] = auswahl
        # Kategorien, die gerade nicht angezeigt werden (z. B. Fluss nach Entfernen der Periode), bleiben erhalten
        for schluessel, auswahl in alt.items():
            if schluessel in kategorien and kategorien[schluessel]["nur_periode"] and not periode:
                sauber[schluessel] = auswahl
        eintrag_schreiben(v, konto["id"], datum_text, sauber, alt_inhalt.get("notiz", ""))

    return jsonify(datum=datum_text, periode=periode,
                   werte=fuer_anzeige(sauber, list(kategorien.values()), periode))


# ---------- Teil 10c: Notizen und Sex ----------

@bp.post("/notiz")
def notiz_speichern():
    daten = json_daten()
    datum = datum_pruefen(daten.get("datum", ""))
    notiz = daten.get("notiz")
    with verbindung() as v:
        konto = aktuelles_konto(v)
        if konto is None:
            return fehler("Nicht angemeldet.", 401)
        if datum is None:
            return fehler("Ungültiges Datum.", 400)
        if not isinstance(notiz, str) or len(notiz) > NOTIZ_MAX:
            return fehler(f"Die Notiz darf höchstens {NOTIZ_MAX} Zeichen haben.", 400)
        notiz = notiz.strip()
        alt = inhalt_lesen(v, konto["id"], datum.isoformat())
        eintrag_schreiben(v, konto["id"], datum.isoformat(), alt.get("werte", {}), notiz)
    return jsonify(datum=datum.isoformat(), notiz=notiz)


@bp.post("/sex")
def sex_speichern():
    daten = json_daten()
    datum = datum_pruefen(daten.get("datum", ""))
    werte = daten.get("werte")
    with verbindung() as v:
        konto = aktuelles_konto(v)
        if konto is None:
            return fehler("Nicht angemeldet.", 401)
        if datum is None:
            return fehler("Ungültiges Datum.", 400)
        erlaubt = {o["schluessel"] for o in SEX["optionen"]}
        if not isinstance(werte, list) or not all(isinstance(w, str) and w in erlaubt for w in werte):
            return fehler("Ungültige Angabe.", 400)
        werte = sorted(set(werte))
        if len(werte) > 1 and any(w in SEX["allein"] for w in werte):
            return fehler("Bei Sex passt das nicht zusammen.", 400)
        datum_text = datum.isoformat()
        v.execute(
            "INSERT INTO eintraege (id, art, inhalt, geaendert_am, geaendert_von, geloescht)"
            " VALUES (?, 'sex', ?, ?, ?, ?)"
            " ON CONFLICT(id) DO UPDATE SET inhalt = excluded.inhalt,"
            " geaendert_am = excluded.geaendert_am, geaendert_von = excluded.geaendert_von,"
            " geloescht = excluded.geloescht",
            (eintrag_id("sex", datum_text), verschluesseln({"datum": datum_text, "werte": werte}),
             zeit_text(jetzt()), konto["id"], 0 if werte else 1),
        )
    return jsonify(datum=datum_text, sex=werte)
