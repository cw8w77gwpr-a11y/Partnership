"use strict";

// Vorhersage der nächsten Perioden und der fruchtbaren Tage.
// Rechnet nur im Browser mit den eingetragenen Periodentagen (Grundlagen: teil_05_vorueberlegungen.md).

const STANDARD_ZYKLUS = 28;      // NHS: Durchschnitt etwa 28 Tage
const STANDARD_DAUER = 5;        // NHS: meist etwa 5 Tage
const NORMAL_MIN = 24;           // FIGO 2018: normale Zykluslänge 24–38 Tage
const NORMAL_MAX = 38;
const PLAUSIBEL_MIN = 18;        // kürzere/längere Abstände gelten als Eingabefehler
const PLAUSIBEL_MAX = 45;        // bzw. vergessene Periode und zählen nicht
const ANZAHL_ZYKLEN = 6;         // die letzten 6 Zyklen zählen
const LUECKE_ERLAUBT = 2;        // 1 vergessener Tag trennt keine Periode
const SPANNE_MINDESTENS = 2;     // Spanne mindestens 2 Tage vor und nach der Vorhersage
const VORHERSAGEN = 3;           // so viele kommende Perioden werden angezeigt
const EISPRUNG_FRUEH = 16;       // NHS: Eisprung bis Periode etwa 10–16 Tage
const EISPRUNG_SPAET = 10;

function tagNummer(text) {
    const [jahr, monat, tag] = text.split("-").map(Number);
    return Date.UTC(jahr, monat - 1, tag) / 86400000;
}

function textAusNummer(nummer) {
    return new Date(nummer * 86400000).toISOString().slice(0, 10);
}

function kurzDatum(nummer) {
    return new Date(nummer * 86400000).toLocaleDateString("de-DE", {
        day: "numeric", month: "long", timeZone: "UTC",
    });
}

function zeitraumText(von, bis) {
    return von === bis ? kurzDatum(von) : kurzDatum(von) + " bis " + kurzDatum(bis);
}

function median(werte) {
    const sortiert = [...werte].sort((a, b) => a - b);
    const mitte = Math.floor(sortiert.length / 2);
    return sortiert.length % 2 ? sortiert[mitte] : Math.round((sortiert[mitte - 1] + sortiert[mitte]) / 2);
}

// Fasst einzelne Tage zu Perioden zusammen: [{start, ende}] als Tagnummern
function periodenBilden(tage) {
    const nummern = [...tage].map(tagNummer).sort((a, b) => a - b);
    const perioden = [];
    for (const n of nummern) {
        const letzte = perioden[perioden.length - 1];
        if (letzte && n - letzte.ende <= LUECKE_ERLAUBT) {
            letzte.ende = n;
        } else {
            perioden.push({ start: n, ende: n });
        }
    }
    return perioden;
}

function fuellen(menge, von, bis, abHeute) {
    for (let n = Math.max(von, abHeute); n <= bis; n++) {
        menge.add(textAusNummer(n));
    }
}

