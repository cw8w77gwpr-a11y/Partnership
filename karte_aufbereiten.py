"""Einmalig: Ortsliste und Weltkarte für Teil 14 aufbereiten.

Aufruf:  python karte_aufbereiten.py <cities1000.txt> <ne_50m_admin_0_countries.geojson>

Schreibt in den Ordner der Datenbank (normalerweise /var/lib/partnership):
- orte.db    Orte ab 1000 Einwohnern aus GeoNames (CC BY 4.0) mit Suchnamen
- welt.json  Ländergrenzen aus Natural Earth (gemeinfrei), vereinfacht
"""
import json
import os
import re
import sqlite3
import sys
from pathlib import Path

from orte import ORTE_PFAD, WELT_PFAD, normalisieren

LATEINISCH = re.compile(r"^[A-Za-zÀ-ɏ'’ .\-]+$")   # Namen in anderen Schriften (z. B. Kyrillisch) weglassen
MINDESTABSTAND = 0.15                              # Grad: dichtere Punkte der Grenzen weglassen


def orte_schreiben(quelle):
    neu = ORTE_PFAD.with_suffix(".neu")
    neu.unlink(missing_ok=True)
    db = sqlite3.connect(neu)
    db.executescript("""
        CREATE TABLE orte (id INTEGER PRIMARY KEY, name TEXT, land TEXT, lat REAL, lon REAL, einwohner INTEGER);
        CREATE TABLE namen (schluessel TEXT, rang INTEGER, ort_id INTEGER, anzeige TEXT);
    """)
    anzahl = 0
    with open(quelle, encoding="utf-8") as datei:
        for zeile in datei:
            f = zeile.rstrip("\n").split("\t")
            if len(f) < 19:
                continue
            ort_id, name, ascii_name, andere = int(f[0]), f[1], f[2], f[3]
            db.execute("INSERT INTO orte VALUES (?, ?, ?, ?, ?, ?)",
                       (ort_id, name, f[8], float(f[4]), float(f[5]), int(f[14] or 0)))
            namen = {}                                   # (Suchschlüssel, Anzeige) -> Rang
            for n in (name, ascii_name):
                namen.setdefault((normalisieren(n), name), 0)
            for n in andere.split(","):                  # andere Namen, z. B. "Mailand" für Milano
                # Abkürzungen ("MUC") und klein geschriebene Umschriften weglassen
                if len(n) >= 3 and not n.isupper() and n[:1].isupper() and LATEINISCH.match(n):
                    namen.setdefault((normalisieren(n), n), 1)
            for wort in re.split(r"[ \-]+", name)[1:]:  # "York" findet auch "New York"
                if len(wort) >= 3:
                    namen.setdefault((normalisieren(wort), name), 2)
            db.executemany("INSERT INTO namen VALUES (?, ?, ?, ?)",
                           [(s, r, ort_id, a) for (s, a), r in namen.items() if s])
            anzahl += 1
    db.execute("CREATE INDEX namen_schluessel ON namen (schluessel)")
    db.commit()
    db.close()
    os.replace(neu, ORTE_PFAD)
    print(f"{anzahl} Orte nach {ORTE_PFAD} geschrieben.")


def welt_schreiben(quelle):
    daten = json.loads(Path(quelle).read_text(encoding="utf-8"))
    laender = []
    for land in daten["features"]:
        geometrie = land["geometry"]
        flaechen = geometrie["coordinates"] if geometrie["type"] == "MultiPolygon" else [geometrie["coordinates"]]
        pfad = []
        for flaeche in flaechen:
            for ring in flaeche:
                punkte, letzter = [], None
                for lon, lat in ring:
                    # Kartenkoordinaten: x = Länge + 180 (0 bis 360), y = 90 - Breite (0 bis 180)
                    x, y = round(lon + 180, 1), round(90 - lat, 1)
                    if letzter is None or abs(x - letzter[0]) + abs(y - letzter[1]) >= MINDESTABSTAND:
                        punkte.append((x, y))
                        letzter = (x, y)
                if len(punkte) >= 3:
                    pfad.append("M" + " ".join(f"{x:g} {y:g}" for x, y in punkte) + "Z")
        if pfad:
            laender.append({"land": land["properties"].get("ISO_A2_EH", ""), "d": "".join(pfad)})
    neu = WELT_PFAD.with_suffix(".neu")
    neu.write_text(json.dumps(laender, separators=(",", ":")), encoding="utf-8")
    os.replace(neu, WELT_PFAD)
    print(f"{len(laender)} Länder nach {WELT_PFAD} geschrieben ({WELT_PFAD.stat().st_size // 1024} KB).")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("Aufruf: python karte_aufbereiten.py <cities1000.txt> <ne_50m_admin_0_countries.geojson>")
    orte_schreiben(sys.argv[1])
    welt_schreiben(sys.argv[2])
