"use strict";

// Teil 10a: Tageseinträge (Stimmung, Symptome usw.) für den im Kalender gewählten Tag.
// Nutzt api() und abgemeldet() aus app.js sowie periodenTage und gewaehlterTag aus kalender.js.

let eintragKategorien = null;          // kommt einmal vom Server
let eintragDatum = null;               // Tag, der gerade angezeigt wird
let eintragWerte = {};                 // z. B. { stimmung: ["gelassen"], symptome: ["kopfweh"] }
let eintragTimer = null;               // wartet kurz, damit mehrere Klicks zusammen gespeichert werden
let eintragAenderung = 0;              // zählt Klicks, damit eine alte Antwort nichts überschreibt

function eintragMeldung(text, istFehler) {
    const feld = document.getElementById("eintraege-meldung");
    feld.textContent = text;
    feld.classList.toggle("fehler", Boolean(istFehler));
}

async function eintraegeLaden(datum) {
    if (eintragTimer !== null) {
        clearTimeout(eintragTimer);    // offene Änderung am vorherigen Tag noch speichern
        eintraegeSpeichern();
    }
    zusatzSofortSpeichern();
    eintragDatum = datum;
    eintragMeldung("");
    const bereich = document.getElementById("eintraege-bereich");
    if (eintragKategorien === null) {
        const ergebnis = await api("/api/eintraege/kategorien");
        if (ergebnis.status === 401) {
            abgemeldet();
            return;
        }
        const inhalt = await kategorienInhalt(ergebnis);   // Teil 12: ohne Verbindung die gemerkten
        if (inhalt === null) {
            bereich.replaceChildren();
            eintragMeldung("Einträge gehen gerade nicht: keine Verbindung zum Server.", true);
            return;
        }
        eintragKategorien = inhalt.kategorien;
        zusatzDefinition(inhalt);
    }
    const ergebnis = await api("/api/eintraege/tag?datum=" + encodeURIComponent(datum));
    if (datum !== eintragDatum) {
        return;                        // inzwischen wurde ein anderer Tag gewählt
    }
    if (ergebnis.status === 401) {
        abgemeldet();
        return;
    }
    const inhalt = await tagInhalt(datum, ergebnis);   // Teil 12: ohne Verbindung der gemerkte Stand
    if (datum !== eintragDatum) {
        return;
    }
    if (inhalt === null) {
        bereich.replaceChildren();
        partnerZeichnen(null);
        zusatzZeichnen(null);
        eintragMeldung("Einträge gehen gerade nicht: keine Verbindung zum Server.", true);
        return;
    }
    eintragWerte = inhalt.werte;
    eintraegeZeichnen();
    partnerZeichnen(inhalt.partner);
    zusatzZeichnen(inhalt);
    if (inhalt.offline) {
        eintragMeldung(inhalt.neu
            ? "Offline: Für diesen Tag ist auf dem Gerät noch nichts gespeichert. Was du einträgst, wird später übertragen und ersetzt dann den Stand auf dem Server."
            : "Offline: Du siehst den zuletzt geladenen Stand. Änderungen werden später übertragen.");
    }
}

function eintraegeZeichnen() {
    const bereich = document.getElementById("eintraege-bereich");
    bereich.replaceChildren();
    for (const kategorie of eintragKategorien) {
        const karte = document.createElement("section");
        karte.className = "eintrag-karte";
        karte.dataset.kategorie = kategorie.schluessel;
        const titel = document.createElement("h3");
        titel.textContent = kategorie.titel;
        karte.appendChild(titel);
        if (kategorie.hinweis) {
            const hinweis = document.createElement("p");
            hinweis.className = "hinweis klein";
            hinweis.textContent = kategorie.hinweis;
            karte.appendChild(hinweis);
        }
        const chips = document.createElement("div");
        chips.className = "eintrag-chips";
        const gewaehlt = eintragWerte[kategorie.schluessel] || [];
        for (const option of kategorie.optionen) {
            const knopf = document.createElement("button");
            knopf.type = "button";
            knopf.className = "chip";
            knopf.dataset.option = option.schluessel;
            knopf.setAttribute("aria-pressed", String(gewaehlt.includes(option.schluessel)));
            const emoji = document.createElement("span");
            emoji.className = "chip-emoji";
            emoji.textContent = option.emoji;
            emoji.setAttribute("aria-hidden", "true");
            knopf.append(emoji, option.text);
            knopf.addEventListener("click", () => optionUmschalten(kategorie, option.schluessel));
            chips.appendChild(knopf);
        }
        karte.appendChild(chips);
        bereich.appendChild(karte);
    }
    eintraegePeriodePruefen();
}

