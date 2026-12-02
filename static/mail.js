"use strict";

// Teil 15: Mail-Benachrichtigungen. Nutzt api(), abgemeldet(), meldung() und zeige() aus app.js.
// Einstellungen gehen nur mit Verbindung, weil der Server sich dabei am Postfach anmeldet.

const MAIL_WARTEZEIT = 30000;          // Anmeldung am Mailserver kann ein paar Sekunden dauern
let mailStand = { postfaecher: [], anbieter: {}, regeln: [], konten: [] };

function mailMeldung(text, istFehler) {
    const feld = document.getElementById("mail-meldung");
    feld.textContent = text;
    feld.classList.toggle("fehler", Boolean(istFehler));
}

function anbieterName(schluessel) {
    return (mailStand.anbieter[schluessel] || {}).name || schluessel;
}

function postfaecherZeichnen() {
    const liste = document.getElementById("postfaecher-liste");
    liste.replaceChildren();
    document.getElementById("postfaecher-leer").classList.toggle("versteckt", mailStand.postfaecher.length > 0);
    for (const p of mailStand.postfaecher) {
        const zeile = document.createElement("li");
        zeile.className = "eintrag-karte";
        const titel = document.createElement("h3");
        titel.textContent = "📬 " + p.benutzer;
        const info = document.createElement("p");
        info.className = "hinweis";
        info.textContent = anbieterName(p.anbieter) + " · " + p.server + ":" + p.port;
        const ordner = document.createElement("details");
        const kopf = document.createElement("summary");
        kopf.textContent = p.ordner.length + (p.ordner.length === 1 ? " Ordner" : " Ordner") + " gefunden";
        const namen = document.createElement("p");
        namen.className = "hinweis klein";
        namen.textContent = p.ordner.map((o) => o.anzeige).join(" · ") || "Keine Ordner außer dem Posteingang.";
        ordner.append(kopf, namen);
        const knoepfe = document.createElement("div");
        knoepfe.className = "knopfreihe";
        const aendern = document.createElement("button");
        aendern.type = "button";
        aendern.className = "zweitrangig klein-knopf";
        aendern.textContent = "Ändern";
        aendern.addEventListener("click", () => postfachFormular(p));
        const neu = document.createElement("button");
        neu.type = "button";
        neu.className = "zweitrangig klein-knopf";
        neu.textContent = "Ordner neu laden";
        neu.addEventListener("click", () => ordnerNeuLaden(p, neu));
        const loeschen = document.createElement("button");
        loeschen.type = "button";
        loeschen.className = "zweitrangig klein-knopf";
        loeschen.textContent = "Löschen";
        loeschen.addEventListener("click", () => postfachLoeschen(p, loeschen));
        knoepfe.append(aendern, neu, loeschen);
        zeile.append(titel, info, postfachStatus(p), ordner, knoepfe);
        liste.appendChild(zeile);
    }
    regelnZeichnen();                  // Teil 15b
}

function mailAntwort(ergebnis, erfolgText) {
    if (ergebnis.status === 401) {
        abgemeldet();
        return false;
    }
    if (ergebnis.ok) {
        mailStand = ergebnis.inhalt;
        postfaecherZeichnen();
        mailMeldung(erfolgText || "", false);
        return true;
    }
    mailMeldung(ergebnis.status === 0 ? "Das geht nur mit Verbindung zum Server." : (ergebnis.inhalt.fehler || "Fehlgeschlagen."), true);
    return false;
}

async function mailLaden() {
    mailMeldung("");
    mailAntwort(await api("/api/mail"));
}

async function ordnerNeuLaden(p, knopf) {
    knopf.disabled = true;
    mailMeldung("Verbindung wird geprüft …");
    const ergebnis = await api("/api/mail/postfach/" + encodeURIComponent(p.id) + "/ordner", {}, MAIL_WARTEZEIT);
    knopf.disabled = false;
    mailAntwort(ergebnis, "Verbindung klappt, Ordnerliste ist aktuell.");
}

async function postfachLoeschen(p, knopf) {
    if (knopf.dataset.sicher !== "ja") {
        knopf.dataset.sicher = "ja";
        knopf.textContent = "Wirklich löschen?";
        return;
    }
    mailAntwort(await api("/api/mail/postfach/" + encodeURIComponent(p.id) + "/loeschen", {}), "Gelöscht.");
}

