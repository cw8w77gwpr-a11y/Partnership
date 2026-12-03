"""Mail-Benachrichtigungen (Teil 15b): schaut nach neuen Mails und schickt Mitteilungen.

Der Timer partnership-mail.timer startet dieses Skript jede Minute. Für jedes Postfach mit aktiven Regeln:
- im Posteingang nach Mails der eingetragenen Absender suchen,
- jede gefundene Mail in den Zielordner der Regel verschieben (nie löschen),
- erst danach die Mitteilung an die gewählten Konten schicken und die Meldung für den Verlauf merken.

Im Protokoll (journalctl) stehen nur Anzahlen, keine Betreffs oder Adressen.
"""
import email
import email.policy
import fcntl
import html
import imaplib
import json
import os
import re
import secrets
import sys
from datetime import datetime, timedelta

from datenbank import DATENBANK_PFAD, einrichten, verbindung
from konten import jetzt, zeit_text
from mail import STATUS_PFAD, imap_verbinden, postfaecher_lesen, regeln_lesen, status_lesen
from verschluesselung import schluessel_pruefen, verschluesseln

SPERRDATEI = DATENBANK_PFAD.parent / "mail.lock"
MAX_MAILS = 20                                # höchstens so viele Mails je Postfach und Durchlauf
MAX_BYTES = 200_000                           # von jeder Mail nur so viel lesen (reicht für Betreff und Text)
NACH_FEHLER_WARTEN = timedelta(minutes=15)    # nach einem Fehler erst später wieder anmelden
VERLAUF = 20                                  # so viele Meldungen bleiben für den Verlauf (Teil 15c)
EINZELN_BIS = 3                               # mehr Mails einer Regel auf einmal: nur eine Sammel-Mitteilung
ZEITLIMIT_ABHOLEN = 30                        # Teil 22: Sekunden je Schritt am Mailserver (im Browser bleiben es 8)
FEHLER_BIS_MITTEILUNG = 2                     # Teil 22: erst beim 2. Fehler hintereinander eine Mitteilung
ZEITFORMAT = "%Y-%m-%d %H:%M:%S"


