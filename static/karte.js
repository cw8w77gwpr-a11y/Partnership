"use strict";

// Teil 14: Orte der Meilensteine auf der Weltkarte.
// Ortsliste (GeoNames) und Karte (Natural Earth) liegen auf eurem Server, es geht nichts nach außen.
// Nutzt api() und abgemeldet() aus app.js.

// ---------- Teil 14a: Ort im Meilenstein-Formular wählen ----------

let kartenOrt = null;                  // gewählter Ort: { id, name, land, lat, lon }
let kartenSucheTimer = null;
let kartenSucheStand = 0;              // nur die Antwort auf die letzte Eingabe zählt

function landName(code) {
    try {
        return new Intl.DisplayNames(["de"], { type: "region" }).of(code);
    } catch (e) {
        return code;                   // älterer Browser: nur das Kürzel, z. B. "DE"
    }
}

function ortText(ort) {
    return ort.name + ", " + landName(ort.land);
}

function kartenTrefferLeeren() {
    document.getElementById("meilenstein-karte-treffer").replaceChildren();
}

function kartenOrtSetzen(ort) {
    kartenOrt = ort;
    document.getElementById("meilenstein-karte-gewaehlt").classList.toggle("versteckt", ort === null);
    document.getElementById("meilenstein-karte-name").textContent = ort ? "🌍 " + ortText(ort) : "";
    document.getElementById("meilenstein-karte-suche").value = "";
    kartenTrefferLeeren();
}

async function kartenSuchen() {
    const eingabe = document.getElementById("meilenstein-karte-suche").value;
    const stand = ++kartenSucheStand;
    if (eingabe.trim().length < 2) {
        kartenTrefferLeeren();
        return;
    }
    const ergebnis = await api("/api/orte?q=" + encodeURIComponent(eingabe));
    if (stand !== kartenSucheStand) {
        return;                        // inzwischen weitergetippt
    }
    const liste = document.getElementById("meilenstein-karte-treffer");
    liste.replaceChildren();
    if (ergebnis.status === 401) {
        abgemeldet();
        return;
    }
    if (!ergebnis.ok) {
        const zeile = document.createElement("li");
        zeile.className = "hinweis";
        zeile.textContent = ergebnis.status === 0 ? "Suchen geht nur mit Verbindung." : (ergebnis.inhalt.fehler || "Suche fehlgeschlagen.");
        liste.appendChild(zeile);
        return;
    }
    if (ergebnis.inhalt.orte.length === 0) {
        const zeile = document.createElement("li");
        zeile.className = "hinweis";
        zeile.textContent = "Nichts gefunden. Die Liste enthält Orte ab etwa 1000 Einwohnern.";
        liste.appendChild(zeile);
        return;
    }
    for (const ort of ergebnis.inhalt.orte) {
        const zeile = document.createElement("li");
        const knopf = document.createElement("button");
        knopf.type = "button";
        knopf.className = "zweitrangig karte-treffer-knopf";
        knopf.textContent = ort.name + (ort.original ? " (" + ort.original + ")" : "") + ", " + landName(ort.land)
            + (ort.einwohner ? " · " + ort.einwohner.toLocaleString("de-DE") + " Einw." : "");
        knopf.addEventListener("click", () => kartenOrtSetzen({ id: ort.id, name: ort.name, land: ort.land, lat: ort.lat, lon: ort.lon }));
        zeile.appendChild(knopf);
        liste.appendChild(zeile);
    }
}

const kartenSucheFeld = document.getElementById("meilenstein-karte-suche");
kartenSucheFeld.addEventListener("input", () => {
    clearTimeout(kartenSucheTimer);
    kartenSucheTimer = setTimeout(kartenSuchen, 300);
});
kartenSucheFeld.addEventListener("keydown", (ereignis) => {
    if (ereignis.key === "Enter") {
        ereignis.preventDefault();     // Enter soll suchen, nicht den Meilenstein speichern
        clearTimeout(kartenSucheTimer);
        kartenSuchen();
    }
});
document.getElementById("meilenstein-karte-entfernen").addEventListener("click", () => kartenOrtSetzen(null));
// ---------- Teil 14b: Kartenansicht ----------
// Die Karte ist ein SVG: x = Länge + 180 (0 bis 360), y = 90 - Breite (0 bis 180).
// Verschieben mit einem Finger oder der Maus, Zoomen mit zwei Fingern, dem Mausrad oder + und −.