// Anbieter gewählt: Server und Port vorschlagen, passenden Hinweis zeigen
function anbieterGewaehlt(vorschlagen) {
    const anbieter = document.getElementById("postfach-anbieter").value;
    document.getElementById("postfach-hilfe-gmail").classList.toggle("versteckt", anbieter !== "gmail");
    document.getElementById("postfach-hilfe-icloud").classList.toggle("versteckt", anbieter !== "icloud");
    const vorgabe = mailStand.anbieter[anbieter];
    if (vorschlagen && vorgabe) {
        document.getElementById("postfach-server").value = vorgabe.server;
        document.getElementById("postfach-port").value = vorgabe.port;
    }
}

function postfachFormular(p) {
    const formular = document.getElementById("form-postfach");
    formular.reset();
    meldung(formular, "");
    document.getElementById("postfach-kopf").textContent = p ? "Postfach ändern" : "Postfach hinzufügen";
    document.getElementById("postfach-id").value = p ? p.id : "";
    document.getElementById("postfach-anbieter").value = p ? p.anbieter : "gmail";
    anbieterGewaehlt(!p);
    if (p) {
        document.getElementById("postfach-server").value = p.server;
        document.getElementById("postfach-port").value = p.port;
        document.getElementById("postfach-benutzer").value = p.benutzer;
    }
    document.getElementById("postfach-passwort").required = !p;
    document.getElementById("postfach-passwort-hinweis").classList.toggle("versteckt", !p);
    zeige("postfach");
}

document.getElementById("postfach-anbieter").addEventListener("change", () => anbieterGewaehlt(true));

document.getElementById("form-postfach").addEventListener("submit", async (ereignis) => {
    ereignis.preventDefault();
    const formular = ereignis.target;
    const knopf = formular.querySelector('button[type="submit"]');
    const id = document.getElementById("postfach-id").value;
    const daten = {
        anbieter: document.getElementById("postfach-anbieter").value,
        server: document.getElementById("postfach-server").value,
        port: Number(document.getElementById("postfach-port").value),
        benutzer: document.getElementById("postfach-benutzer").value,
        passwort: document.getElementById("postfach-passwort").value,
    };
    knopf.disabled = true;
    meldung(formular, "Anmeldung wird geprüft …");
    const ergebnis = await api("/api/mail/postfach" + (id ? "/" + encodeURIComponent(id) : ""), daten, MAIL_WARTEZEIT);
    knopf.disabled = false;
    if (ergebnis.status === 401) {
        abgemeldet();
    } else if (ergebnis.ok) {
        mailStand = ergebnis.inhalt;
        postfaecherZeichnen();
        mailMeldung("Gespeichert. Die Anmeldung hat geklappt.");
        zeige("mail");
    } else {
        meldung(formular, ergebnis.status === 0 ? "Keine Verbindung zum Server: nicht gespeichert." : (ergebnis.inhalt.fehler || "Speichern fehlgeschlagen."), true);
    }
});

document.getElementById("knopf-neues-postfach").addEventListener("click", () => postfachFormular(null));

for (const knopf of document.querySelectorAll('[data-oeffne="mail"]')) {
    knopf.addEventListener("click", mailLaden);
}

// ---------- Teil 15b: Regeln ----------

function zeitKurz(text) {
    // "2026-12-01 21:30:00" -> "01.12. 21:30"
    return text.slice(8, 10) + "." + text.slice(5, 7) + ". " + text.slice(11, 16);
}

// Ergebnis des letzten Nachschauens (schreibt das Programm, das jede Minute läuft)
function postfachStatus(p) {
    const zeile = document.createElement("p");
    zeile.className = "hinweis klein";
    if (!p.status) {
        zeile.textContent = "Wird nachgeschaut, sobald eine eingeschaltete Regel dazu gehört.";
    } else if (p.status.ok) {
        zeile.textContent = "✅ Zuletzt nachgeschaut " + zeitKurz(p.status.zeit) + " · bisher " + p.status.gemeldet + " gemeldet";
    } else {
        zeile.classList.add("fehler");
        zeile.textContent = "⚠️ " + zeitKurz(p.status.zeit) + ": " + p.status.text + " (neuer Versuch nach 15 Minuten)";
    }
    return zeile;
}

function postfachVon(id) {
    return mailStand.postfaecher.find((p) => p.id === id);
}

