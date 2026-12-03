"use strict";

// Service Worker: speichert die Dateien der App, damit Partnership auch ohne Verbindung startet.
// Bei jeder Änderung an den Dateien die Nummer in VERSION erhöhen.
const VERSION = "partnership-29";
const BILDER = "partnership-bilder";   // Teil 13b: angezeigte Meilenstein-Bilder für offlin
const DATEIEN = [
    "/",
    "/manifest.webmanifest",
    "/static/style.css",
    "/static/speicher.js",
    "/static/app.js",
    "/static/vorhersage.js",
    "/static/kalender.js",
    "/static/mitteilungen.js",
    "/static/sicherung.js",
    "/static/fragen.js",
    "/static/eintraege.js",
    "/static/meilensteine.js",
    "/static/karte.js",
    "/static/mail.js",
    "/static/icon.svg",
    "/static/icon-192.png",
    "/static/icon-512.png",
];
const ZEITLIMIT = 4000;   // so lange wird auf den Server gewartet, dann gilt: offline

self.addEventListener("install", (ereignis) => {
    ereignis.waitUntil(
        caches.open(VERSION).then((speicher) => speicher.addAll(DATEIEN)).then(() => self.skipWaiting())
    );
});

self.addEventListener("activate", (ereignis) => {
    ereignis.waitUntil(
        caches.keys()
            .then((namen) => Promise.all(namen.filter((n) => n !== VERSION && n !== BILDER).map((n) => caches.delete(n))))
            .then(() => self.clients.claim())
    );
});

function mitZeitlimit(anfrage) {
    return new Promise((erfuellt, abgelehnt) => {
        const uhr = setTimeout(() => abgelehnt(new Error("Zeitlimit")), ZEITLIMIT);
        fetch(anfrage).then((antwort) => {
            clearTimeout(uhr);
            erfuellt(antwort);
        }, (fehler) => {
            clearTimeout(uhr);
            abgelehnt(fehler);
        });
    });
}

// Erst den Server fragen (dann ist alles aktuell), nur ohne Verbindung die gespeicherte Datei nehmen.
// Die Schnittstelle /api/ wird nie gespeichert, um die Offline-Daten kümmert sich app.js.
self.addEventListener("fetch", (ereignis) => {
    const adresse = new URL(ereignis.request.url);
    // Teil 13b: Bilder der Meilensteine erst vom Server, ohne Verbindung aus dem Bilder-Speicher
    if (ereignis.request.method === "GET" && adresse.origin === self.location.origin
            && /^\/api\/meilensteine\/[0-9a-f]+\/bild$/.test(adresse.pathname)) {
        ereignis.respondWith(
            fetch(ereignis.request)
                .then((antwort) => {
                    if (antwort.ok) {
                        const kopie = antwort.clone();
                        caches.open(BILDER).then((speicher) => speicher.put(ereignis.request, kopie));
                    }
                    return antwort;
                })
                .catch(() => caches.match(ereignis.request).then((antwort) => antwort || Response.error()))
        );
        return;
    }
    if (ereignis.request.method !== "GET" || adresse.origin !== self.location.origin
            || adresse.pathname.startsWith("/api/")) {
        return;
    }
    ereignis.respondWith(
        mitZeitlimit(ereignis.request)
            .then((antwort) => {
                if (antwort.ok) {
                    const kopie = antwort.clone();
                    caches.open(VERSION).then((speicher) => speicher.put(ereignis.request, kopie));
                }
                return antwort;
            })
            .catch(() => caches.match(ereignis.request, { ignoreSearch: true }))
    );
});
// ---------- Teil 7: Mitteilungen ----------

// Jede Push-Nachricht MUSS als Mitteilung angezeigt werden, sonst sperrt Safari die Mitteilungen.
self.addEventListener("push", (ereignis) => {
    let daten = {};
    try {
        daten = ereignis.data ? ereignis.data.json() : {};
    } catch (e) {
        // keine lesbare Nachricht: trotzdem etwas anzeigen
    }
    ereignis.waitUntil(
        self.registration.showNotification(daten.titel || "Partnership", {
            body: daten.text || "",
            icon: "/static/icon-192.png",
            lang: "de",
            data: { adresse: typeof daten.adresse === "string" ? daten.adresse : "" },   // Teil 15b
        })
    );
});

// Tippen auf die Mitteilung: Partnership öffnen (Teil 15b: oder die Website aus der Mail-Regel)
self.addEventListener("notificationclick", (ereignis) => {
    ereignis.notification.close();
    const adresse = (ereignis.notification.data || {}).adresse || "";
    if (/^https?:\/\//.test(adresse)) {
        ereignis.waitUntil(self.clients.openWindow(adresse));
        return;
    }
    ereignis.waitUntil(
        self.clients.matchAll({ type: "window", includeUncontrolled: true }).then((fenster) => {
            for (const f of fenster) {
                if ("focus" in f) {
                    return f.focus();
                }
            }
            return self.clients.openWindow("/");
        })
    );
});