const SVG_NS = "http://www.w3.org/2000/svg";
const KARTE_BREITE = 360;
const KARTE_HOEHE = 180;
const KARTE_MIN_BREITE = 4;            // stärkster Zoom: 4 Längengrade sichtbar
const PUNKT_PIXEL = 7;                 // Punktgröße auf dem Bildschirm, unabhängig vom Zoom

let weltDaten = null;                  // Ländergrenzen, einmal geladen
let kartenAusschnitt = { x: 0, y: 0, b: KARTE_BREITE };   // sichtbarer Teil, Höhe immer b / 2
let kartenOrte = [];                   // [{ ort, meilensteine: [...] }]
let kartenAuswahl = null;              // ID des angetippten Ortes
const kartenZeiger = new Map();        // aktive Finger bzw. Maus: pointerId -> { x, y }
let kartenGeste = null;

function kartenSvg() {
    return document.getElementById("weltkarte-svg");
}

function kartenMeldung(text, istFehler) {
    const feld = document.getElementById("weltkarte-meldung");
    feld.textContent = text;
    feld.classList.toggle("fehler", Boolean(istFehler));
}

// Pixel pro Kartenkoordinate (die Karte ist immer doppelt so breit wie hoch)
function kartenMassstab() {
    return kartenSvg().clientWidth / kartenAusschnitt.b;
}

function kartenAusschnittSetzen(x, y, b) {
    b = Math.min(KARTE_BREITE, Math.max(KARTE_MIN_BREITE, b));
    const h = b / 2;
    kartenAusschnitt = {
        x: Math.min(KARTE_BREITE - b, Math.max(0, x)),
        y: Math.min(KARTE_HOEHE - h, Math.max(0, y)),
        b: b,
    };
    kartenSvg().setAttribute("viewBox", kartenAusschnitt.x + " " + kartenAusschnitt.y + " " + b + " " + h);
    if (kartenSvg().clientWidth === 0) {
        return;                        // Ansicht gerade nicht zu sehen
    }
    // Punkte bleiben beim Zoomen gleich groß
    const r = PUNKT_PIXEL / kartenMassstab();
    for (const punkt of document.querySelectorAll("#weltkarte-punkte circle")) {
        punkt.setAttribute("r", punkt.classList.contains("gewaehlt") ? r * 1.5 : r);
    }
}

// Um den Bildschirmpunkt (px, py) zoomen; faktor > 1 heißt näher heran
function kartenZoomen(faktor, px, py) {
    const m = kartenMassstab();
    const kx = kartenAusschnitt.x + px / m;
    const ky = kartenAusschnitt.y + py / m;
    const b = Math.min(KARTE_BREITE, Math.max(KARTE_MIN_BREITE, kartenAusschnitt.b / faktor));
    const verhaeltnis = b / kartenAusschnitt.b;
    kartenAusschnittSetzen(kx - (kx - kartenAusschnitt.x) * verhaeltnis, ky - (ky - kartenAusschnitt.y) * verhaeltnis, b);
}

// Ausschnitt so wählen, dass alle Punkte zu sehen sind
function kartenAllesZeigen() {
    if (kartenOrte.length === 0) {
        kartenAusschnittSetzen(0, 0, KARTE_BREITE);
        return;
    }
    const xs = kartenOrte.map((o) => o.ort.lon + 180);
    const ys = kartenOrte.map((o) => 90 - o.ort.lat);
    const rand = 6;
    const b = Math.max(30, Math.max(...xs) - Math.min(...xs) + 2 * rand, 2 * (Math.max(...ys) - Math.min(...ys) + 2 * rand));
    const mx = (Math.max(...xs) + Math.min(...xs)) / 2;
    const my = (Math.max(...ys) + Math.min(...ys)) / 2;
    kartenAusschnittSetzen(mx - b / 2, my - b / 4, b);
}