function regelnZeichnen() {
    const liste = document.getElementById("regeln-liste");
    liste.replaceChildren();
    document.getElementById("regeln-leer").classList.toggle("versteckt", mailStand.regeln.length > 0);
    document.getElementById("knopf-neue-regel").disabled = mailStand.postfaecher.length === 0;
    for (const r of mailStand.regeln) {
        const p = postfachVon(r.postfach);
        const ordner = p ? (p.ordner.find((o) => o.name === r.zielordner) || { anzeige: r.zielordner }).anzeige : r.zielordner;
        const zeile = document.createElement("li");
        zeile.className = "eintrag-karte";
        const titel = document.createElement("h3");
        titel.textContent = (r.aktiv ? "🔔 " : "🔕 ") + r.name;
        const angaben = [
            "Postfach: " + (p ? p.benutzer : "?"),
            "Von: " + r.absender.join(", "),
            "Verschieben nach: " + ordner,
            "Schlagwörter: " + (r.schlagwoerter.join(", ") || "keine"),
            "Mitteilung an: " + r.empfaenger.map((id) => {
                const k = mailStand.konten.find((x) => x.id === id);
                return k ? k.emoji + " " + k.name : "?";
            }).join(", "),
        ];
        if (r.text) {
            angaben.push("Text: " + r.text);
        }
        if (r.website) {
            angaben.push("Website: " + r.website);
        }
        const info = document.createElement("p");
        info.className = "hinweis notiz-text";
        info.textContent = angaben.join("\n");
        const knoepfe = document.createElement("div");
        knoepfe.className = "knopfreihe";
        const aendern = document.createElement("button");
        aendern.type = "button";
        aendern.className = "zweitrangig klein-knopf";
        aendern.textContent = "Ändern";
        aendern.addEventListener("click", () => regelFormular(r));
        const loeschen = document.createElement("button");
        loeschen.type = "button";
        loeschen.className = "zweitrangig klein-knopf";
        loeschen.textContent = "Löschen";
        loeschen.addEventListener("click", () => regelLoeschen(r, loeschen));
        knoepfe.append(aendern, loeschen);
        zeile.append(titel, info, knoepfe);
        liste.appendChild(zeile);
    }
}

async function regelLoeschen(r, knopf) {
    if (knopf.dataset.sicher !== "ja") {
        knopf.dataset.sicher = "ja";
        knopf.textContent = "Wirklich löschen?";
        return;
    }
    mailAntwort(await api("/api/mail/regel/" + encodeURIComponent(r.id) + "/loeschen", {}), "Gelöscht.");
}

function auswahlFuellen(feld, eintraege, gewaehlt) {
    feld.replaceChildren();
    for (const [wert, text] of eintraege) {
        const option = document.createElement("option");
        option.value = wert;
        option.textContent = text;
        feld.appendChild(option);
    }
    if (gewaehlt !== undefined && eintraege.some(([wert]) => wert === gewaehlt)) {
        feld.value = gewaehlt;
    }
}

function zielordnerFuellen(gewaehlt) {
    const p = postfachVon(document.getElementById("mailregel-postfach").value);
    auswahlFuellen(document.getElementById("mailregel-zielordner"),
        p ? p.ordner.map((o) => [o.name, o.anzeige]) : [], gewaehlt);
}

function regelFormular(r) {
    const formular = document.getElementById("form-mailregel");
    formular.reset();
    meldung(formular, "");
    document.getElementById("mailregel-kopf").textContent = r ? "Regel ändern" : "Regel hinzufügen";
    document.getElementById("mailregel-id").value = r ? r.id : "";
    document.getElementById("mailregel-name").value = r ? r.name : "";
    auswahlFuellen(document.getElementById("mailregel-postfach"),
        mailStand.postfaecher.map((p) => [p.id, p.benutzer]), r ? r.postfach : undefined);
    zielordnerFuellen(r ? r.zielordner : undefined);
    document.getElementById("mailregel-absender").value = r ? r.absender.join("\n") : "";
    document.getElementById("mailregel-schlagwoerter").value = r ? r.schlagwoerter.join(", ") : "";
    document.getElementById("mailregel-text").value = r ? r.text : "";
    document.getElementById("mailregel-website").value = r ? r.website : "";
    document.getElementById("mailregel-aktiv").checked = r ? r.aktiv : true;
    const empfaenger = document.getElementById("mailregel-empfaenger");
    empfaenger.replaceChildren();
    for (const k of mailStand.konten) {
        const zeile = document.createElement("label");
        zeile.className = "haken";
        const haken = document.createElement("input");
        haken.type = "checkbox";
        haken.value = k.id;
        haken.checked = r ? r.empfaenger.includes(k.id) : k.rolle === aktuellesKonto.rolle;   // neu: an mich
        zeile.append(haken, " " + k.emoji + " " + k.name);
        empfaenger.appendChild(zeile);
    }
    zeige("mailregel");
}

