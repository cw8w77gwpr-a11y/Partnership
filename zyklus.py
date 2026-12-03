"""Zyklus-Stand für einen Tag, für die Mitteilungen auf dem Server (Teil 7b).

Rechnet genauso wie static/vorhersage.js (gleiche Werte, gleiche Regeln).
Wer dort etwas ändert, muss es hier auch ändern.
"""
from datetime import date

STANDARD_ZYKLUS = 28
STANDARD_DAUER = 5
PLAUSIBEL_MIN = 18
PLAUSIBEL_MAX = 45
ANZAHL_ZYKLEN = 6
LUECKE_ERLAUBT = 2
EISPRUNG_FRUEH = 16
EISPRUNG_SPAET = 10
NORMAL_MIN = 24           # Teil 19: wie vorhersage.js, für den ersten möglichen Tag
SPANNE_MINDESTENS = 2

def median(werte):
    sortiert = sorted(werte)
    mitte = len(sortiert) // 2
    if len(sortiert) % 2:
        return sortiert[mitte]
    # wie Math.round in vorhersage.js: .5 wird aufgerundet
    return (sortiert[mitte - 1] + sortiert[mitte] + 1) // 2


def perioden_bilden(tage):
    """Fasst Tage (Texte "2026-11-30") zu Perioden zusammen: [[start, ende]] als Tagnummern."""
    perioden = []
    for n in sorted(date.fromisoformat(t).toordinal() for t in tage):
        if perioden and n - perioden[-1][1] <= LUECKE_ERLAUBT:
            perioden[-1][1] = n
        else:
            perioden.append([n, n])
    return perioden


def stand(tage, heute):
    """Gibt zurück, was heute ist. tage: Liste von Datumstexten, heute: date."""
    h = heute.toordinal()
    perioden = perioden_bilden(tage)
    if not perioden:
        return {"art": "keine_daten"}

    zyklen = [b[0] - a[0] for a, b in zip(perioden, perioden[1:])
              if PLAUSIBEL_MIN <= b[0] - a[0] <= PLAUSIBEL_MAX]
    letzte_zyklen = zyklen[-ANZAHL_ZYKLEN:]
    genug_daten = len(letzte_zyklen) >= 2
    zyklus = median(letzte_zyklen) if genug_daten else STANDARD_ZYKLUS

    dauern = [p[1] - p[0] + 1 for p in perioden[:-1]][-ANZAHL_ZYKLEN:]
    dauer = median(dauern) if len(dauern) >= 2 else STANDARD_DAUER

    start, ende = perioden[-1]
    naechster_start = start + zyklus
    ergebnis = {"zyklustag": h - start + 1, "heute_eingetragen": heute.isoformat() in tage}
    # Teil 19: Datum der nächsten Periode und erster möglicher Tag (Beginn der gepunkteten Spanne)
    kuerzester = min(letzte_zyklen) if genug_daten else NORMAL_MIN
    vor_spanne = max(zyklus - kuerzester, SPANNE_MINDESTENS)
    ergebnis["naechster_start"] = date.fromordinal(naechster_start).isoformat()
    ergebnis["moeglich_ab"] = date.fromordinal(naechster_start - vor_spanne).isoformat()

    # Teil 16: nach der üblichen Dauer nur noch "möglich", dann gilt die normale Meldung
    noch_moeglich = h - ende <= 1 and h - start < dauer + LUECKE_ERLAUBT
    if noch_moeglich and (ergebnis["heute_eingetragen"] or h - start < dauer):
        ergebnis.update(art="periode", periodentag=h - start + 1)
    elif naechster_start > h:
        ergebnis.update(art="vorher", tage_bis=naechster_start - h)
    elif naechster_start == h:
        ergebnis.update(art="ab_heute")
    else:
        ergebnis.update(art="ueberfaellig", tage_ueber=h - naechster_start)

    ueberfaellig = ergebnis["art"] in ("ab_heute", "ueberfaellig")
    ergebnis["fruchtbar"] = (
        genug_daten and not ueberfaellig
        and naechster_start - EISPRUNG_FRUEH <= h <= naechster_start - EISPRUNG_SPAET
        and not ergebnis["heute_eingetragen"]
    )
    return ergebnis


def ist_neuer_periodenbeginn(tage, datum_text):
    """True, wenn datum_text der erste Tag einer neuen Periode ist, die nach allen anderen liegt."""
    andere = [t for t in tage if t != datum_text]
    if not andere:
        return True
    n = date.fromisoformat(datum_text).toordinal()
    juengster = max(date.fromisoformat(t).toordinal() for t in andere)
    return n - juengster > LUECKE_ERLAUBT