function kartenOrtZeigen(id) {
    const eintrag = kartenOrte.find((o) => o.ort.id === id);
    if (!eintrag) {
        return;
    }
    const b = Math.min(kartenAusschnitt.b, 30);
    kartenAusschnittSetzen(eintrag.ort.lon + 180 - b / 2, 90 - eintrag.ort.lat - b / 4, b);
}

function kartenOrteSammeln() {
    const nachId = new Map();
    for (const m of meilensteine) {
        if (!m.karte) {
            continue;
        }
        if (!nachId.has(m.karte.id)) {
            nachId.set(m.karte.id, { ort: m.karte, meilensteine: [] });
        }
        nachId.get(m.karte.id).meilensteine.push(m);
    }
    kartenOrte = [...nachId.values()].sort((a, b) => a.ort.name.localeCompare(b.ort.name, "de"));
}

function kartenLaenderZeichnen() {
    const gruppe = document.getElementById("weltkarte-laender");
    gruppe.replaceChildren();
    for (const land of weltDaten) {
        const pfad = document.createElementNS(SVG_NS, "path");
        pfad.setAttribute("d", land.d);
        gruppe.appendChild(pfad);
    }
}

function kartenPunkteZeichnen() {
    const gruppe = document.getElementById("weltkarte-punkte");
    gruppe.replaceChildren();
    for (const eintrag of kartenOrte) {
        const punkt = document.createElementNS(SVG_NS, "circle");
        punkt.setAttribute("cx", eintrag.ort.lon + 180);
        punkt.setAttribute("cy", 90 - eintrag.ort.lat);
        punkt.classList.toggle("gewaehlt", eintrag.ort.id === kartenAuswahl);
        const titel = document.createElementNS(SVG_NS, "title");
        titel.textContent = ortText(eintrag.ort);
        punkt.appendChild(titel);
        gruppe.appendChild(punkt);
    }
    if (kartenAuswahl !== null) {      // der gewählte Punkt liegt obenauf
        const gewaehlt = gruppe.querySelector("circle.gewaehlt");
        if (gewaehlt) {
            gruppe.appendChild(gewaehlt);
        }
    }
}

// Unter der Karte: die Meilensteine am gewählten Ort, sonst alle Orte
function kartenListeZeichnen() {
    const kopf = document.getElementById("weltkarte-liste-kopf");
    const liste = document.getElementById("weltkarte-liste");
    const zurueck = document.getElementById("weltkarte-alle-orte");
    liste.replaceChildren();
    document.getElementById("weltkarte-leer").classList.toggle("versteckt", kartenOrte.length > 0);
    const gewaehlt = kartenOrte.find((o) => o.ort.id === kartenAuswahl);
    zurueck.classList.toggle("versteckt", !gewaehlt);
    if (gewaehlt) {
        kopf.textContent = "🌍 " + ortText(gewaehlt.ort);
        for (const m of gewaehlt.meilensteine) {
            const zeile = document.createElement("li");
            const datum = document.createElement("span");
            datum.className = "zeitstrahl-datum";
            datum.textContent = meilensteinZeit(m) + " ";
            const titel = document.createElement("strong");
            titel.textContent = m.titel;
            zeile.append(datum, titel);
            liste.appendChild(zeile);
        }
        return;
    }
    kopf.textContent = kartenOrte.length > 0 ? "Eure Orte" : "";
    for (const eintrag of kartenOrte) {
        const zeile = document.createElement("li");
        const knopf = document.createElement("button");
        knopf.type = "button";
        knopf.className = "zweitrangig karte-treffer-knopf";
        const anzahl = eintrag.meilensteine.length;
        knopf.textContent = ortText(eintrag.ort) + " · " + anzahl + (anzahl === 1 ? " Meilenstein" : " Meilensteine");
        knopf.addEventListener("click", () => {
            kartenOrtWaehlen(eintrag.ort.id);
            kartenOrtZeigen(eintrag.ort.id);
        });
        zeile.appendChild(knopf);
        liste.appendChild(zeile);
    }
}