// Kategorien mit nur_periode (Menstruationsfluss) nur an Periodentagen wählbar
function eintraegePeriodePruefen() {
    if (eintragKategorien === null || eintragDatum === null || eintragDatum !== gewaehlterTag) {
        return;
    }
    const periode = periodenTage.has(eintragDatum);
    for (const kategorie of eintragKategorien) {
        if (!kategorie.nur_periode) {
            continue;
        }
        const karte = document.querySelector('.eintrag-karte[data-kategorie="' + kategorie.schluessel + '"]');
        if (karte === null) {
            continue;
        }
        karte.classList.toggle("gesperrt", !periode);
        for (const knopf of karte.querySelectorAll("button")) {
            knopf.disabled = !periode;
        }
    }
}

function optionUmschalten(kategorie, schluessel) {
    let auswahl = [...(eintragWerte[kategorie.schluessel] || [])];
    if (auswahl.includes(schluessel)) {
        auswahl = auswahl.filter((a) => a !== schluessel);
    } else {
        if (kategorie.eins_aus.includes(schluessel)) {
            auswahl = auswahl.filter((a) => !kategorie.eins_aus.includes(a));   // nur eins davon
        }
        if (kategorie.allein.includes(schluessel)) {
            auswahl = [];                                                       // z. B. "Kein Ausfluss": alles andere ab
        } else {
            auswahl = auswahl.filter((a) => !kategorie.allein.includes(a));     // etwas anderes: "Kein Ausfluss" ab
        }
        auswahl.push(schluessel);
    }
    if (auswahl.length > 0) {
        eintragWerte[kategorie.schluessel] = auswahl;
    } else {
        delete eintragWerte[kategorie.schluessel];
    }
    const karte = document.querySelector('.eintrag-karte[data-kategorie="' + kategorie.schluessel + '"]');
    for (const knopf of karte.querySelectorAll("button")) {
        knopf.setAttribute("aria-pressed", String(auswahl.includes(knopf.dataset.option)));
    }
    eintragAenderung += 1;
    eintragMeldung("");
    clearTimeout(eintragTimer);
    eintragTimer = setTimeout(eintraegeSpeichern, 600);
}

async function eintraegeSpeichern() {
    eintragTimer = null;
    const datum = eintragDatum;
    const stand = eintragAenderung;
    await eintragVormerken("tag", datum, { werte: eintragWerte });   // Teil 12
    const ergebnis = await eintraegeUebertragen();
    if (datum !== eintragDatum || stand !== eintragAenderung) {
        return;                        // inzwischen geändert: die nächste Speicherung zählt
    }
    eintragErgebnisZeigen(ergebnis, "tag", datum);
}
// ---------- Teil 10b: Was der andere geteilt hat (nur ansehen) ----------

