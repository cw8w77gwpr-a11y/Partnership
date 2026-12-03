"use strict";

// Kalender mit Periodentagen. Nutzt api(), aktuellesKonto und abgemeldet() aus app.js.

const MONATE = [
    "Januar", "Februar", "März", "April", "Mai", "Juni",
    "Juli", "August", "September", "Oktober", "November", "Dezember",
];

let periodenTage = new Set();      // enthält z. B. "2026-11-30"
let angezeigterMonat = new Date();
let gewaehlterTag = null;

function datumText(d) {
    const monat = String(d.getMonth() + 1).padStart(2, "0");
    const tag = String(d.getDate()).padStart(2, "0");
    return d.getFullYear() + "-" + monat + "-" + tag;
}

function ausText(text) {
    const [jahr, monat, tag] = text.split("-").map(Number);
    return new Date(jahr, monat - 1, tag);
}

// ---------- Laden, offline speichern und abgleichen ----------

function offlineHinweis(text) {
    const feld = document.getElementById("offline-hinweis");
    feld.textContent = text;
    feld.classList.toggle("versteckt", !text);
}

// Änderungen, die offline gemacht wurden, an den Server schicken.
// Gibt zurück, wie viele noch offen sind.
async function warteschlangeSenden() {
    const warteschlange = (await speicherLesen("warteschlange")) || [];
    while (warteschlange.length > 0) {
        const ergebnis = await api("/api/perioden/tag", warteschlange[0]);
        if (ergebnis.status === 0 || ergebnis.status === 401) {
            break;                       // offline oder abgemeldet: später nochmal
        }
        warteschlange.shift();           // erledigt oder vom Server abgelehnt
        if (ergebnis.ok) {
            periodenTage = new Set(ergebnis.inhalt.tage);
        }
        await speicherSchreiben("warteschlange", warteschlange);
    }
    return warteschlange.length;
}

// Teil 9: Alle Aufrufe von tageLaden() laufen nacheinander, nie gleichzeitig.
// Sonst könnten das automatische Aktualisieren und ein Klick auf "Ja/Nein" dieselbe Änderung doppelt schicken.
let tageLadenKette = Promise.resolve();

function tageLaden() {
    tageLadenKette = tageLadenKette.then(tageLadenEinmal, tageLadenEinmal);
    return tageLadenKette;
}

async function tageLadenEinmal() {
    const offen = await warteschlangeSenden();
    await eintraegeUebertragen();          // Teil 12: offline gemachte Tageseinträge
    const ergebnis = await api("/api/perioden");
    if (ergebnis.status === 401) {
        abgemeldet();
        return;
    }
    if (ergebnis.ok && offen === 0) {
        periodenTage = new Set(ergebnis.inhalt.tage);
        await speicherSchreiben("tage", [...periodenTage]);
        offlineHinweis("");
    } else {
        periodenTage = new Set((await speicherLesen("tage")) || []);
        offlineHinweis(ergebnis.ok ? "" : "Offline: Du siehst den zuletzt geladenen Stand.");
        if (offen > 0) {
            offlineHinweis("Offline: " + offen + (offen === 1 ? " Änderung wird" : " Änderungen werden")
                + " übertragen, sobald wieder Verbindung besteht.");
        }
    }
    kalenderZeichnen();
    heuteLaden();
    frageLaden();
}

// Teil 7b: Das Update für heute vom Server holen (wie die Mitteilung um 8 Uhr)
async function heuteLaden() {
    const box = document.getElementById("heute-box");
    const ergebnis = await api("/api/heute");
    if (!ergebnis.ok) {
        box.classList.add("versteckt");
        return;
    }
    // Teil 19: Zyklustag nur hier in der App, nicht mehr in der Mitteilung
    const zyklustag = ergebnis.inhalt.zyklustag;
    const zyklustagZeile = document.getElementById("heute-zyklustag");
    // Teil 20: Datum davor, z. B. "1. Dezember, Zyklustag 7"
    zyklustagZeile.textContent = ergebnis.inhalt.datum + (zyklustag ? ", Zyklustag " + zyklustag : "");
    zyklustagZeile.classList.remove("versteckt");
    document.getElementById("heute-text").textContent = ergebnis.inhalt.text;
    document.getElementById("heute-text").classList.toggle("versteckt", !ergebnis.inhalt.text);
    document.getElementById("heute-hinweis").textContent = ergebnis.inhalt.hinweis;
    box.classList.remove("versteckt");
}

async function kalenderStarten() {
    const heute = new Date();
    angezeigterMonat = new Date(heute.getFullYear(), heute.getMonth(), 1);
    gewaehlterTag = null;
    const istBesitzerin = aktuellesKonto.rolle === "besitzerin";
    document.getElementById("periode-knoepfe").classList.toggle("versteckt", !istBesitzerin);
    document.getElementById("nur-lesen").classList.toggle("versteckt", istBesitzerin);
    document.getElementById("tag-bereich").classList.add("versteckt");
    await tageLaden();
}

// Sobald das Gerät wieder online ist: offene Änderungen schicken und neu laden
window.addEventListener("online", () => {
    if (aktuellesKonto) {
        tageLaden();
    }
});