def sperre_holen():
    datei = open(SPERRDATEI, "w")
    try:
        fcntl.flock(datei, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        datei.close()
        return None
    return datei


def status_schreiben(status):
    neu = STATUS_PFAD.with_suffix(".neu")
    neu.write_text(json.dumps(status, ensure_ascii=False), encoding="utf-8")
    os.replace(neu, STATUS_PFAD)


def mail_lesen(roh):
    """Betreff, Absender und Text einer Mail. Defekte Mails liefern so viel wie möglich."""
    nachricht = email.message_from_bytes(roh, policy=email.policy.default)
    betreff = str(nachricht.get("Subject", "") or "")
    von = str(nachricht.get("From", "") or "")
    text = ""
    try:
        teil = nachricht.get_body(preferencelist=("plain", "html"))
        if teil is not None:
            text = teil.get_content()
            if teil.get_content_type() == "text/html":
                text = re.sub(r"(?is)<(script|style).*?</\1>", " ", text)
                text = html.unescape(re.sub(r"<[^>]+>", " ", text))
    except (LookupError, ValueError, KeyError, AttributeError):
        pass                              # unbekannter Zeichensatz o. Ä.: nur der Betreff zählt
    return betreff, von, re.sub(r"\s+", " ", text)


def gefundene_schlagwoerter(schlagwoerter, betreff, text):
    inhalt = (betreff + " " + text).casefold()
    return [s for s in schlagwoerter if s.casefold() in inhalt]


def faehigkeiten(imap):
    """Was der Server kann. Nach der Anmeldung neu fragen, vorher nennen manche Server nicht alles."""
    typ, daten = imap.capability()
    return set(daten[0].decode(errors="replace").upper().split()) if typ == "OK" and daten else set()


def verschieben(imap, kann, uid, ordner):
    """Verschiebt eine Mail (MOVE, RFC 6851). Ohne MOVE: kopieren, markieren und nur diese eine Mail entfernen."""
    ziel = '"' + ordner.replace("\\", "\\\\").replace('"', '\\"') + '"'
    if "MOVE" in kann:
        typ, _ = imap.uid("MOVE", uid, ziel)
        return typ == "OK"
    if "UIDPLUS" not in kann:
        return False                      # sonst könnte EXPUNGE auch andere markierte Mails entfernen
    typ, _ = imap.uid("COPY", uid, ziel)
    if typ != "OK":
        return False
    imap.uid("STORE", uid, "+FLAGS.SILENT", "(\\Deleted)")
    typ, _ = imap.uid("EXPUNGE", uid)
    return typ == "OK"


def postfach_bearbeiten(p, regeln):
    """Gibt eine Liste von Meldungen zurück: [{"regel": r, "betreff": ..., "gefunden": [...]}]"""
    meldungen = []
    imap = imap_verbinden(p, ZEITLIMIT_ABHOLEN)
    try:
        kann = faehigkeiten(imap)
        if imap.select("INBOX")[0] != "OK":
            raise ValueError("Der Posteingang lässt sich nicht öffnen.")
        erledigt = set()
        for r in regeln:
            for absender in r["absender"]:
                typ, daten = imap.uid("SEARCH", "FROM", '"' + absender + '"')
                if typ != "OK":
                    raise ValueError("Die Suche im Posteingang ist fehlgeschlagen.")
                for uid in daten[0].split()[:MAX_MAILS]:
                    uid = uid.decode()
                    if uid in erledigt or len(erledigt) >= MAX_MAILS:
                        continue
                    typ, teile = imap.uid("FETCH", uid, f"(BODY.PEEK[]<0.{MAX_BYTES}>)")
                    roh = next((t[1] for t in teile if isinstance(t, tuple)), None) if typ == "OK" else None
                    if roh is None:
                        continue
                    betreff, von, text = mail_lesen(roh)
                    if absender not in von.lower():
                        continue          # die Suche des Servers war ungenauer als gedacht
                    erledigt.add(uid)
                    if not verschieben(imap, kann, uid, r["zielordner"]):
                        raise ValueError("Verschieben in den Zielordner hat nicht geklappt.")
                    meldungen.append({"regel": r, "betreff": betreff[:200],
                                      "gefunden": gefundene_schlagwoerter(r["schlagwoerter"], betreff, text)})
    finally:
        try:
            imap.logout()
        except (OSError, imaplib.IMAP4.error):
            pass
    return meldungen


def mitteilung_text(r, gefunden):
    teile = [r["text"]] if r["text"] else []
    if gefunden:
        teile.append("gefunden: " + ", ".join(gefunden))
    return " · ".join(teile) or "Neue Mail"


def senden(r, text):
    from push import an_konto_senden   # erst hier: braucht pywebpush
    for konto_id in r["empfaenger"]:
        an_konto_senden(konto_id, r["name"], text, r["website"])


def melden(meldungen):
    """Mitteilungen für die Mails einer Regel. Bei vielen auf einmal (z. B. alte Mails beim ersten Mal) nur eine."""
    r = meldungen[0]["regel"]
    if len(meldungen) <= EINZELN_BIS:
        for m in meldungen:
            senden(r, mitteilung_text(r, m["gefunden"]))
    else:
        gefunden = [s for s in r["schlagwoerter"] if any(s in m["gefunden"] for m in meldungen)]
        senden(r, mitteilung_text({**r, "text": f"{len(meldungen)} neue Mails"}, gefunden))
    for m in meldungen:
        merken(m)


def merken(meldung):
    """Meldung für den Verlauf speichern (Teil 15c zeigt ihn an)."""
    r = meldung["regel"]
    text = mitteilung_text(r, meldung["gefunden"])
    with verbindung() as v:
        konten = {k["id"] for k in v.execute("SELECT id FROM konten")}
        empfaenger = [k for k in r["empfaenger"] if k in konten]
        if not empfaenger:
            return
        v.execute(
            "INSERT INTO eintraege (id, art, inhalt, geaendert_am, geaendert_von, geloescht) VALUES (?, 'mailmeldung', ?, ?, ?, 0)",
            (secrets.token_hex(16), verschluesseln({"regel": r["name"], "betreff": meldung["betreff"],
                                                    "text": text, "website": r["website"], "empfaenger": empfaenger}),
             zeit_text(jetzt()), empfaenger[0]))
        # nur die neuesten Meldungen behalten
        v.execute("DELETE FROM eintraege WHERE art = 'mailmeldung' AND id NOT IN"
                  " (SELECT id FROM eintraege WHERE art = 'mailmeldung' ORDER BY geaendert_am DESC, rowid DESC LIMIT ?)",
                  (VERLAUF,))


def fehler_melden(p, regeln, text):
    """Einmalige Mitteilung, wenn ein Postfach nicht mehr geht (nicht jede Minute)."""
    from push import an_konto_senden
    empfaenger = sorted({k for r in regeln for k in r["empfaenger"]})
    for konto_id in empfaenger:
        an_konto_senden(konto_id, "Mail-Benachrichtigungen", f"Problem mit {p['benutzer']}: {text}"[:200])

def fehler_merken(p, eigene, vorher, zeit, text):
    """Teil 22: Fehler festhalten. Eine Mitteilung kommt erst, wenn es auch beim nächsten Versuch nicht klappt."""
    if vorher.get("ok", True):
        nr = 1
    else:
        nr = vorher.get("fehler_nr", FEHLER_BIS_MITTEILUNG) + 1
    if nr == FEHLER_BIS_MITTEILUNG:
        fehler_melden(p, eigene, text)
    return {"zeit": zeit, "ok": False, "text": text, "gemeldet": vorher.get("gemeldet", 0), "fehler_nr": nr}


def hauptprogramm():
    sperre = sperre_holen()
    if sperre is None:
        return 0                          # der letzte Durchlauf läuft noch
    try:
        with verbindung() as v:
            postfaecher = postfaecher_lesen(v)
            regeln = [r for r in regeln_lesen(v) if r["aktiv"]]
        alt = status_lesen()
        status = {}
        jetzt_ = datetime.now().replace(microsecond=0)
        for p in postfaecher:
            eigene = [r for r in regeln if r["postfach"] == p["id"]]
            vorher = alt.get(p["id"]) or {}
            if not eigene:
                continue
            if (not vorher.get("ok", True) and vorher.get("fehler_nr", FEHLER_BIS_MITTEILUNG) >= FEHLER_BIS_MITTEILUNG
                    and jetzt_ - datetime.strptime(vorher["zeit"], ZEITFORMAT) < NACH_FEHLER_WARTEN):
                status[p["id"]] = vorher  # nach einem Fehler nicht jede Minute neu anmelden
                continue
            try:
                meldungen = postfach_bearbeiten(p, eigene)
            except ValueError as e:
                status[p["id"]] = fehler_merken(p, eigene, vorher, jetzt_.strftime(ZEITFORMAT), str(e))
                print(f"Postfach {p['id'][:6]}: Fehler {status[p['id']]['fehler_nr']}: {e}", flush=True)
                continue
            except Exception as e:        # unerwartet: festhalten, die anderen Postfächer trotzdem bearbeiten
                status[p["id"]] = fehler_merken(p, eigene, vorher, jetzt_.strftime(ZEITFORMAT),
                                                f"Unerwarteter Fehler ({type(e).__name__})")
                print(f"Postfach {p['id'][:6]}: unerwarteter Fehler {status[p['id']]['fehler_nr']}"
                      f" {type(e).__name__}: {e}", flush=True)
                continue
            for r in eigene:
                von_regel = [m for m in meldungen if m["regel"]["id"] == r["id"]]
                if von_regel:
                    melden(von_regel)
            status[p["id"]] = {"zeit": jetzt_.strftime(ZEITFORMAT), "ok": True, "text": "",
                               "gemeldet": vorher.get("gemeldet", 0) + len(meldungen)}
            if meldungen:
                print(f"Postfach {p['id'][:6]}: {len(meldungen)} Mail(s) gemeldet und verschoben", flush=True)
        status_schreiben(status)
        return 0
    finally:
        sperre.close()


if __name__ == "__main__":
    einrichten()
    schluessel_pruefen()
    sys.exit(hauptprogramm())