function partnerZeichnen(partner) {
    const bereich = document.getElementById("eintraege-partner");
    const liste = document.getElementById("eintraege-partner-liste");
    liste.replaceChildren();
    if (!partner || (partner.kategorien.length === 0 && !partner.notiz)) {
        bereich.classList.add("versteckt");
        return;
    }
    document.getElementById("eintraege-partner-titel").textContent = partner.emoji + " " + partner.name;
    for (const kategorie of partner.kategorien) {
        const karte = document.createElement("section");
        karte.className = "eintrag-karte";
        const titel = document.createElement("h3");
        titel.textContent = kategorie.titel;
        const chips = document.createElement("div");
        chips.className = "eintrag-chips";
        for (const option of kategorie.optionen) {
            const chip = document.createElement("span");
            chip.className = "chip chip-lesen";
            const emoji = document.createElement("span");
            emoji.className = "chip-emoji";
            emoji.textContent = option.emoji;
            emoji.setAttribute("aria-hidden", "true");
            chip.append(emoji, option.text);
            chips.appendChild(chip);
        }
        karte.append(titel, chips);
        liste.appendChild(karte);
    }
    if (partner.notiz) {                         // Teil 10c: geteilte Notiz
        const karte = document.createElement("section");
        karte.className = "eintrag-karte";
        const titel = document.createElement("h3");
        titel.textContent = "Notizen";
        const text = document.createElement("p");
        text.className = "notiz-text";
        text.textContent = partner.notiz;
        karte.append(titel, text);
        liste.appendChild(karte);
    }
    bereich.classList.remove("versteckt");
}

// Für das automatische Aktualisieren (Teil 9): nur die Einträge des anderen neu holen.
// Die eigene Auswahl bleibt, wie sie ist.
async function eintraegeAktualisieren() {
    if (eintragDatum === null || eintragDatum !== gewaehlterTag || eintragTimer !== null) {
        return;
    }
    const datum = eintragDatum;
    const ergebnis = await api("/api/eintraege/tag?datum=" + encodeURIComponent(datum));
    if (ergebnis.ok && datum === eintragDatum) {
        partnerZeichnen(ergebnis.inhalt.partner);
        sexAktualisieren(ergebnis.inhalt.sex);   // Teil 10c
    }
}

// ---------- Teil 10b: Einstellungen > Teilen ----------

function teilenMeldung(text, istFehler) {
    const feld = document.getElementById("teilen-meldung");
    feld.textContent = text;
    feld.classList.toggle("fehler", Boolean(istFehler));
}

function teilenAnzeigen(kategorien) {
    const liste = document.getElementById("teilen-liste");
    liste.replaceChildren();
    for (const kategorie of kategorien) {
        const zeile = document.createElement("label");
        zeile.className = "haken";
        const haken = document.createElement("input");
        haken.type = "checkbox";
        haken.value = kategorie.schluessel;
        haken.checked = kategorie.geteilt;
        haken.addEventListener("change", teilenSpeichern);
        zeile.append(haken, " " + kategorie.titel);
        liste.appendChild(zeile);
    }
}

async function teilenLaden() {
    teilenMeldung("");
    const ergebnis = await api("/api/eintraege/teilen");
    if (ergebnis.status === 401) {
        abgemeldet();
    } else if (ergebnis.ok) {
        teilenAnzeigen(ergebnis.inhalt.kategorien);
    } else {
        teilenMeldung("Keine Verbindung zum Server.", true);
    }
}

async function teilenSpeichern() {
    const geteilt = [...document.querySelectorAll("#teilen-liste input:checked")].map((h) => h.value);
    const ergebnis = await api("/api/eintraege/teilen", { geteilt: geteilt });
    if (ergebnis.status === 401) {
        abgemeldet();
    } else if (ergebnis.ok) {
        teilenAnzeigen(ergebnis.inhalt.kategorien);
        teilenMeldung("Gespeichert.");
    } else {
        teilenMeldung(ergebnis.inhalt.fehler || "Speichern fehlgeschlagen.", true);
        teilenLaden();
    }
}

for (const knopf of document.querySelectorAll('[data-oeffne="teilen"]')) {
    knopf.addEventListener("click", teilenLaden);
}
// ---------- Teil 10c: Sex (gemeinsam) und Notizen ----------