function kalenderZeichnen() {
    const jahr = angezeigterMonat.getFullYear();
    const monat = angezeigterMonat.getMonth();
    const heute = datumText(new Date());
    document.getElementById("monat-titel").textContent = MONATE[monat] + " " + jahr;
    const vorhersage = vorhersageBerechnen(periodenTage, heute);
    document.getElementById("vorhersage-text").textContent = vorhersage.text;
    document.getElementById("vorhersage-spanne").textContent = vorhersage.spanneText;
    document.getElementById("vorhersage-fruchtbar").textContent = vorhersage.fruchtbarText;
    document.getElementById("vorhersage-grundlage").textContent = vorhersage.grundlage;

    const feld = document.getElementById("kalender");
    feld.replaceChildren();
    const versatz = (new Date(jahr, monat, 1).getDay() + 6) % 7;   // Montag = 0
    for (let i = 0; i < versatz; i++) {
        feld.appendChild(document.createElement("span"));
    }
    const anzahlTage = new Date(jahr, monat + 1, 0).getDate();
    for (let tag = 1; tag <= anzahlTage; tag++) {
        const text = datumText(new Date(jahr, monat, tag));
        const periode = periodenTage.has(text);
        const knopf = document.createElement("button");
        knopf.type = "button";
        knopf.className = "tag";
        knopf.textContent = tag;
        knopf.classList.toggle("periode", periode);
        knopf.classList.toggle("vorhersage", vorhersage.periode.has(text));
        knopf.classList.toggle("spanne", vorhersage.spanne.has(text));
        knopf.classList.toggle("fruchtbar", vorhersage.fruchtbar.has(text));
        knopf.classList.toggle("heute", text === heute);
        knopf.classList.toggle("gewaehlt", text === gewaehlterTag);
        knopf.disabled = text > heute;
        knopf.setAttribute("aria-label", tag + ". " + MONATE[monat] + (periode ? ", Periode" : ""));
        knopf.addEventListener("click", () => tagWaehlen(text));
        feld.appendChild(knopf);
    }
    eintraegePeriodePruefen();
}

function tagWaehlen(text) {
    gewaehlterTag = text;
    const periode = periodenTage.has(text);
    document.getElementById("tag-titel").textContent = ausText(text).toLocaleDateString("de-DE", {
        weekday: "long", day: "numeric", month: "long",
    });
    document.getElementById("tag-status").textContent = periode ? "Periode" : "Keine Periode";
    for (const knopf of document.querySelectorAll("#periode-knoepfe button")) {
        knopf.setAttribute("aria-pressed", String((knopf.dataset.wahl === "ja") === periode));
    }
    document.getElementById("tag-meldung").textContent = "";
    document.getElementById("tag-bereich").classList.remove("versteckt");
    kalenderZeichnen();
    eintraegeLaden(text);
}

// Eintragen: sofort im Browser übernehmen, dann an den Server schicken (oder später)
for (const knopf of document.querySelectorAll("#periode-knoepfe button")) {
    knopf.addEventListener("click", async () => {
        if (!gewaehlterTag) {
            return;
        }
        const aenderung = { datum: gewaehlterTag, periode: knopf.dataset.wahl === "ja" };
        if (aenderung.periode) {
            periodenTage.add(aenderung.datum);
        } else {
            periodenTage.delete(aenderung.datum);
        }
        const warteschlange = (await speicherLesen("warteschlange")) || [];
        warteschlange.push(aenderung);
        await speicherSchreiben("warteschlange", warteschlange);
        await speicherSchreiben("tage", [...periodenTage]);
        tagWaehlen(gewaehlterTag);
        await tageLaden();
        const offen = ((await speicherLesen("warteschlange")) || []).length;
        document.getElementById("tag-meldung").textContent = offen === 0
            ? "Gespeichert."
            : "Auf diesem Gerät gespeichert, wird später übertragen.";
    });
}

document.getElementById("monat-zurueck").addEventListener("click", () => {
    angezeigterMonat = new Date(angezeigterMonat.getFullYear(), angezeigterMonat.getMonth() - 1, 1);
    kalenderZeichnen();
});

document.getElementById("monat-vor").addEventListener("click", () => {
    angezeigterMonat = new Date(angezeigterMonat.getFullYear(), angezeigterMonat.getMonth() + 1, 1);
    kalenderZeichnen();
});

document.getElementById("knopf-info").addEventListener("click", (ereignis) => {
    const knopf = ereignis.currentTarget;
    const offen = knopf.getAttribute("aria-expanded") === "true";
    knopf.setAttribute("aria-expanded", String(!offen));
    document.getElementById("vorhersage-info").classList.toggle("versteckt", offen);
});
// ---------- Teil 9: Automatisch aktualisieren ----------
// Alle 10 Sekunden, wenn die Startseite zu sehen ist, sowie beim Zurückkehren in die App
// und zur Startseite. Es werden nur die Daten neu geholt. Die Ansicht, der angezeigte Monat
// und ein gewählter Tag bleiben, wie sie sind.

const AKTUALISIEREN_SEKUNDEN = 10;
let aktualisierungLaeuft = false;

function startseiteSichtbar() {
    return aktuellesKonto !== null
        && document.visibilityState === "visible"
        && !document.getElementById("ansicht-start").classList.contains("versteckt");
}

async function aktualisieren() {
    if (aktualisierungLaeuft || !startseiteSichtbar()) {
        return;
    }
    aktualisierungLaeuft = true;
    try {
        await tageLaden();
        await eintraegeAktualisieren();
        if (gewaehlterTag) {
            // Falls der andere den gewählten Tag inzwischen geändert hat
            const periode = periodenTage.has(gewaehlterTag);
            document.getElementById("tag-status").textContent = periode ? "Periode" : "Keine Periode";
            for (const knopf of document.querySelectorAll("#periode-knoepfe button")) {
                knopf.setAttribute("aria-pressed", String((knopf.dataset.wahl === "ja") === periode));
            }
        }
    } finally {
        aktualisierungLaeuft = false;
    }
}

setInterval(aktualisieren, AKTUALISIEREN_SEKUNDEN * 1000);
document.addEventListener("visibilitychange", aktualisieren);
for (const knopf of document.querySelectorAll('[data-oeffne="start"]')) {
    knopf.addEventListener("click", aktualisieren);
}
