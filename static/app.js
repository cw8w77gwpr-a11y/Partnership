"use strict";

// ---------- Hilfsfunktionen ----------

async function api(pfad, daten, wartezeit = 8000) {   // Teil 15: Wartezeit wählbar
    const optionen = { credentials: "same-origin", headers: {} };
    if (daten !== undefined) {
        optionen.method = "POST";
        optionen.headers["Content-Type"] = "application/json";
        optionen.body = JSON.stringify(daten);
    }
    optionen.signal = AbortSignal.timeout(wartezeit);   // danach gilt: keine Verbindung
    let antwort;
    try {
        antwort = await fetch(pfad, optionen);
    } catch (e) {
        return { ok: false, status: 0, inhalt: { fehler: "Keine Verbindung zum Server." } };
    }
    let inhalt = {};
    try {
        inhalt = await antwort.json();
    } catch (e) {
        // keine JSON-Antwort
    }
    return { ok: antwort.ok, status: antwort.status, inhalt: inhalt };
}

function zeige(name) {
    for (const ansicht of document.querySelectorAll("main")) {
        ansicht.classList.toggle("versteckt", ansicht.id !== "ansicht-" + name);
    }
    // Teil 20: Home-Knopf überall außer auf der Startseite, und nur wenn angemeldet
    const ohneHome = ["start", "einrichtung", "anmelden"].includes(name);
    document.getElementById("knopf-home").classList.toggle("versteckt", ohneHome);
}

function meldung(formular, text, istFehler) {
    const feld = formular.querySelector(".meldung");
    if (!feld) {
        return;   // Formular ohne eigene Meldungszeile (z. B. Frage des Tages)
    }
    feld.textContent = text;
    feld.classList.toggle("fehler", Boolean(istFehler));
}

function formularDaten(formular) {
    return Object.fromEntries(new FormData(formular).entries());
}

function wert(id) {
    return document.getElementById(id).value;
}

const ROLLEN = { besitzerin: "Hauptkonto", partner: "Partnerkonto" };
let aktuellesKonto = null;

// ---------- Emoji-Auswahl ----------

const EMOJIS = [
    "🌸", "🌙", "☀️", "🌈", "🦋", "🐱", "🐶", "🦊",
    "🐻", "🐼", "🐨", "🦄", "🍓", "🍒", "🌻", "🌵",
    "🍀", "⭐", "🔥", "💜", "🎸", "📚", "☕", "🚲",
];

function emojiSetzen(auswahl, emoji) {
    document.getElementById(auswahl.dataset.ziel).value = emoji;
    for (const knopf of auswahl.querySelectorAll("button")) {
        knopf.setAttribute("aria-pressed", String(knopf.textContent === emoji));
    }
}

for (const auswahl of document.querySelectorAll(".emoji-auswahl")) {
    for (const emoji of EMOJIS) {
        const knopf = document.createElement("button");
        knopf.type = "button";
        knopf.className = "emoji-knopf";
        knopf.textContent = emoji;
        knopf.setAttribute("aria-pressed", "false");
        knopf.addEventListener("click", () => emojiSetzen(auswahl, emoji));
        auswahl.appendChild(knopf);
    }
}

// ---------- Angemeldetes Konto anzeigen ----------

function kontoAnzeigen(konto) {
    aktuellesKonto = konto;
    document.getElementById("profil-emoji").textContent = konto.emoji;
    document.getElementById("profil-name").textContent = konto.benutzername;
    document.getElementById("start-name").textContent = konto.benutzername;
    document.getElementById("start-rolle").textContent = ROLLEN[konto.rolle] || konto.rolle;
    document.getElementById("menue-emoji").textContent = konto.emoji;
    document.getElementById("kopfzeile").classList.remove("versteckt");
    speicherSchreiben("konto", konto);
}

function abgemeldet() {
    aktuellesKonto = null;
    speicherLoeschen("konto");
    speicherLoeschen("tage");
    speicherLoeschen("meilensteine");      // Teil 13a
    if (window.caches) {
        caches.delete("partnership-bilder");   // Teil 13b: gemerkte Bilder der Meilensteine
    }
    eintraegeVergessen();                  // Teil 12
    document.getElementById("kopfzeile").classList.add("versteckt");
    zeige("anmelden");
}

// ---------- Einrichtung ----------

document.getElementById("form-einrichtung").addEventListener("submit", async (ereignis) => {
    ereignis.preventDefault();
    const formular = ereignis.target;
    const daten = {};
    for (const rolle of ["besitzerin", "partner"]) {
        const bezeichnung = ROLLEN[rolle];
        if (!wert(rolle + "-emoji")) {
            meldung(formular, bezeichnung + ": Bitte ein Emoji auswählen.", true);
            return;
        }
        if (wert(rolle + "-passwort") !== wert(rolle + "-wiederholen")) {
            meldung(formular, bezeichnung + ": Die Passwörter stimmen nicht überein.", true);
            return;
        }
        daten[rolle] = {
            benutzername: wert(rolle + "-benutzername"),
            emoji: wert(rolle + "-emoji"),
            passwort: wert(rolle + "-passwort"),
        };
    }
    const ergebnis = await api("/api/einrichtung", daten);
    if (ergebnis.ok || ergebnis.status === 409) {
        formular.reset();
        zeige("anmelden");
        meldung(document.getElementById("form-anmelden"),
            ergebnis.ok ? "Einrichtung abgeschlossen. Bitte anmelden." : ergebnis.inhalt.fehler);
    } else {
        meldung(formular, ergebnis.inhalt.fehler || "Einrichtung fehlgeschlagen.", true);
    }
});

