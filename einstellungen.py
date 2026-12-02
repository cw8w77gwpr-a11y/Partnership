"""Einstellungen der App in der Datenbank (Teil 8).

Alles, was nur für euren Haushalt gilt (NAS, E-Mail-Adresse), steht hier und nicht im Code.
So kann der Code später öffentlich auf GitHub liegen.
"""
from datenbank import verbindung

STANDARDWERTE = {
    "push_kontakt": "",
    "sicherung_aktiv": "0",
    "sicherung_server": "",
    "sicherung_freigabe": "",
    "sicherung_unterordner": "Partnership_Sicherung",
    "sicherung_uhrzeit": "03:30",
    "sicherung_aufbewahrung_tage": "30",
    # Ab hier schreibt nur sicherung.py bzw. die Knöpfe "Verbindung testen" und "Jetzt sichern"
    "sicherung_anfrage": "",
    "sicherung_test_ergebnis": "",
    "sicherung_letzter_erfolg": "",
    "sicherung_letzter_versuch": "",
    "sicherung_letztes_ergebnis": "",
    "sicherung_versuche_datum": "",
    "sicherung_versuche_anzahl": "0",
    # Teil 7c: Wurde der Fragen-Pool schon einmal geladen? (dann nie wieder, auch wenn ihr alles löscht)
    "fragen_pool_geladen": "0",
}


def einstellungen_lesen():
    with verbindung() as v:
        zeilen = v.execute("SELECT name, wert FROM einstellungen").fetchall()
    werte = dict(STANDARDWERTE)
    werte.update({z["name"]: z["wert"] for z in zeilen if z["name"] in werte})
    return werte


def einstellungen_schreiben(neue_werte):
    with verbindung() as v:
        for name, wert in neue_werte.items():
            if name not in STANDARDWERTE:
                raise KeyError(name)
            v.execute(
                "INSERT INTO einstellungen (name, wert) VALUES (?, ?) "
                "ON CONFLICT(name) DO UPDATE SET wert = excluded.wert",
                (name, str(wert)),
            )
