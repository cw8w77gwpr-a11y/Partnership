"use strict";

// Teil 13a: Zeitstrahl mit euren Meilensteinen.
// Nutzt api(), abgemeldet(), meldung() und zeige() aus app.js sowie datumKurz() aus fragen.js.
// Anlegen, Ändern und Löschen gehen nur mit Verbindung. Ohne Verbindung wird der zuletzt
// geladene Stand gezeigt.

let meilensteine = [];

function meilensteineMeldung(text, istFehler) {
    const feld = document.getElementById("meilensteine-meldung");
    feld.textContent = text;
    feld.classList.toggle("fehler", Boolean(istFehler));
}

function meilensteinZeit(m) {
    const beginn = datumKurz(m.datum) + (m.uhrzeit ? ", " + m.uhrzeit + " Uhr" : "");
    // Teil 13d: Ende anzeigen, falls angegeben
    if (!m.enddatum || (m.enddatum === m.datum && !m.endzeit)) {
        return beginn;
    }
    if (m.enddatum === m.datum) {                       // am selben Tag: "14.02.2022, 19:30 bis 23:00 Uhr"
        return datumKurz(m.datum) + ", " + (m.uhrzeit ? m.uhrzeit + " " : "") + "bis " + m.endzeit + " Uhr";
    }
    return beginn + " bis " + datumKurz(m.enddatum) + (m.endzeit ? ", " + m.endzeit + " Uhr" : "");
}

function meilensteineZeichnen(offline) {
    const vergangen = document.getElementById("meilensteine-liste");
    const zukunft = document.getElementById("meilensteine-zukunft");   // gestrichelte Linie
    vergangen.replaceChildren();
    zukunft.replaceChildren();
    document.getElementById("meilensteine-leer").classList.toggle("versteckt", meilensteine.length > 0);
    document.getElementById("knopf-neuer-meilenstein").disabled = offline;
    const heute = datumText(new Date());
    let liste = vergangen;
    let jahr = null;
    for (const m of meilensteine) {
        if (m.datum > heute && liste === vergangen) {   // erster Meilenstein in der Zukunft: "Heute" davor
            const zeile = document.createElement("li");
            zeile.className = "zeitstrahl-heute";
            zeile.textContent = "Heute, " + datumKurz(heute);
            vergangen.appendChild(zeile);
            liste = zukunft;
        }
        if (m.datum.slice(0, 4) !== jahr) {            // Jahreszahl als Zwischenüberschrift
            jahr = m.datum.slice(0, 4);
            const zeile = document.createElement("li");
            zeile.className = "zeitstrahl-jahr";
            zeile.textContent = jahr;
            liste.appendChild(zeile);
        }
        const eintrag = document.createElement("li");
        eintrag.className = "zeitstrahl-eintrag";
        const zeit = document.createElement("p");
        zeit.className = "zeitstrahl-datum";
        zeit.textContent = meilensteinZeit(m);
        const titel = document.createElement("h3");
        titel.textContent = m.titel;
        eintrag.append(zeit, titel);
        if (m.bild) {                                   // Teil 13b
            const bild = document.createElement("img");
            bild.className = "zeitstrahl-bild";
            bild.src = bildAdresse(m);
            bild.alt = m.titel;
            bild.loading = "lazy";
            eintrag.appendChild(bild);
        }
        if (m.ort) {
            const ort = document.createElement("p");
            ort.className = "hinweis";
            ort.textContent = "📍 " + m.ort;
            eintrag.appendChild(ort);
        }
        if (m.beschreibung) {
            const text = document.createElement("p");
            text.className = "notiz-text";
            text.textContent = m.beschreibung;
            eintrag.appendChild(text);
        }
        if (m.karte) {                                  // Teil 14a
            const welt = document.createElement("p");
            welt.className = "hinweis";
            welt.textContent = "🌍 " + ortText(m.karte);
            eintrag.appendChild(welt);
        }
        const info = document.createElement("p");
        info.className = "hinweis klein";
        const teile = [];
        if (m.von) {
            teile.push("angelegt von " + m.von.emoji + " " + m.von.name);
        }
        if (m.erinnern) {
            teile.push("🔔 Erinnerung am Jahrestag");
        }
        info.textContent = teile.join(" · ");
        eintrag.appendChild(info);
        if (!offline) {
            const knoepfe = document.createElement("div");
            knoepfe.className = "knopfreihe";
            const aendern = document.createElement("button");
            aendern.type = "button";
            aendern.className = "zweitrangig klein-knopf";
            aendern.textContent = "Ändern";
            aendern.addEventListener("click", () => meilensteinFormular(m));
            const loeschen = document.createElement("button");
            loeschen.type = "button";
            loeschen.className = "zweitrangig klein-knopf";
            loeschen.textContent = "Löschen";
            loeschen.addEventListener("click", () => meilensteinLoeschen(m, loeschen));
            knoepfe.append(aendern, loeschen);
            eintrag.appendChild(knoepfe);
        }
        liste.appendChild(eintrag);
    }
    zukunft.classList.toggle("versteckt", liste !== zukunft);
}

