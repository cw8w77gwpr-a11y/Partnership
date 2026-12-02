"""Verwaltung von Partnership auf der Kommandozeile (Notfall-Werkzeug).

Aufruf (immer als Systembenutzer partnership):
    sudo -u partnership /opt/partnership/.venv/bin/python /opt/partnership/verwaltung.py BEFEHL

Befehle: konten-anzeigen, passwort-setzen
"""
import getpass
import sys

from werkzeug.security import generate_password_hash

from datenbank import einrichten, verbindung
from konten import jetzt, passwort_pruefen, zeit_text


def passwort_abfragen():
    while True:
        passwort = getpass.getpass("Neues Passwort: ")
        meldung = passwort_pruefen(passwort)
        if meldung:
            print(meldung)
            continue
        if getpass.getpass("Passwort wiederholen: ") != passwort:
            print("Die Passwörter stimmen nicht überein.")
            continue
        return passwort


def konten_anzeigen():
    with verbindung() as v:
        konten = v.execute(
            "SELECT benutzername, emoji, rolle, gesperrt_bis FROM konten ORDER BY rolle"
        ).fetchall()
    if not konten:
        print("Noch keine Konten. Die Einrichtung startet beim Öffnen der Website.")
    for k in konten:
        sperre = f", gesperrt bis {k['gesperrt_bis']}" if k["gesperrt_bis"] else ""
        print(f"{k['emoji']} {k['benutzername']} ({k['rolle']}{sperre})")


def passwort_setzen():
    benutzername = input("Benutzername: ").strip()
    passwort = passwort_abfragen()
    with verbindung() as v:
        geaendert = v.execute(
            "UPDATE konten SET passwort_hash = ?, sitzungs_version = sitzungs_version + 1,"
            " fehlversuche = 0, gesperrt_bis = NULL, geaendert_am = ? WHERE benutzername = ?",
            (generate_password_hash(passwort), zeit_text(jetzt()), benutzername),
        ).rowcount
    print("Passwort gesetzt, alle Geräte sind abgemeldet." if geaendert else "Kein Konto mit diesem Namen.")


BEFEHLE = {
    "konten-anzeigen": konten_anzeigen,
    "passwort-setzen": passwort_setzen,
}

if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in BEFEHLE:
        print(__doc__)
        sys.exit(1)
    einrichten()
    BEFEHLE[sys.argv[1]]()
