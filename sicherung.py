"""Sicherung aufs NAS (Teil 8): Einstellungen über die App, Arbeit über den Timer.

Der Timer partnership-nas.timer startet dieses Skript jede Minute. Es
- erledigt die Knöpfe "Verbindung testen" und "Jetzt sichern" aus der App,
- sichert einmal am Tag zur eingestellten Uhrzeit,
- schickt bei einer fehlgeschlagenen geplanten Sicherung eine Mitteilung an beide Konten.

Die App selbst darf das NAS nicht einhängen (NoNewPrivileges im Dienst partnership.service).
Darum trägt sie nur eine Anfrage in die Einstellungen ein, die dieses Skript abholt.

Eingehängt wird über das root-Hilfsskript /usr/local/sbin/partnership-nfs.
"""
import fcntl
import gzip
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timedelta
from pathlib import Path

from flask import Blueprint, jsonify

from datenbank import DATENBANK_PFAD, verbindung
from einstellungen import einstellungen_lesen, einstellungen_schreiben
from konten import aktuelles_konto, fehler, json_daten, nur_json_von_eigener_seite

PROGRAMM = Path(__file__).resolve().parent
MOUNTPUNKT = Path(os.environ.get("PARTNERSHIP_NAS_MOUNT", "/mnt/partnership-nas"))
NFS_HELFER = os.environ.get("PARTNERSHIP_NFS_HELFER", "/usr/local/sbin/partnership-nfs")
SPERRDATEI = DATENBANK_PFAD.parent / "sicherung.lock"

# Schlägt die geplante Sicherung fehl: höchstens 3 Versuche am Tag, frühestens nach einer Stunde
MAX_VERSUCHE_PRO_TAG = 3
WIEDERHOLEN_NACH = timedelta(hours=1)
ZEITFORMAT = "%Y-%m-%d %H:%M:%S"

EINSTELLBARE_FELDER = (
    "push_kontakt",
    "sicherung_aktiv",
    "sicherung_server",
    "sicherung_freigabe",
    "sicherung_unterordner",
    "sicherung_uhrzeit",
    "sicherung_aufbewahrung_tage",
)

# Dieselben Regeln prüft auch das Hilfsskript partnership-nfs
SERVER_MUSTER = re.compile(r"^[A-Za-z0-9]([A-Za-z0-9.-]{0,251}[A-Za-z0-9])?$")
FREIGABE_MUSTER = re.compile(r"^/[A-Za-z0-9._/-]{0,250}$")
ORDNER_MUSTER = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$")
UHRZEIT_MUSTER = re.compile(r"^([01][0-9]|2[0-3]):[0-5][0-9]$")
EMAIL_MUSTER = re.compile(r"^[^@\s:]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)+$")


class SicherungsFehler(Exception):
    """Der Text ist für euch gedacht und erscheint in der App."""


# ---------------------------------------------------------------- Einstellungen prüfen

def einstellungen_pruefen(werte):
    """Gibt einen Fehlertext zurück oder None, wenn alles passt."""
    if werte["push_kontakt"] and not EMAIL_MUSTER.match(werte["push_kontakt"]):
        return "Die Kontakt-E-Mail sieht nicht wie eine E-Mail-Adresse aus."
    if not UHRZEIT_MUSTER.match(werte["sicherung_uhrzeit"]):
        return "Die Uhrzeit muss im Format HH:MM angegeben werden, z. B. 03:30."
    tage = werte["sicherung_aufbewahrung_tage"]
    if not tage.isdigit() or not 1 <= int(tage) <= 3650:
        return "Die Aufbewahrung muss eine Zahl zwischen 1 und 3650 Tagen sein."
    if werte["sicherung_server"] and not SERVER_MUSTER.match(werte["sicherung_server"]):
        return "Der NFS-Server darf nur eine IP-Adresse oder ein Rechnername sein."
    freigabe = werte["sicherung_freigabe"]
    if freigabe and (not FREIGABE_MUSTER.match(freigabe) or ".." in freigabe.split("/")):
        return "Die Freigabe muss mit / beginnen und darf nur Buchstaben, Ziffern, . _ - / enthalten."
    if not ORDNER_MUSTER.match(werte["sicherung_unterordner"]):
        return "Der Ordner darf nur Buchstaben, Ziffern, . _ - enthalten (kein /)."
    if werte["sicherung_aktiv"] == "1" and not (werte["sicherung_server"] and freigabe):
        return "Zum Einschalten werden NFS-Server und Freigabe benötigt."
    return None


