"use strict";

// Teil 8: Einstellungen > Sicherung und Server

const SICHERUNG_FELDER = {
    push_kontakt: "push-kontakt",
    sicherung_server: "sicherung-server",
    sicherung_freigabe: "sicherung-freigabe",
    sicherung_unterordner: "sicherung-unterordner",
    sicherung_uhrzeit: "sicherung-uhrzeit",
    sicherung_aufbewahrung_tage: "sicherung-tage",
};
let sicherungWarten = null;

function sicherungAnzeigen(stand) {
    for (const [name, id] of Object.entries(SICHERUNG_FELDER)) {
        document.getElementById(id).value = stand[name];
    }
    document.getElementById("sicherung-aktiv").checked = stand.sicherung_aktiv === "1";
    document.getElementById("sicherung-status").textContent = stand.sicherung_letztes_ergebnis
        || "Noch keine Sicherung.";
    document.getElementById("sicherung-test").textContent = stand.sicherung_test_ergebnis;
}

function anfrageMeldung(text, istFehler) {
    const feld = document.getElementById("sicherung-anfrage-meldung");
    feld.textContent = text;
    feld.classList.toggle("fehler", Boolean(istFehler));
}

async function sicherungLaden() {
    const ergebnis = await api("/api/sicherung");
    if (ergebnis.status === 401) {
        abgemeldet();
    } else if (ergebnis.ok) {
        sicherungAnzeigen(ergebnis.inhalt);
    }
    return ergebnis;
}

document.getElementById("form-sicherung").addEventListener("submit", async (ereignis) => {
    ereignis.preventDefault();
    const formular = ereignis.target;
    const daten = { sicherung_aktiv: document.getElementById("sicherung-aktiv").checked };
    for (const [name, id] of Object.entries(SICHERUNG_FELDER)) {
        daten[name] = document.getElementById(id).value;
    }
    const ergebnis = await api("/api/sicherung", daten);
    if (ergebnis.status === 401) {
        abgemeldet();
    } else if (ergebnis.ok) {
        sicherungAnzeigen(ergebnis.inhalt);
        meldung(formular, "Gespeichert.");
    } else {
        meldung(formular, ergebnis.inhalt.fehler || "Speichern fehlgeschlagen.", true);
    }
});

// Die Knöpfe tragen nur eine Anfrage ein. Der Timer auf dem Server holt sie innerhalb einer Minute ab.
async function anfrageStellen(art) {
    clearInterval(sicherungWarten);
    const ergebnis = await api("/api/sicherung/anfrage", { art: art });
    if (!ergebnis.ok) {
        anfrageMeldung(ergebnis.inhalt.fehler || "Das hat nicht geklappt.", true);
        return;
    }
    anfrageMeldung("Wird ausgeführt. Das Ergebnis erscheint hier in etwa einer Minute …");
    let versuche = 0;
    sicherungWarten = setInterval(async () => {
        versuche += 1;
        const stand = await sicherungLaden();
        if (stand.ok && !stand.inhalt.sicherung_anfrage && stand.inhalt.sicherung_letztes_ergebnis !== "läuft …") {
            clearInterval(sicherungWarten);
            anfrageMeldung(art === "test" ? stand.inhalt.sicherung_test_ergebnis : stand.inhalt.sicherung_letztes_ergebnis);
        } else if (versuche >= 36) {
            clearInterval(sicherungWarten);
            anfrageMeldung("Noch kein Ergebnis. Läuft der Timer partnership-nas.timer?", true);
        }
    }, 5000);
}

document.getElementById("knopf-sicherung-test").addEventListener("click", () => anfrageStellen("test"));
document.getElementById("knopf-sicherung-jetzt").addEventListener("click", () => anfrageStellen("jetzt"));

for (const knopf of document.querySelectorAll('[data-oeffne="sicherung"]')) {
    knopf.addEventListener("click", () => {
        anfrageMeldung("");
        sicherungLaden();
    });
}
for (const knopf of document.querySelectorAll('#ansicht-sicherung [data-oeffne]')) {
    knopf.addEventListener("click", () => clearInterval(sicherungWarten));
}