function kartenOrtWaehlen(id) {
    kartenAuswahl = id;
    kartenPunkteZeichnen();
    kartenListeZeichnen();
    kartenAusschnittSetzen(kartenAusschnitt.x, kartenAusschnitt.y, kartenAusschnitt.b);   // Punktgrößen
}

async function weltLaden() {
    if (weltDaten !== null) {
        return true;
    }
    let antwort;
    try {
        antwort = await fetch("/karte/welt.json", { credentials: "same-origin" });
    } catch (e) {
        kartenMeldung("Die Karte wird beim ersten Öffnen mit Verbindung geladen und ist danach auch offline da.", true);
        return false;
    }
    if (antwort.status === 401) {
        abgemeldet();
        return false;
    }
    if (!antwort.ok) {
        let text = "Die Karte konnte nicht geladen werden.";
        try {
            text = (await antwort.json()).fehler || text;
        } catch (e) {
            // keine JSON-Antwort
        }
        kartenMeldung(text, true);
        return false;
    }
    weltDaten = await antwort.json();
    kartenLaenderZeichnen();
    return true;
}

async function weltkarteOeffnen() {
    kartenMeldung("");
    kartenAuswahl = null;
    await meilensteineLaden();         // aus meilensteine.js: online frisch, offline der letzte Stand
    if (document.getElementById("knopf-neuer-meilenstein").disabled) {
        kartenMeldung("Offline: Du siehst den zuletzt geladenen Stand.");
    }
    kartenOrteSammeln();
    kartenPunkteZeichnen();
    kartenListeZeichnen();
    await weltLaden();
    kartenAllesZeigen();
}

// ---- Gesten ----

function kartenPunktImSvg(ereignis) {
    const rahmen = kartenSvg().getBoundingClientRect();
    return { x: ereignis.clientX - rahmen.left, y: ereignis.clientY - rahmen.top };
}

function kartenGesteBeginnen() {
    const punkte = [...kartenZeiger.values()];
    kartenGeste = {
        start: { ...kartenAusschnitt },
        punkte: punkte.map((p) => ({ ...p })),
        abstand: punkte.length === 2 ? Math.hypot(punkte[0].x - punkte[1].x, punkte[0].y - punkte[1].y) : 0,
        bewegt: kartenGeste ? kartenGeste.bewegt : false,
    };
}

const weltkarteSvg = kartenSvg();

weltkarteSvg.addEventListener("pointerdown", (ereignis) => {
    try {
        weltkarteSvg.setPointerCapture(ereignis.pointerId);   // Finger darf beim Verschieben die Karte verlassen
    } catch (e) {
        // ohne geht es auch
    }
    kartenZeiger.set(ereignis.pointerId, kartenPunktImSvg(ereignis));
    if (kartenZeiger.size === 1) {
        kartenGeste = null;
    }
    kartenGesteBeginnen();
});