def verbindung_eingetragen(werte):
    if not (werte["sicherung_server"] and werte["sicherung_freigabe"]):
        raise SicherungsFehler("NFS-Server und Freigabe sind noch nicht eingetragen.")
    text = einstellungen_pruefen(werte)
    if text:
        raise SicherungsFehler(text)


# ---------------------------------------------------------------- Einhängen

def helfer(*argumente):
    try:
        ergebnis = subprocess.run(["sudo", "-n", NFS_HELFER, *argumente],
                                  capture_output=True, text=True, timeout=90)
    except subprocess.TimeoutExpired:
        raise SicherungsFehler("Das NAS hat nicht rechtzeitig geantwortet.")
    except OSError as e:
        raise SicherungsFehler(f"Hilfsskript konnte nicht gestartet werden: {e}")
    if ergebnis.returncode != 0:
        text = (ergebnis.stderr or ergebnis.stdout).strip()
        raise SicherungsFehler(text or f"Hilfsskript endete mit Code {ergebnis.returncode}.")
    return ergebnis.stdout.strip()


def einhaengen(werte):
    helfer("einhaengen", werte["sicherung_server"], werte["sicherung_freigabe"],
           werte["sicherung_unterordner"])
    return MOUNTPUNKT / werte["sicherung_unterordner"]


def aushaengen():
    try:
        helfer("aushaengen")
    except SicherungsFehler as e:
        print(f"Hinweis: Aushängen fehlgeschlagen: {e}", flush=True)


# ---------------------------------------------------------------- Sicherung

def datenbank_kopieren(ziel):
    """Saubere Kopie mit der Backup-Funktion von SQLite, dann prüfen."""
    if not DATENBANK_PFAD.is_file() or DATENBANK_PFAD.stat().st_size == 0:
        raise SicherungsFehler(f"{DATENBANK_PFAD} fehlt oder ist leer. Es wurde nichts gesichert und nichts gelöscht.")
    quelle = sqlite3.connect(f"file:{DATENBANK_PFAD}?mode=ro", uri=True, timeout=30)
    try:
        kopie = sqlite3.connect(ziel)
        try:
            quelle.backup(kopie)
            pruefung = kopie.execute("PRAGMA integrity_check").fetchone()[0]
            konten = kopie.execute("SELECT count(*) FROM konten").fetchone()[0]
        finally:
            kopie.close()
    finally:
        quelle.close()
    if pruefung != "ok":
        raise SicherungsFehler(f"Die Kopie ist beschädigt: {pruefung}")
    if konten < 1:
        raise SicherungsFehler("In der Kopie gibt es keine Konten. Es wurde nichts gesichert und nichts gelöscht.")


def ablegen(quelle, ziel):
    """Erst unter anderem Namen schreiben, dann umbenennen: nie eine halbe Datei mit richtigem Namen."""
    teil = ziel.with_name(ziel.name + ".teil")
    shutil.copyfile(quelle, teil)
    os.replace(teil, ziel)


def alte_sicherungen_loeschen(ordner, tage):
    grenze = time.time() - int(tage) * 86400
    geloescht = 0
    for muster in ("partnership_*.db.gz", "partnership_*.code.bundle"):
        for datei in ordner.glob(muster):
            if datei.stat().st_mtime < grenze:
                datei.unlink()
                geloescht += 1
    return geloescht