document.getElementById("mailregel-postfach").addEventListener("change", () => zielordnerFuellen());

document.getElementById("form-mailregel").addEventListener("submit", async (ereignis) => {
    ereignis.preventDefault();
    const formular = ereignis.target;
    const id = document.getElementById("mailregel-id").value;
    const daten = {
        name: document.getElementById("mailregel-name").value,
        postfach: document.getElementById("mailregel-postfach").value,
        absender: document.getElementById("mailregel-absender").value.split("\n"),
        zielordner: document.getElementById("mailregel-zielordner").value,
        schlagwoerter: document.getElementById("mailregel-schlagwoerter").value.split(","),
        text: document.getElementById("mailregel-text").value,
        website: document.getElementById("mailregel-website").value,
        empfaenger: [...document.querySelectorAll("#mailregel-empfaenger input:checked")].map((h) => h.value),
        aktiv: document.getElementById("mailregel-aktiv").checked,
    };
    const ergebnis = await api("/api/mail/regel" + (id ? "/" + encodeURIComponent(id) : ""), daten);
    if (ergebnis.status === 401) {
        abgemeldet();
    } else if (ergebnis.ok) {
        mailStand = ergebnis.inhalt;
        postfaecherZeichnen();
        mailMeldung("Regel gespeichert. Ab der nächsten Minute wird nachgeschaut.");
        zeige("mail");
    } else {
        meldung(formular, ergebnis.status === 0 ? "Keine Verbindung zum Server: nicht gespeichert." : (ergebnis.inhalt.fehler || "Speichern fehlgeschlagen."), true);
    }
});

document.getElementById("knopf-neue-regel").addEventListener("click", () => regelFormular(null));

// ---------- Teil 15c: Verlauf hinter dem Knopf 📬 ----------

function verlaufZeit(text) {
    // gespeichert in UTC ("2026-12-02T09:30:00+00:00"), angezeigt in der Zeit des Geräts
    const zeit = new Date(text);
    if (Number.isNaN(zeit.getTime())) {
        return text;
    }
    return zeit.toLocaleDateString("de-DE", { day: "2-digit", month: "2-digit" }) + " "
        + zeit.toLocaleTimeString("de-DE", { hour: "2-digit", minute: "2-digit" });
}

function mailVerlaufZeichnen(daten) {
    const liste = document.getElementById("mailverlauf-liste");
    const leer = document.getElementById("mailverlauf-leer");
    liste.replaceChildren();
    leer.textContent = daten.hat_regeln
        ? "Noch keine Mitteilungen. Sobald eine passende Mail ankommt, steht sie hier."
        : "Noch keine Regel eingerichtet. Das geht unter Einstellungen → Mail-Benachrichtigungen.";
    leer.classList.toggle("versteckt", daten.meldungen.length > 0);
    for (const m of daten.meldungen) {
        const zeile = document.createElement("li");
        zeile.className = "eintrag-karte";
        const titel = document.createElement("h3");
        titel.textContent = m.regel;
        const info = document.createElement("p");
        info.className = "hinweis klein";
        info.textContent = verlaufZeit(m.zeit) + (m.an.length ? " · an " + m.an.join(" ") : "");
        const betreff = document.createElement("p");
        betreff.textContent = m.betreff || "(ohne Betreff)";
        const text = document.createElement("p");
        text.className = "hinweis";
        text.textContent = m.text;
        zeile.append(titel, info, betreff, text);
        if (/^https?:\/\//i.test(m.website || "")) {
            const link = document.createElement("a");
            link.href = m.website;
            link.target = "_blank";
            link.rel = "noopener noreferrer";
            link.textContent = "Website öffnen";
            zeile.append(link);
        }
        liste.append(zeile);
    }
}

async function mailVerlaufOeffnen() {
    const feld = document.getElementById("mailverlauf-meldung");
    feld.textContent = "Lädt …";
    feld.classList.remove("fehler");
    const ergebnis = await api("/api/mail/verlauf");
    if (ergebnis.status === 401) {
        abgemeldet();
        return;
    }
    if (!ergebnis.ok) {
        feld.textContent = ergebnis.status === 0 ? "Keine Verbindung zum Server." : (ergebnis.inhalt.fehler || "Laden fehlgeschlagen.");
        feld.classList.add("fehler");
        return;
    }
    feld.textContent = "";
    mailVerlaufZeichnen(ergebnis.inhalt);
}

for (const knopf of document.querySelectorAll('[data-oeffne="mailverlauf"]')) {
    knopf.addEventListener("click", mailVerlaufOeffnen);
}