let sexDefinition = null;              // Optionen für Sex, kommen mit den Kategorien
let sexWerte = [];                     // gemeinsamer Eintrag des gewählten Tages
let sexTimer = null;
let sexAenderung = 0;
let notizTimer = null;
let notizStand = "";                   // zuletzt gespeicherter Text

function zusatzDefinition(inhalt) {
    sexDefinition = inhalt.sex;
    document.getElementById("notiz-eingabe").maxLength = inhalt.notiz_max;
}

function zusatzMeldung(id, text, istFehler) {
    const feld = document.getElementById(id);
    feld.textContent = text;
    feld.classList.toggle("fehler", Boolean(istFehler));
}

function zusatzZeichnen(inhalt) {
    const sichtbar = inhalt !== null && sexDefinition !== null;
    document.getElementById("sex-abschnitt").classList.toggle("versteckt", !sichtbar);
    document.getElementById("notiz-karte").classList.toggle("versteckt", !sichtbar);
    zusatzMeldung("sex-meldung", "");
    zusatzMeldung("notiz-meldung", "");
    if (!sichtbar) {
        return;
    }
    sexWerte = inhalt.sex;
    sexZeichnen();
    notizStand = inhalt.notiz;
    document.getElementById("notiz-eingabe").value = inhalt.notiz;
}

function sexZeichnen() {
    document.getElementById("sex-hinweis").textContent = sexDefinition.hinweis;
    const chips = document.getElementById("sex-chips");
    chips.replaceChildren();
    for (const option of sexDefinition.optionen) {
        const knopf = document.createElement("button");
        knopf.type = "button";
        knopf.className = "chip";
        knopf.dataset.option = option.schluessel;
        knopf.setAttribute("aria-pressed", String(sexWerte.includes(option.schluessel)));
        const emoji = document.createElement("span");
        emoji.className = "chip-emoji";
        emoji.textContent = option.emoji;
        emoji.setAttribute("aria-hidden", "true");
        knopf.append(emoji, option.text);
        knopf.addEventListener("click", () => sexUmschalten(option.schluessel));
        chips.appendChild(knopf);
    }
}

function sexUmschalten(schluessel) {
    if (sexWerte.includes(schluessel)) {
        sexWerte = sexWerte.filter((w) => w !== schluessel);
    } else if (sexDefinition.allein.includes(schluessel)) {
        sexWerte = [schluessel];                                   // "Kein Sex": alles andere ab
    } else {
        sexWerte = sexWerte.filter((w) => !sexDefinition.allein.includes(w)).concat(schluessel);
    }
    sexZeichnen();
    sexAenderung += 1;
    zusatzMeldung("sex-meldung", "");
    clearTimeout(sexTimer);
    sexTimer = setTimeout(sexSpeichern, 600);
}

async function sexSpeichern() {
    sexTimer = null;
    const datum = eintragDatum;
    const stand = sexAenderung;
    await eintragVormerken("sex", datum, { werte: sexWerte });   // Teil 12
    const ergebnis = await eintraegeUebertragen();
    if (datum !== eintragDatum || stand !== sexAenderung) {
        return;
    }
    eintragErgebnisZeigen(ergebnis, "sex", datum);
}

// Beim automatischen Aktualisieren: Änderung vom anderen übernehmen, solange hier nichts offen ist
function sexAktualisieren(werte) {
    if (sexDefinition !== null && sexTimer === null && JSON.stringify(werte) !== JSON.stringify([...sexWerte].sort())) {
        sexWerte = werte;
        sexZeichnen();
    }
}

async function notizSpeichern() {
    clearTimeout(notizTimer);
    notizTimer = null;
    const datum = eintragDatum;
    const text = document.getElementById("notiz-eingabe").value;
    if (datum === null || text.trim() === notizStand) {
        return;
    }
    notizStand = text.trim();
    await eintragVormerken("notiz", datum, { notiz: text });   // Teil 12
    const ergebnis = await eintraegeUebertragen();
    if (datum !== eintragDatum) {
        return;
    }
    eintragErgebnisZeigen(ergebnis, "notiz", datum);
}

