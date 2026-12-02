"use strict";

// Teil 7c: Frage des Tages (Startseite) und Fragen verwalten (Einstellungen > Fragen)

let frageGewaehlt = null;      // gewählte Antwortmöglichkeit, solange noch nicht geantwortet

function zeigeElement(id, sichtbar) {
    document.getElementById(id).classList.toggle("versteckt", !sichtbar);
}

function frageMeldung(text, istFehler) {
    const feld = document.getElementById("frage-meldung");
    feld.textContent = text;
    feld.classList.toggle("fehler", Boolean(istFehler));
}

function frageAnzeigen(daten) {
    if (!daten.frage) {
        zeigeElement("frage-box", false);
        return;
    }
    zeigeElement("frage-box", true);
    document.getElementById("frage-text").textContent = daten.frage.text;
    const beantwortet = daten.meine !== null;
    const auswahl = document.getElementById("frage-auswahl");
    auswahl.replaceChildren();
    if (daten.frage.antworten && !beantwortet) {
        for (const moeglichkeit of daten.frage.antworten) {
            const knopf = document.createElement("button");
            knopf.type = "button";
            knopf.className = "zweitrangig";
            knopf.textContent = moeglichkeit;
            knopf.setAttribute("aria-pressed", String(moeglichkeit === frageGewaehlt));
            knopf.addEventListener("click", () => {
                frageGewaehlt = moeglichkeit;
                for (const k of auswahl.querySelectorAll("button")) {
                    k.setAttribute("aria-pressed", String(k === knopf));
                }
            });
            auswahl.appendChild(knopf);
        }
    }
    zeigeElement("frage-auswahl", Boolean(daten.frage.antworten) && !beantwortet);
    zeigeElement("frage-eingabe", !daten.frage.antworten);
    zeigeElement("form-frage", !beantwortet);

    // Antworten
    zeigeElement("frage-ergebnis", beantwortet);
    const warten = document.getElementById("frage-warten");
    warten.textContent = "";
    if (beantwortet) {
        document.getElementById("frage-mein-emoji").textContent = aktuellesKonto.emoji;
        document.getElementById("frage-meine").textContent = daten.meine;
        const partnerZeile = document.getElementById("frage-partner-zeile");
        if (daten.partner && daten.partner.antwort !== undefined && daten.partner.antwort !== null) {
            document.getElementById("frage-partner-emoji").textContent = daten.partner.emoji;
            document.getElementById("frage-partner").textContent = daten.partner.antwort;
            partnerZeile.classList.remove("versteckt");
        } else {
            partnerZeile.classList.add("versteckt");
            if (daten.partner) {
                warten.textContent = daten.partner.name + " hat noch nicht geantwortet.";
            }
        }
    } else if (daten.partner && daten.partner.beantwortet) {
        warten.textContent = daten.partner.name + " hat schon geantwortet. Du siehst die Antwort, sobald du selbst geantwortet hast.";
    }
    zeigeElement("frage-warten", warten.textContent !== "");
}

async function frageLaden() {
    const ergebnis = await api("/api/fragen/heute");
    if (!ergebnis.ok) {
        zeigeElement("frage-box", false);   // offline oder abgemeldet
        return;
    }
    frageAnzeigen(ergebnis.inhalt);
}

document.getElementById("form-frage").addEventListener("submit", async (ereignis) => {
    ereignis.preventDefault();
    const mitAuswahl = !document.getElementById("frage-auswahl").classList.contains("versteckt");
    const antwort = mitAuswahl ? frageGewaehlt : document.getElementById("frage-eingabe").value;
    if (!antwort || !antwort.trim()) {
        frageMeldung(mitAuswahl ? "Bitte eine Antwort auswählen." : "Bitte eine Antwort eingeben.", true);
        return;
    }
    const ergebnis = await api("/api/fragen/heute", { antwort: antwort });
    if (ergebnis.status === 401) {
        abgemeldet();
    } else if (ergebnis.ok) {
        frageGewaehlt = null;
        document.getElementById("frage-eingabe").value = "";
        frageMeldung("");
        frageAnzeigen(ergebnis.inhalt);
    } else {
        frageMeldung(ergebnis.inhalt.fehler || "Speichern fehlgeschlagen.", true);
        if (ergebnis.status === 409) {
            frageLaden();
        }
    }
});