def sicherung_durchfuehren(werte):
    verbindung_eingetragen(werte)
    zeit = datetime.now().strftime("%Y-%m-%d_%H-%M")
    with tempfile.TemporaryDirectory(dir=DATENBANK_PFAD.parent) as arbeit:
        arbeit = Path(arbeit)
        datenbank_kopieren(arbeit / "partnership.db")
        with open(arbeit / "partnership.db", "rb") as roh, gzip.open(arbeit / "partnership.db.gz", "wb") as gepackt:
            shutil.copyfileobj(roh, gepackt)
        # Programm-Code samt Git-Verlauf (die geheimen Schlüssel liegen in /etc/partnership, nicht hier)
        git = subprocess.run(
            ["git", "-c", f"safe.directory={PROGRAMM}", "-C", str(PROGRAMM),
             "bundle", "create", str(arbeit / "code.bundle"), "--all"],
            capture_output=True, text=True, timeout=120,
        )
        if git.returncode != 0:
            raise SicherungsFehler(f"Code konnte nicht gesichert werden: {git.stderr.strip()}")

        ordner = einhaengen(werte)
        try:
            ablegen(arbeit / "partnership.db.gz", ordner / f"partnership_{zeit}.db.gz")
            ablegen(arbeit / "code.bundle", ordner / f"partnership_{zeit}.code.bundle")
            geloescht = alte_sicherungen_loeschen(ordner, werte["sicherung_aufbewahrung_tage"])
        finally:
            aushaengen()
    return f"partnership_{zeit}", geloescht


def verbindung_testen(werte):
    verbindung_eingetragen(werte)
    ordner = einhaengen(werte)
    try:
        testdatei = ordner / ".partnership_schreibtest"
        testdatei.write_text("Test\n")
        testdatei.unlink()
        frei_gb = shutil.disk_usage(ordner).free / 1024 ** 3
        anzahl = len(list(ordner.glob("partnership_*.db.gz")))
        return (f"Verbindung in Ordnung: Ordner {werte['sicherung_unterordner']} beschreibbar, "
                f"{frei_gb:.1f} GB frei, {anzahl} Sicherung(en) vorhanden.")
    finally:
        aushaengen()


# ---------------------------------------------------------------- Zeitplan

def zeit_lesen(text):
    try:
        return datetime.strptime(text, ZEITFORMAT)
    except ValueError:
        return None


def faellig(werte, jetzt):
    if werte["sicherung_aktiv"] != "1":
        return False
    stunde, minute = (int(t) for t in werte["sicherung_uhrzeit"].split(":"))
    geplant = jetzt.replace(hour=stunde, minute=minute, second=0, microsecond=0)
    if jetzt < geplant:
        return False
    letzter_erfolg = zeit_lesen(werte["sicherung_letzter_erfolg"])
    if letzter_erfolg and letzter_erfolg >= geplant:
        return False
    heute = jetzt.strftime("%Y-%m-%d")
    if werte["sicherung_versuche_datum"] == heute and int(werte["sicherung_versuche_anzahl"] or 0) >= MAX_VERSUCHE_PRO_TAG:
        return False
    letzter_versuch = zeit_lesen(werte["sicherung_letzter_versuch"])
    if letzter_versuch and letzter_versuch >= geplant and jetzt - letzter_versuch < WIEDERHOLEN_NACH:
        return False
    return True


def fehler_melden(text):
    """Mitteilung an beide Konten, wenn eine geplante Sicherung fehlschlägt."""
    from push import an_konto_senden   # erst hier: push.py braucht pywebpush, der Test ohne nicht
    with verbindung() as v:
        konten = v.execute("SELECT id FROM konten").fetchall()
    for konto in konten:
        an_konto_senden(konto["id"], "Sicherung fehlgeschlagen", str(text)[:200])


