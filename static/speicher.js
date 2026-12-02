"use strict";

// Kleiner Speicher im Browser (IndexedDB) für den Offline-Betrieb.
// Gespeichert werden: "konto" (wer angemeldet ist), "tage" (Periodentage),
// "warteschlange" (Änderungen, die noch zum Server müssen).

let speicherVerbindung = null;

function speicherOeffnen() {
    if (speicherVerbindung) {
        return Promise.resolve(speicherVerbindung);
    }
    return new Promise((erfuellt, abgelehnt) => {
        const anfrage = indexedDB.open("partnership", 1);
        anfrage.onupgradeneeded = () => anfrage.result.createObjectStore("werte");
        anfrage.onsuccess = () => {
            speicherVerbindung = anfrage.result;
            erfuellt(speicherVerbindung);
        };
        anfrage.onerror = () => abgelehnt(anfrage.error);
    });
}

async function speicherAktion(modus, aktion) {
    const db = await speicherOeffnen();
    return new Promise((erfuellt, abgelehnt) => {
        const vorgang = db.transaction("werte", modus);
        const anfrage = aktion(vorgang.objectStore("werte"));
        vorgang.oncomplete = () => erfuellt(anfrage.result);
        vorgang.onerror = () => abgelehnt(vorgang.error);
    });
}

function speicherLesen(schluessel) {
    return speicherAktion("readonly", (werte) => werte.get(schluessel));
}

function speicherSchreiben(schluessel, wert) {
    return speicherAktion("readwrite", (werte) => werte.put(wert, schluessel));
}

function speicherLoeschen(schluessel) {
    return speicherAktion("readwrite", (werte) => werte.delete(schluessel));
}