// ---------- Anmelden und Abmelden ----------

document.getElementById("form-anmelden").addEventListener("submit", async (ereignis) => {
    ereignis.preventDefault();
    const formular = ereignis.target;
    const ergebnis = await api("/api/anmelden", formularDaten(formular));
    if (ergebnis.ok) {
        // Seite neu laden, damit nichts vom vorher angemeldeten Konto stehen bleibt
        // (ausgeklappte Infotexte, Kategorien, gewählter Tag usw.)
        location.reload();
    } else {
        meldung(formular, ergebnis.inhalt.fehler || "Anmelden fehlgeschlagen.", true);
    }
});

document.getElementById("knopf-abmelden").addEventListener("click", async () => {
    await warteschlangeSenden();
    await eintraegeUebertragen();          // Teil 12
    const ergebnis = await api("/api/abmelden", {});
    const feld = document.getElementById("abmelden-meldung");
    if (ergebnis.status === 0) {
        feld.textContent = "Abmelden geht nur mit Verbindung zum Server.";
        return;
    }
    feld.textContent = "";
    abgemeldet();
});

// ---------- Einstellungen ----------

// Öffnet eine Ansicht der Einstellungen mit frisch ausgefüllten Feldern
function menueOeffnen(name) {
    for (const formular of document.querySelectorAll("#ansicht-" + name + " form")) {
        formular.reset();
        meldung(formular, "");
    }
    if (name === "emoji") {
        emojiSetzen(document.querySelector("#form-emoji .emoji-auswahl"), aktuellesKonto.emoji);
    }
    if (name === "zugang") {
        document.getElementById("neuer-benutzername").value = aktuellesKonto.benutzername;
    }
    zeige(name);
}

document.getElementById("knopf-profil").addEventListener("click", () => menueOeffnen("einstellungen"));

for (const knopf of document.querySelectorAll("[data-oeffne]")) {
    knopf.addEventListener("click", () => menueOeffnen(knopf.dataset.oeffne));
}

function nachAenderung(formular, ergebnis, erfolgText) {
    if (ergebnis.status === 401) {
        abgemeldet();
    } else if (ergebnis.ok) {
        if (ergebnis.inhalt.konto) {
            kontoAnzeigen(ergebnis.inhalt.konto);
        }
        meldung(formular, erfolgText);
    } else {
        meldung(formular, ergebnis.inhalt.fehler || "Speichern fehlgeschlagen.", true);
    }
}

document.getElementById("form-emoji").addEventListener("submit", async (ereignis) => {
    ereignis.preventDefault();
    const formular = ereignis.target;
    const ergebnis = await api("/api/konto/emoji", formularDaten(formular));
    nachAenderung(formular, ergebnis, "Gespeichert.");
});

document.getElementById("form-benutzername").addEventListener("submit", async (ereignis) => {
    ereignis.preventDefault();
    const formular = ereignis.target;
    const ergebnis = await api("/api/konto/benutzername", formularDaten(formular));
    formular.elements.aktuelles_passwort.value = "";
    nachAenderung(formular, ergebnis, "Gespeichert.");
});

document.getElementById("form-passwort").addEventListener("submit", async (ereignis) => {
    ereignis.preventDefault();
    const formular = ereignis.target;
    const daten = formularDaten(formular);
    if (daten.neues_passwort !== daten.wiederholen) {
        meldung(formular, "Die neuen Passwörter stimmen nicht überein.", true);
        return;
    }
    const ergebnis = await api("/api/konto/passwort", {
        aktuelles_passwort: daten.aktuelles_passwort,
        neues_passwort: daten.neues_passwort,
    });
    formular.reset();
    nachAenderung(formular, ergebnis, "Passwort geändert. Andere Geräte sind jetzt abgemeldet.");
});

// ---------- Start ----------

(async () => {
    const einrichtung = await api("/api/einrichtung");
    if (einrichtung.status === 0) {
        // Keine Verbindung: mit dem zuletzt gespeicherten Stand weitermachen
        const konto = await speicherLesen("konto");
        if (konto) {
            kontoAnzeigen(konto);
            zeige("start");
            kalenderStarten();
        } else {
            zeige("anmelden");
            meldung(document.getElementById("form-anmelden"), "Keine Verbindung zum Server.", true);
        }
        return;
    }
    if (einrichtung.ok && einrichtung.inhalt.noetig) {
        zeige("einrichtung");
        return;
    }
    const ergebnis = await api("/api/ich");
    if (ergebnis.ok) {
        kontoAnzeigen(ergebnis.inhalt.konto);
        zeige("start");
        kalenderStarten();
    } else {
        abgemeldet();
    }
})();
// ---------- App: Service Worker anmelden ----------

if ("serviceWorker" in navigator) {
    navigator.serviceWorker.register("/sw.js");
}