// Beim Wechsel des Tages: Offenes sofort speichern
function zusatzSofortSpeichern() {
    if (sexTimer !== null) {
        clearTimeout(sexTimer);
        sexSpeichern();
    }
    if (notizTimer !== null) {
        notizSpeichern();
    }
}

const notizFeld = document.getElementById("notiz-eingabe");
notizFeld.addEventListener("input", () => {
    zusatzMeldung("notiz-meldung", "");
    clearTimeout(notizTimer);
    notizTimer = setTimeout(notizSpeichern, 1500);   // 1,5 Sekunden nach dem letzten Tippen
});
notizFeld.addEventListener("blur", notizSpeichern);
// ---------- Teil 12: Offline speichern ----------
// Jede Änderung (Auswahl, Sex, Notiz) kommt zuerst in eine Warteschlange auf dem Gerät
// und wird von dort an den Server geschickt. Ohne Verbindung bleibt sie liegen und wird
// später übertragen (beim automatischen Aktualisieren). Pro Konto, Tag und Art wird nur
// der neueste Stand aufgehoben, denn der Server ersetzt ohnehin den ganzen Eintrag.
// Außerdem merkt sich das Gerät die Kategorien und den zuletzt geladenen Stand jedes Tages.

const EINTRAG_PFADE = { tag: "/api/eintraege/tag", notiz: "/api/eintraege/notiz", sex: "/api/eintraege/sex" };
const EINTRAG_FELDER = { tag: "werte", notiz: "notiz", sex: "sex" };
const EINTRAG_MELDUNGEN = { tag: "eintraege-meldung", notiz: "notiz-meldung", sex: "sex-meldung" };

let eintragOffen = null;               // Warteschlange { "partner|tag|2026-12-01": {...} }
let eintragStand = null;               // gemerkt: { kategorien: ..., tage: { "2026-12-01": {...} } }
let eintragZaehler = Date.now();       // macht jede vorgemerkte Änderung unterscheidbar
let eintragKette = Promise.resolve();  // Übertragungen laufen nacheinander, nie gleichzeitig

function kopie(wert) {
    return JSON.parse(JSON.stringify(wert));
}

function eintragKonto() {
    return aktuellesKonto ? aktuellesKonto.rolle : "";
}

function offenHolen() {
    if (eintragOffen === null) {
        eintragOffen = speicherLesen("eintraege_offen").then((w) => w || {}, () => ({}));
    }
    return eintragOffen;
}

function standHolen() {
    if (eintragStand === null) {
        eintragStand = speicherLesen("eintraege_stand")
            .then((w) => w || { kategorien: null, tage: {} }, () => ({ kategorien: null, tage: {} }));
    }
    return eintragStand;
}

async function standSichern() {
    if (aktuellesKonto !== null) {
        await speicherSchreiben("eintraege_stand", await standHolen()).catch(() => {});
    }
}

// Beim Abmelden: Gemerktes löschen. Nicht übertragene Änderungen bleiben und werden
// gesendet, sobald sich dasselbe Konto wieder anmeldet.
function eintraegeVergessen() {
    eintragStand = null;
    speicherLoeschen("eintraege_stand").catch(() => {});
}

async function kategorienInhalt(ergebnis) {
    const stand = await standHolen();
    if (ergebnis.ok) {
        stand.kategorien = kopie(ergebnis.inhalt);
        standSichern();
        return ergebnis.inhalt;
    }
    return ergebnis.status === 0 ? stand.kategorien : null;
}