// ---------- Einstellungen > Fragen ----------

function datumKurz(text) {
    const [jahr, monat, tag] = text.split("-");
    return tag + "." + monat + "." + jahr;
}

function fragenListeAnzeigen(fragen) {
    document.getElementById("fragen-anzahl").textContent = fragen.length;
    const liste = document.getElementById("fragen-liste");
    liste.replaceChildren();
    for (const frage of fragen) {
        const eintrag = document.createElement("li");
        const text = document.createElement("p");
        text.className = "fragen-text";
        text.textContent = frage.text;
        const art = document.createElement("p");
        art.className = "hinweis klein";
        art.textContent = frage.antworten ? "Auswahl: " + frage.antworten.join(" · ") : "Freie Antwort";
        const info = document.createElement("p");
        info.className = "hinweis klein";
        const teile = [];
        if (frage.wiederkehrend) {
            teile.push("wiederkehrend, Faktor " + frage.faktor);
            if (frage.zuletzt) {
                teile.push("zuletzt am " + datumKurz(frage.zuletzt));
            }
        } else {
            teile.push(frage.gestellt > 0 ? "einmalig, schon gestellt am " + datumKurz(frage.zuletzt) : "einmalig, noch nicht gestellt");
        }
        teile.push(frage.eigene ? "von dir, nur für dich sichtbar" : "Vorschlag");
        info.textContent = teile.join(" · ");
        const knopf = document.createElement("button");
        knopf.type = "button";
        knopf.className = "zweitrangig klein-knopf";
        knopf.textContent = "Löschen";
        knopf.addEventListener("click", async () => {
            if (knopf.dataset.sicher !== "ja") {
                knopf.dataset.sicher = "ja";
                knopf.textContent = "Wirklich löschen?";
                return;
            }
            const ergebnis = await api("/api/fragen/" + frage.id + "/loeschen", {});
            if (ergebnis.ok) {
                fragenListeAnzeigen(ergebnis.inhalt.fragen);
            } else if (ergebnis.status === 401) {
                abgemeldet();
            }
        });
        eintrag.append(text, art, info, knopf);
        liste.appendChild(eintrag);
    }
}

async function fragenLaden() {
    const ergebnis = await api("/api/fragen");
    if (ergebnis.status === 401) {
        abgemeldet();
    } else if (ergebnis.ok) {
        fragenListeAnzeigen(ergebnis.inhalt.fragen);
    }
}

const faktorRegler = document.getElementById("neue-frage-faktor");
faktorRegler.addEventListener("input", () => {
    document.getElementById("neue-frage-faktor-wert").textContent = faktorRegler.value;
});
document.getElementById("neue-frage-wiederkehrend").addEventListener("change", (ereignis) => {
    zeigeElement("neue-frage-faktor-bereich", ereignis.target.checked);
});

document.getElementById("form-neue-frage").addEventListener("submit", async (ereignis) => {
    ereignis.preventDefault();
    const formular = ereignis.target;
    const zeilen = document.getElementById("neue-frage-antworten").value.split("\n")
        .map((z) => z.trim()).filter((z) => z !== "");
    const ergebnis = await api("/api/fragen", {
        text: document.getElementById("neue-frage-text").value,
        antworten: zeilen.length > 0 ? zeilen : null,
        wiederkehrend: document.getElementById("neue-frage-wiederkehrend").checked,
        faktor: Number(faktorRegler.value),
    });
    if (ergebnis.status === 401) {
        abgemeldet();
    } else if (ergebnis.ok) {
        formular.reset();
        document.getElementById("neue-frage-faktor-wert").textContent = "5";
        zeigeElement("neue-frage-faktor-bereich", false);
        meldung(formular, "Hinzugefügt. Sie kommt frühestens morgen dran.");
        fragenListeAnzeigen(ergebnis.inhalt.fragen);
    } else {
        meldung(formular, ergebnis.inhalt.fehler || "Speichern fehlgeschlagen.", true);
    }
});

for (const knopf of document.querySelectorAll('[data-oeffne="fragen"]')) {
    knopf.addEventListener("click", () => {
        document.getElementById("form-neue-frage").reset();
        document.getElementById("neue-frage-faktor-wert").textContent = "5";
        zeigeElement("neue-frage-faktor-bereich", false);
        fragenLaden();
    });
}