async function meilensteineLaden() {
    meilensteineMeldung("");
    const ergebnis = await api("/api/meilensteine");
    if (ergebnis.status === 401) {
        abgemeldet();
    } else if (ergebnis.ok) {
        meilensteine = ergebnis.inhalt.meilensteine;
        await speicherSchreiben("meilensteine", meilensteine).catch(() => {});
        meilensteineZeichnen(false);
    } else {
        meilensteine = (await speicherLesen("meilensteine").catch(() => null)) || [];
        meilensteineZeichnen(true);
        meilensteineMeldung("Offline: Du siehst den zuletzt geladenen Stand. Anlegen und Ändern geht nur mit Verbindung.");
    }
}

// Formular öffnen: leer für einen neuen Meilenstein oder ausgefüllt zum Ändern
function meilensteinFormular(m) {
    const formular = document.getElementById("form-meilenstein");
    formular.reset();
    meldung(formular, "");
    document.getElementById("meilenstein-titel-kopf").textContent = m ? "Meilenstein ändern" : "Neuer Meilenstein";
    document.getElementById("meilenstein-id").value = m ? m.id : "";
    document.getElementById("meilenstein-datum").value = m ? m.datum : "";
    document.getElementById("meilenstein-uhrzeit").value = m ? m.uhrzeit : "";
    document.getElementById("meilenstein-enddatum").value = m ? (m.enddatum || "") : "";   // Teil 13d
    document.getElementById("meilenstein-endzeit").value = m ? (m.endzeit || "") : "";
    document.getElementById("meilenstein-titel").value = m ? m.titel : "";
    document.getElementById("meilenstein-beschreibung").value = m ? m.beschreibung : "";
    document.getElementById("meilenstein-ort").value = m ? m.ort : "";
    document.getElementById("meilenstein-erinnern").checked = m ? m.erinnern : false;
    kartenOrtSetzen(m ? m.karte : null);               // Teil 14a
    // Teil 13b: vorhandenes Bild zeigen, mit Haken zum Entfernen
    document.getElementById("meilenstein-bild-aktuell").classList.toggle("versteckt", !(m && m.bild));
    if (m && m.bild) {
        document.getElementById("meilenstein-bild-vorschau").src = bildAdresse(m);
    }
    zeige("meilenstein");
}

async function meilensteinLoeschen(m, knopf) {
    if (knopf.dataset.sicher !== "ja") {
        knopf.dataset.sicher = "ja";
        knopf.textContent = "Wirklich löschen?";
        return;
    }
    const ergebnis = await api("/api/meilensteine/" + encodeURIComponent(m.id) + "/loeschen", {});
    if (ergebnis.status === 401) {
        abgemeldet();
    } else if (ergebnis.ok) {
        meilensteine = ergebnis.inhalt.meilensteine;
        await speicherSchreiben("meilensteine", meilensteine).catch(() => {});
        meilensteineZeichnen(false);
        meilensteineMeldung("Gelöscht.");
    } else {
        meilensteineMeldung(ergebnis.status === 0 ? "Löschen geht nur mit Verbindung." : (ergebnis.inhalt.fehler || "Löschen fehlgeschlagen."), true);
    }
}

document.getElementById("form-meilenstein").addEventListener("submit", async (ereignis) => {
    ereignis.preventDefault();
    const formular = ereignis.target;
    const id = document.getElementById("meilenstein-id").value;
    // Teil 13b: Bild zuerst verkleinern. Ist es unlesbar, wird gar nichts gespeichert.
    let bild = null;
    const datei = document.getElementById("meilenstein-bild").files[0];
    if (datei) {
        meldung(formular, "Bild wird vorbereitet …");
        bild = await bildVerkleinern(datei);
        if (bild === null) {
            meldung(formular, "Dieses Bild kann der Browser nicht lesen. Bitte ein anderes wählen, zum Beispiel ein JPG.", true);
            return;
        }
    } 
   const daten = {
        datum: document.getElementById("meilenstein-datum").value,
        uhrzeit: document.getElementById("meilenstein-uhrzeit").value,
        enddatum: document.getElementById("meilenstein-enddatum").value,   // Teil 13d
        endzeit: document.getElementById("meilenstein-endzeit").value,
        titel: document.getElementById("meilenstein-titel").value,
        beschreibung: document.getElementById("meilenstein-beschreibung").value,
        ort: document.getElementById("meilenstein-ort").value,
        erinnern: document.getElementById("meilenstein-erinnern").checked,
        karte: kartenOrt ? { id: kartenOrt.id, name: kartenOrt.name } : null,   // Teil 14a
    };
    const ergebnis = await api("/api/meilensteine" + (id ? "/" + encodeURIComponent(id) : ""), daten);
    if (ergebnis.status === 401) {
        abgemeldet();
    } else if (ergebnis.ok) {
        meilensteine = ergebnis.inhalt.meilensteine;
        const bildFehler = await bildSpeichern(id || ergebnis.inhalt.id, bild);   // Teil 13b
        await speicherSchreiben("meilensteine", meilensteine).catch(() => {});
        meilensteineZeichnen(false);
        meilensteineMeldung(bildFehler ? "Gespeichert, aber das Bild nicht: " + bildFehler : "Gespeichert.", Boolean(bildFehler));
        zeige("meilensteine");
    } else if (ergebnis.status === 0) {
        meldung(formular, "Keine Verbindung: nicht gespeichert. Bitte später nochmal versuchen.", true);
    } else {
        meldung(formular, ergebnis.inhalt.fehler || "Speichern fehlgeschlagen.", true);
    }
});