// Inhalt eines Tages: vom Server (und dann merken) oder ohne Verbindung der gemerkte Stand.
// Noch nicht übertragene Änderungen kommen obendrauf.
async function tagInhalt(datum, ergebnis) {
    const stand = await standHolen();
    let inhalt;
    if (ergebnis.ok) {
        inhalt = ergebnis.inhalt;
        stand.tage[datum] = kopie({ werte: inhalt.werte, notiz: inhalt.notiz, sex: inhalt.sex, partner: inhalt.partner });
        standSichern();
    } else if (ergebnis.status === 0) {
        inhalt = stand.tage[datum] ? kopie(stand.tage[datum]) : { werte: {}, notiz: "", sex: [], partner: null, neu: true };
        inhalt.offline = true;
    } else {
        return null;
    }
    const offen = await offenHolen();
    for (const e of Object.values(offen)) {
        if (e.konto === eintragKonto() && e.datum === datum) {
            inhalt[EINTRAG_FELDER[e.art]] = kopie(e.art === "notiz" ? e.daten.notiz : e.daten.werte);
        }
    }
    return inhalt;
}

async function eintragVormerken(art, datum, daten) {
    daten = kopie(daten);
    const offen = await offenHolen();
    eintragZaehler += 1;
    offen[eintragKonto() + "|" + art + "|" + datum] =
        { konto: eintragKonto(), art: art, datum: datum, daten: daten, stand: eintragZaehler };
    await speicherSchreiben("eintraege_offen", offen).catch(() => {});
}

function eintraegeUebertragen() {
    eintragKette = eintragKette.then(eintraegeUebertragenEinmal, eintraegeUebertragenEinmal);
    return eintragKette;
}

// Gibt zurück, was noch offen ist ("tag|2026-12-01" usw.) und was der Server abgelehnt hat.
async function eintraegeUebertragenEinmal() {
    const offen = await offenHolen();
    const stand = await standHolen();
    const konto = eintragKonto();
    const fehlerListe = [];
    for (const schluessel of Object.keys(offen)) {
        const e = offen[schluessel];
        if (!konto || e.konto !== konto) {
            continue;                          // gehört zum anderen Konto
        }
        const ergebnis = await api(EINTRAG_PFADE[e.art], Object.assign({ datum: e.datum }, e.daten));
        if (ergebnis.status === 0) {
            break;                             // offline: später nochmal
        }
        if (ergebnis.status === 401) {
            abgemeldet();
            break;
        }
        if (offen[schluessel] && offen[schluessel].stand === e.stand) {
            delete offen[schluessel];          // erledigt (außer es kam inzwischen etwas Neueres)
        }
        if (ergebnis.ok) {
            const feld = EINTRAG_FELDER[e.art];
            if (stand.tage[e.datum]) {
                stand.tage[e.datum][feld] = kopie(ergebnis.inhalt[feld]);
            }
        } else {
            fehlerListe.push({ art: e.art, datum: e.datum, text: ergebnis.inhalt.fehler || "Speichern fehlgeschlagen." });
        }
    }
    await speicherSchreiben("eintraege_offen", offen).catch(() => {});
    standSichern();
    eintragFehlerZeigen(fehlerListe);
    const nochOffen = new Set(Object.values(offen).filter((e) => e.konto === konto).map((e) => e.art + "|" + e.datum));
    return { offen: nochOffen, fehler: fehlerListe };
}

async function eintragFehlerZeigen(fehlerListe) {
    for (const f of fehlerListe) {
        if (f.datum === eintragDatum) {
            await eintraegeLaden(f.datum);     // wieder den Stand vom Server zeigen
            zusatzMeldung(EINTRAG_MELDUNGEN[f.art], f.text, true);
        } else {
            eintragMeldung("Eintrag vom " + datumKurz(f.datum) + " nicht gespeichert: " + f.text, true);
        }
    }
}

function eintragErgebnisZeigen(ergebnis, art, datum) {
    if (datum !== eintragDatum || ergebnis.fehler.some((f) => f.art === art && f.datum === datum)) {
        return;
    }
    zusatzMeldung(EINTRAG_MELDUNGEN[art], ergebnis.offen.has(art + "|" + datum)
        ? "Auf diesem Gerät gespeichert, wird übertragen, sobald wieder Verbindung besteht."
        : "Gespeichert.");
}