function vorhersageBerechnen(tage, heuteText) {
    const heute = tagNummer(heuteText);
    const ergebnis = {
        periode: new Set(), spanne: new Set(), fruchtbar: new Set(),
        text: "", spanneText: "", fruchtbarText: "", grundlage: "",
    };
    const perioden = periodenBilden(tage);
    if (perioden.length === 0) {
        ergebnis.text = "Noch keine Periode eingetragen.";
        ergebnis.grundlage = "Sobald der erste Tag einer Periode eingetragen ist, erscheint hier die Vorhersage.";
        return ergebnis;
    }

    // Zykluslängen aus den letzten Perioden, unplausible Abstände weglassen
    const zyklen = [];
    for (let i = 1; i < perioden.length; i++) {
        const abstand = perioden[i].start - perioden[i - 1].start;
        if (abstand >= PLAUSIBEL_MIN && abstand <= PLAUSIBEL_MAX) {
            zyklen.push(abstand);
        }
    }
    const letzteZyklen = zyklen.slice(-ANZAHL_ZYKLEN);
    const genugDaten = letzteZyklen.length >= 2;
    const zyklus = genugDaten ? median(letzteZyklen) : STANDARD_ZYKLUS;
    const kuerzester = genugDaten ? Math.min(...letzteZyklen) : NORMAL_MIN;
    const laengster = genugDaten ? Math.max(...letzteZyklen) : NORMAL_MAX;

    // Dauer: nur abgeschlossene Perioden (die letzte kann noch laufen)
    const dauern = perioden.slice(0, -1).map((p) => p.ende - p.start + 1).slice(-ANZAHL_ZYKLEN);
    const dauer = dauern.length >= 2 ? median(dauern) : STANDARD_DAUER;

    const letzte = perioden[perioden.length - 1];
    const vorSpanne = Math.max(zyklus - kuerzester, SPANNE_MINDESTENS);
    const nachSpanne = Math.max(laengster - zyklus, SPANNE_MINDESTENS);

    // Läuft die letzte Periode vermutlich noch (gestern eingetragen, heute noch nicht)?
    // Teil 16: bis zur üblichen Dauer "voraussichtlich", die 2 Tage danach nur "möglich"
    const nochMoeglich = heute - letzte.ende <= 1 && heute - letzte.start < dauer + LUECKE_ERLAUBT;
    const laeuft = nochMoeglich && (tage.has(heuteText) || heute - letzte.start < dauer);
    if (nochMoeglich) {
        fuellen(ergebnis.periode, letzte.ende + 1, letzte.start + dauer - 1, heute);
        fuellen(ergebnis.spanne, Math.max(letzte.ende + 1, letzte.start + dauer),
            letzte.start + dauer - 1 + LUECKE_ERLAUBT, heute);
    }

    for (let k = 1; k <= VORHERSAGEN; k++) {
        const start = letzte.start + k * zyklus;
        fuellen(ergebnis.periode, start, start + dauer - 1, heute);
        fuellen(ergebnis.spanne, start - vorSpanne, start + dauer - 1 + nachSpanne, heute);
    }
    for (const tag of ergebnis.periode) {
        ergebnis.spanne.delete(tag);
    }
    for (const tag of tage) {
        ergebnis.periode.delete(tag);
        ergebnis.spanne.delete(tag);
    }

    // Text zur nächsten Periode
    const naechsterStart = letzte.start + zyklus;
    if (laeuft) {
        ergebnis.text = (tage.has(heuteText) ? "Periode läuft, Tag " : "Periode läuft vermutlich noch, Tag ")
            + (heute - letzte.start + 1) + ".";
    } else if (naechsterStart > heute) {
        const tageBis = naechsterStart - heute;
        ergebnis.text = "Nächste Periode voraussichtlich " + zeitraumText(naechsterStart, naechsterStart + dauer - 1)
            + (tageBis === 1 ? " (ab morgen)." : " (in " + tageBis + " Tagen).");
    } else if (naechsterStart === heute) {
        ergebnis.text = "Periode voraussichtlich ab heute.";
    } else {
        const ueber = heute - naechsterStart;
        ergebnis.text = "Periode wäre seit " + ueber + (ueber === 1 ? " Tag" : " Tagen") + " fällig.";
    }
    if (!laeuft) {
        ergebnis.spanneText = "Möglich: " + zeitraumText(naechsterStart - vorSpanne,
            naechsterStart + dauer - 1 + nachSpanne) + ".";
    }

    // Fruchtbare Tage: nur mit eigenen Daten, nur für den nächsten Zyklus,
    // nicht während eine Periode überfällig ist (dann ist der Zyklus unklar)
    const ueberfaellig = !laeuft && naechsterStart <= heute;
    if (genugDaten && !ueberfaellig) {
        const von = naechsterStart - EISPRUNG_FRUEH;
        const bis = naechsterStart - EISPRUNG_SPAET;
        fuellen(ergebnis.fruchtbar, von, bis, heute);
        for (const tag of tage) {
            ergebnis.fruchtbar.delete(tag);
        }
        ergebnis.fruchtbarText = bis >= heute
            ? "Fruchtbare Tage, grob geschätzt: " + zeitraumText(Math.max(von, heute), bis)
            : "";
    } else if (!genugDaten) {
        ergebnis.fruchtbarText = "Fruchtbare Tage: erst ab 2 eingetragenen Zyklen.";
    }

    ergebnis.grundlage = genugDaten
        ? "Grundlage: " + letzteZyklen.length + " Zyklen, meist " + zyklus + " Tage"
          + (kuerzester === laengster ? "" : " (" + kuerzester + " bis " + laengster + ")")
          + ", Periode meist " + dauer + " Tage."
        : "Noch zu wenig eigene Daten: gerechnet mit 28 Tagen Zyklus und " + dauer
          + " Tagen Periode, Spanne 24 bis 38 Tage.";
    return ergebnis;
}