weltkarteSvg.addEventListener("pointermove", (ereignis) => {
    if (!kartenZeiger.has(ereignis.pointerId)) {
        return;
    }
    kartenZeiger.set(ereignis.pointerId, kartenPunktImSvg(ereignis));
    const punkte = [...kartenZeiger.values()];
    const m = weltkarteSvg.clientWidth / kartenGeste.start.b;
    if (punkte.length === 1) {
        const dx = punkte[0].x - kartenGeste.punkte[0].x;
        const dy = punkte[0].y - kartenGeste.punkte[0].y;
        if (Math.abs(dx) + Math.abs(dy) > 6) {
            kartenGeste.bewegt = true;
        }
        kartenAusschnittSetzen(kartenGeste.start.x - dx / m, kartenGeste.start.y - dy / m, kartenGeste.start.b);
    } else if (punkte.length === 2 && kartenGeste.abstand > 0) {
        kartenGeste.bewegt = true;
        const abstand = Math.hypot(punkte[0].x - punkte[1].x, punkte[0].y - punkte[1].y);
        const b = Math.min(KARTE_BREITE, Math.max(KARTE_MIN_BREITE, kartenGeste.start.b * kartenGeste.abstand / abstand));
        // Der Punkt der Karte zwischen den Fingern bleibt zwischen den Fingern
        const alt = { x: (kartenGeste.punkte[0].x + kartenGeste.punkte[1].x) / 2, y: (kartenGeste.punkte[0].y + kartenGeste.punkte[1].y) / 2 };
        const jetzt = { x: (punkte[0].x + punkte[1].x) / 2, y: (punkte[0].y + punkte[1].y) / 2 };
        const kx = kartenGeste.start.x + alt.x / m;
        const ky = kartenGeste.start.y + alt.y / m;
        const m2 = weltkarteSvg.clientWidth / b;
        kartenAusschnittSetzen(kx - jetzt.x / m2, ky - jetzt.y / m2, b);
    }
});

// Angetippt: Ort dort wählen. Liegen dort mehrere Punkte übereinander, erst näher heranzoomen.
function kartenTippen(p) {
    const m = kartenMassstab();
    const nah = kartenOrte
        .map((o) => ({
            id: o.ort.id,
            abstand: Math.hypot((o.ort.lon + 180 - kartenAusschnitt.x) * m - p.x, (90 - o.ort.lat - kartenAusschnitt.y) * m - p.y),
        }))
        .filter((o) => o.abstand <= PUNKT_PIXEL * 2)
        .sort((a, b) => a.abstand - b.abstand);
    if (nah.length > 1 && kartenAusschnitt.b > KARTE_MIN_BREITE) {
        kartenZoomen(3, p.x, p.y);
        return;
    }
    kartenOrtWaehlen(nah.length > 0 ? nah[0].id : null);
}

function kartenZeigerEnde(ereignis) {
    if (!kartenZeiger.has(ereignis.pointerId)) {
        return;
    }
    kartenZeiger.delete(ereignis.pointerId);
    if (kartenZeiger.size === 0) {
        if (!kartenGeste.bewegt && ereignis.type === "pointerup") {
            kartenTippen(kartenPunktImSvg(ereignis));   // kurz angetippt, nicht verschoben
        }
        kartenGeste = null;
    } else {
        kartenGesteBeginnen();         // ein Finger bleibt liegen: ab hier verschieben
    }
}

weltkarteSvg.addEventListener("pointerup", kartenZeigerEnde);
weltkarteSvg.addEventListener("pointercancel", kartenZeigerEnde);

weltkarteSvg.addEventListener("wheel", (ereignis) => {
    ereignis.preventDefault();
    const p = kartenPunktImSvg(ereignis);
    kartenZoomen(ereignis.deltaY < 0 ? 1.25 : 0.8, p.x, p.y);
}, { passive: false });

document.getElementById("weltkarte-naeher").addEventListener("click", () => kartenZoomen(1.6, weltkarteSvg.clientWidth / 2, weltkarteSvg.clientHeight / 2));
document.getElementById("weltkarte-weiter").addEventListener("click", () => kartenZoomen(1 / 1.6, weltkarteSvg.clientWidth / 2, weltkarteSvg.clientHeight / 2));
document.getElementById("weltkarte-alles").addEventListener("click", kartenAllesZeigen);
document.getElementById("weltkarte-alle-orte").addEventListener("click", () => kartenOrtWaehlen(null));

for (const knopf of document.querySelectorAll('[data-oeffne="weltkarte"]')) {
    knopf.addEventListener("click", weltkarteOeffnen);
}

// Nach dem Drehen des Handys passt die Punktgröße wieder
window.addEventListener("resize", () => kartenAusschnittSetzen(kartenAusschnitt.x, kartenAusschnitt.y, kartenAusschnitt.b));