def sperre_holen():
    datei = open(SPERRDATEI, "w")
    try:
        fcntl.flock(datei, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        datei.close()
        return None
    return datei


def hauptprogramm():
    sperre = sperre_holen()
    if sperre is None:
        return 0   # läuft schon
    try:
        werte = einstellungen_lesen()
        jetzt = datetime.now().replace(microsecond=0)
        anfrage = werte["sicherung_anfrage"]

        if anfrage == "test":
            try:
                text = verbindung_testen(werte)
            except Exception as e:
                text = f"Verbindungstest fehlgeschlagen: {e}"
            einstellungen_schreiben({"sicherung_anfrage": "",
                                     "sicherung_test_ergebnis": f"{jetzt:%d.%m.%Y %H:%M}: {text}"})
            print(text, flush=True)
            return 0

        geplant = False
        if anfrage != "jetzt":
            if not faellig(werte, jetzt):
                return 0
            geplant = True
            heute = jetzt.strftime("%Y-%m-%d")
            anzahl = int(werte["sicherung_versuche_anzahl"] or 0) if werte["sicherung_versuche_datum"] == heute else 0
            einstellungen_schreiben({"sicherung_versuche_datum": heute, "sicherung_versuche_anzahl": anzahl + 1})

        einstellungen_schreiben({"sicherung_anfrage": "",
                                 "sicherung_letzter_versuch": jetzt.strftime(ZEITFORMAT),
                                 "sicherung_letztes_ergebnis": "läuft …"})
        try:
            name, geloescht = sicherung_durchfuehren(werte)
        except Exception as e:
            print(f"FEHLER bei der Sicherung: {e}", flush=True)
            einstellungen_schreiben({"sicherung_letztes_ergebnis": f"{jetzt:%d.%m.%Y %H:%M}: Fehler: {e}"})
            if geplant:
                fehler_melden(e)
            return 1
        text = f"{jetzt:%d.%m.%Y %H:%M}: Erfolgreich: {name}, {geloescht} alte Datei(en) gelöscht"
        print(text, flush=True)
        einstellungen_schreiben({"sicherung_letzter_erfolg": datetime.now().strftime(ZEITFORMAT),
                                 "sicherung_letztes_ergebnis": text})
        return 0
    finally:
        sperre.close()


# ---------------------------------------------------------------- Seite in der App

bp = Blueprint("sicherung", __name__, url_prefix="/api/sicherung")
bp.before_request(nur_json_von_eigener_seite)


def angemeldet():
    with verbindung() as v:
        return aktuelles_konto(v) is not None


def stand_als_json():
    werte = einstellungen_lesen()
    antwort = {name: werte[name] for name in EINSTELLBARE_FELDER}
    for name in ("sicherung_anfrage", "sicherung_test_ergebnis", "sicherung_letztes_ergebnis"):
        antwort[name] = werte[name]
    return antwort


@bp.get("")
def anzeigen():
    if not angemeldet():
        return fehler("Nicht angemeldet.", 401)
    return jsonify(stand_als_json())


@bp.post("")
def speichern():
    if not angemeldet():
        return fehler("Nicht angemeldet.", 401)
    daten = json_daten()
    neue = {}
    for name in EINSTELLBARE_FELDER:
        wert = daten.get(name, "")
        if name == "sicherung_aktiv":
            wert = "1" if wert is True else "0"
        elif not isinstance(wert, str):
            return fehler("Ungültige Angabe.", 400)
        neue[name] = wert.strip()
    text = einstellungen_pruefen(neue)
    if text:
        return fehler(text, 400)
    einstellungen_schreiben(neue)
    return jsonify(stand_als_json())


@bp.post("/anfrage")
def anfrage():
    if not angemeldet():
        return fehler("Nicht angemeldet.", 401)
    art = json_daten().get("art")
    if art not in ("test", "jetzt"):
        return fehler("Ungültige Anfrage.", 400)
    werte = einstellungen_lesen()
    if not (werte["sicherung_server"] and werte["sicherung_freigabe"]):
        return fehler("Bitte zuerst NFS-Server und Freigabe eintragen und speichern.", 400)
    einstellungen_schreiben({"sicherung_anfrage": art})
    return jsonify(stand_als_json())


if __name__ == "__main__":
    from verschluesselung import schluessel_pruefen
    from datenbank import einrichten
    einrichten()
    schluessel_pruefen()
    sys.exit(hauptprogramm())
