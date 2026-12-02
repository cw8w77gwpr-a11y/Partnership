"use strict";

// Teil 7: Mitteilungen (Push) auf diesem Gerät ein- und ausschalten und testen.

function mitteilungenMeldung(text, istFehler) {
    const feld = document.getElementById("mitteilungen-meldung");
    feld.textContent = text;
    feld.classList.toggle("fehler", Boolean(istFehler));
}

function mitteilungenKnoepfe(an, test, aus) {
    document.getElementById("knopf-push-an").classList.toggle("versteckt", !an);
    document.getElementById("knopf-push-test").classList.toggle("versteckt", !test);
    document.getElementById("knopf-push-aus").classList.toggle("versteckt", !aus);
}

// Der Schlüssel kommt als Base64url-Text, der Browser braucht Bytes.
function base64UrlZuBytes(text) {
    const base64 = (text + "=".repeat((4 - text.length % 4) % 4)).replace(/-/g, "+").replace(/_/g, "/");
    return Uint8Array.from(atob(base64), (zeichen) => zeichen.charCodeAt(0));
}

function pushMoeglich() {
    return "serviceWorker" in navigator && "PushManager" in window && "Notification" in window;
}

async function mitteilungenStatus() {
    const status = document.getElementById("mitteilungen-status");
    mitteilungenMeldung("");
    if (!pushMoeglich()) {
        status.textContent = "Hier können keine Mitteilungen empfangen werden. Auf dem iPhone: Partnership in Safari über Teilen > „Zum Home-Bildschirm“ hinzufügen und dann von dort öffnen.";
        mitteilungenKnoepfe(false, false, false);
        return;
    }
    if (Notification.permission === "denied") {
        status.textContent = "Mitteilungen sind für Partnership in den Einstellungen des Geräts oder Browsers ausgeschaltet. Dort wieder erlauben, dann diese Seite neu öffnen.";
        mitteilungenKnoepfe(false, false, false);
        return;
    }
    const registrierung = await navigator.serviceWorker.ready;
    const abo = await registrierung.pushManager.getSubscription();
    if (abo) {
        // Dem Server das Abo noch einmal melden, falls er es inzwischen gelöscht hat
        await api("/api/push/abo", { abo: abo.toJSON() });
        status.textContent = "Mitteilungen sind auf diesem Gerät eingeschaltet.";
        mitteilungenKnoepfe(false, true, true);
    } else {
        status.textContent = "Mitteilungen sind auf diesem Gerät ausgeschaltet.";
        mitteilungenKnoepfe(true, false, false);
    }
}

document.getElementById("knopf-push-an").addEventListener("click", async () => {
    // Die Erlaubnis muss direkt nach dem Tippen abgefragt werden (iPhone), darum als Erstes.
    const erlaubnis = await Notification.requestPermission();
    if (erlaubnis !== "granted") {
        mitteilungenMeldung("Ohne Erlaubnis kann Partnership keine Mitteilungen schicken.", true);
        await mitteilungenStatus();
        return;
    }
    const antwort = await api("/api/push/schluessel");
    if (!antwort.ok) {
        mitteilungenMeldung(antwort.inhalt.fehler || "Der Server ist nicht erreichbar.", true);
        return;
    }
    const registrierung = await navigator.serviceWorker.ready;
    let abo;
    try {
        const altesAbo = await registrierung.pushManager.getSubscription();
        if (altesAbo) {
            await altesAbo.unsubscribe();
        }
        abo = await registrierung.pushManager.subscribe({
            userVisibleOnly: true,
            applicationServerKey: base64UrlZuBytes(antwort.inhalt.schluessel),
        });
    } catch (e) {
        mitteilungenMeldung("Einschalten hat nicht geklappt: " + e.message, true);
        return;
    }
    const gespeichert = await api("/api/push/abo", { abo: abo.toJSON() });
    if (!gespeichert.ok) {
        await abo.unsubscribe();
        mitteilungenMeldung(gespeichert.inhalt.fehler || "Speichern auf dem Server hat nicht geklappt.", true);
        return;
    }
    await mitteilungenStatus();
    mitteilungenMeldung("Eingeschaltet. Tippe auf „Test senden“.");
});

document.getElementById("knopf-push-test").addEventListener("click", async () => {
    mitteilungenMeldung("Wird gesendet …");
    const antwort = await api("/api/push/test", {});
    if (!antwort.ok) {
        mitteilungenMeldung(antwort.inhalt.fehler || "Senden hat nicht geklappt.", true);
    } else if (antwort.inhalt.fehler.length > 0) {
        mitteilungenMeldung("An " + antwort.inhalt.gesendet + " Gerät(e) gesendet. Fehler: " + antwort.inhalt.fehler.join(", "), true);
    } else {
        mitteilungenMeldung("An " + antwort.inhalt.gesendet + " Gerät(e) gesendet. Die Mitteilung sollte gleich erscheinen.");
    }
});

async function mitteilungenAusschalten() {
    if (!pushMoeglich()) {
        return;
    }
    const registrierung = await navigator.serviceWorker.ready;
    const abo = await registrierung.pushManager.getSubscription();
    if (abo) {
        await api("/api/push/abo/loeschen", { endpoint: abo.endpoint });
        await abo.unsubscribe();
    }
}

document.getElementById("knopf-push-aus").addEventListener("click", async () => {
    await mitteilungenAusschalten();
    await mitteilungenStatus();
    mitteilungenMeldung("Ausgeschaltet.");
});

// Beim Öffnen der Seite „Mitteilungen“ den Stand anzeigen
for (const knopf of document.querySelectorAll('[data-oeffne="mitteilungen"]')) {
    knopf.addEventListener("click", mitteilungenStatus);
}

// Beim Abmelden bekommt dieses Gerät keine Mitteilungen mehr
document.getElementById("knopf-abmelden").addEventListener("click", mitteilungenAusschalten);