document.getElementById("knopf-neuer-meilenstein").addEventListener("click", () => meilensteinFormular(null));

for (const knopf of document.querySelectorAll('[data-oeffne="meilensteine"]')) {
    knopf.addEventListener("click", meilensteineLaden);
}
// ---------- Teil 13b: Bild je Meilenstein ----------
// Das Bild wird im Browser auf höchstens 1600 Pixel verkleinert und als JPG hochgeladen.
// Der Service Worker merkt sich angezeigte Bilder für den Offline-Betrieb.

const BILD_MAX_PIXEL = 1600;
const BILD_MAX_BYTES = 600000;         // passt so sicher durch nginx (höchstens 1 MB pro Anfrage)

function bildAdresse(m) {
    // ?v= ändert sich mit jedem neuen Bild, damit nicht das alte aus dem Offline-Speicher kommt
    return "/api/meilensteine/" + encodeURIComponent(m.id) + "/bild?v=" + encodeURIComponent(m.bild);
}

function alsBase64(blob) {
    return new Promise((erfuellt) => {
        const leser = new FileReader();
        leser.onload = () => erfuellt(leser.result.split(",")[1]);
        leser.onerror = () => erfuellt(null);
        leser.readAsDataURL(blob);
    });
}

// Gibt das verkleinerte Bild als Base64-Text zurück oder null, wenn es nicht geht
async function bildVerkleinern(datei) {
    let quelle;
    try {
        quelle = await createImageBitmap(datei);
    } catch (e) {
        return null;                   // z. B. ein Format, das der Browser nicht kennt
    }
    let groesse = BILD_MAX_PIXEL;
    for (let versuch = 0; versuch < 6; versuch++) {
        const faktor = Math.min(1, groesse / Math.max(quelle.width, quelle.height));
        const leinwand = document.createElement("canvas");
        leinwand.width = Math.max(1, Math.round(quelle.width * faktor));
        leinwand.height = Math.max(1, Math.round(quelle.height * faktor));
        const stift = leinwand.getContext("2d");
        stift.fillStyle = "#ffffff";   // durchsichtige Stellen (PNG) werden weiß statt schwarz
        stift.fillRect(0, 0, leinwand.width, leinwand.height);
        stift.drawImage(quelle, 0, 0, leinwand.width, leinwand.height);
        const blob = await new Promise((erfuellt) => leinwand.toBlob(erfuellt, "image/jpeg", versuch % 2 === 0 ? 0.85 : 0.7));
        if (blob && blob.size <= BILD_MAX_BYTES) {
            return alsBase64(blob);
        }
        if (versuch % 2 === 1) {
            groesse = Math.round(groesse * 0.75);   // immer noch zu groß: kleiner rechnen
        }
    }
    return null;
}

// Nach dem Speichern des Meilensteins: neues Bild hochladen oder vorhandenes entfernen.
// Gibt einen Fehlertext zurück oder "" wenn alles geklappt hat.
async function bildSpeichern(mid, bild) {
    let ergebnis = null;
    if (bild) {
        ergebnis = await api("/api/meilensteine/" + encodeURIComponent(mid) + "/bild", { bild: bild });
    } else if (document.getElementById("meilenstein-bild-entfernen").checked) {
        ergebnis = await api("/api/meilensteine/" + encodeURIComponent(mid) + "/bild/loeschen", {});
    }
    if (ergebnis === null) {
        return "";
    }
    if (ergebnis.ok) {
        meilensteine = ergebnis.inhalt.meilensteine;
        return "";
    }
    return ergebnis.status === 0 ? "keine Verbindung." : (ergebnis.inhalt.fehler || "Fehler beim Speichern.");
}
