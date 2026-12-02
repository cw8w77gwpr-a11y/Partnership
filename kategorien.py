"""Kategorien für die Tageseinträge (Teil 10).

Jede Kategorie:
    "titel":           Überschrift in der App
    "nur_besitzerin":  True = nur beim Hauptkonto (fehlt beim Partnerkonto)
    "nur_periode":     True = nur an Tagen mit Periode wählbar
    "hinweis":         kleiner Text unter der Überschrift (optional)
    "optionen":        Liste mit (Schlüssel, Text, Emoji), optional mit "nur_besitzerin"
    "eins_aus":        Schlüssel, von denen höchstens einer gewählt sein darf (optional)
    "allein":          Schlüssel, die nur allein gewählt sein dürfen, z. B. "Kein Ausfluss" (optional)

Die Schlüssel werden gespeichert. Texte und Emojis kann man ändern, die Schlüssel nicht mehr,
sobald etwas eingetragen ist.
"""


def option(schluessel, text, emoji, nur_besitzerin=False):
    return {"schluessel": schluessel, "text": text, "emoji": emoji, "nur_besitzerin": nur_besitzerin}


KATEGORIEN = {
    "fluss": {
        "titel": "Menstruationsfluss",
        "hinweis": "Nur an Tagen mit Periode.",
        "nur_besitzerin": True,
        "nur_periode": True,
        "eins_aus": ["schwach", "mittel", "stark"],
        "optionen": [
            option("schwach", "Schwach", "💧"),
            option("mittel", "Mittel", "💦"),
            option("stark", "Stark", "🌊"),
            option("kluempchen", "Blutklümpchen", "🩸"),
        ],
    },
    "stimmung": {
        "titel": "Stimmung",
        "optionen": [
            option("gelassen", "Gelassen", "😌"),
            option("gluecklich", "Glücklich", "😊"),
            option("dynamisch", "Dynamisch", "🤩"),
            option("verspielt", "Verspielt", "😜"),
            option("schwankungen", "Stimmungsschwankungen", "🎢"),
            option("gereizt", "Gereizt", "😠"),
            option("traurig", "Traurig", "😢"),
            option("besorgt", "Besorgt", "😟"),
            option("deprimiert", "Deprimiert", "😞"),
            option("schuldgefuehle", "Schuldgefühle", "😔"),
            option("zwangsgedanken", "Zwangsgedanken", "🌀"),
            option("wenig_energie", "Wenig Energie", "🪫"),
            option("lustlos", "Lustlos", "😑"),
            option("verwirrt", "Verwirrt", "😕"),
            option("selbstkritisch", "Sehr selbstkritisch", "🫣"),
        ],
    },
    "symptome": {
        "titel": "Symptome",
        "allein": ["in_ordnung"],
        "optionen": [
            option("in_ordnung", "Alles ist in Ordnung", "👍"),
            option("kraempfe", "Krämpfe", "😖"),
            option("brustspannen", "Brustspannen", "💢"),
            option("kopfweh", "Kopfweh", "🤕"),
            option("akne", "Akne", "🔴"),
            option("kreuzschmerzen", "Kreuzschmerzen", "🦴"),
            option("muedigkeit", "Müdigkeit", "😴"),
            option("heisshunger", "Heißhunger", "🍫"),
            option("schlaflosigkeit", "Schlaflosigkeit", "🌙"),
            option("unterleibsschmerz", "Unterleibsschmerz", "🎯"),
            option("vag_juckreiz", "Vaginaler Juckreiz", "✳️", nur_besitzerin=True),
            option("vag_trockenheit", "Vaginale Trockenheit", "🏜️", nur_besitzerin=True),
        ],
    },
    "ausfluss": {
        "titel": "Ausfluss",
        "nur_besitzerin": True,
        "allein": ["kein"],
        "optionen": [
            option("kein", "Kein Ausfluss", "🚫"),
            option("cremig", "Cremig", "🥛"),
            option("waessrig", "Wässrig", "💧"),
            option("klebrig", "Klebrig", "🍯"),
            option("eiweissartig", "Eiweißartig", "🥚"),
            option("schmierblutung", "Schmierblutung", "🩸"),
            option("ungewoehnlich", "Ungewöhnlich", "❗"),
            option("klumpig_weiss", "Klumpig weiß", "☁️"),
            option("grau", "Grau", "🌫️"),
        ],
    },
    "verdauung": {
        "titel": "Verdauung und Stuhlgang",
        "optionen": [
            option("uebelkeit", "Übelkeit", "🤢"),
            option("blaehungen", "Blähungen", "🎈"),
            option("verstopfung", "Verstopfung", "🔒"),
            option("durchfall", "Durchfall", "🚽"),
        ],
    },
    "lust": {
        "titel": "Lust",
        "eins_aus": ["viel", "normal", "wenig"],
        "optionen": [
            option("viel", "Viel Lust", "🔥"),
            option("normal", "Normale Lust", "🙂"),
            option("wenig", "Wenig Lust", "🧊"),
            option("selbstbefriedigung", "Selbstbefriedigung", "💫"),
        ],
    },
    "sonstiges": {
        "titel": "Sonstiges",
        "optionen": [
            option("reise", "Reise", "🧳"),
            option("stress", "Stress", "⚡"),
            option("meditation", "Meditation", "🧘"),
            option("tagebuch", "Tagebuch schreiben", "📔"),
            option("kegel", "Kegel-Übungen", "💪"),
            option("atemuebungen", "Atemübungen", "🌬️"),
            option("sport", "Sport gemacht", "🏃"),
            option("krankheit", "Krankheit oder Verletzung", "🩹"),
            option("alkohol", "Alkohol", "🍷"),
        ],
    },
}

# Teil 10c: Sex ist ein gemeinsamer Eintrag für euch beide (beide sehen und ändern ihn)
SEX = {
    "schluessel": "sex",
    "titel": "Sex",
    "hinweis": "Gemeinsam: ihr seht und ändert diesen Eintrag beide. Nichts gewählt heißt: kein Sex.",
    "nur_periode": False,
    "eins_aus": [],
    "allein": ["geschuetzt", "ungeschuetzt"],
    "optionen": [
        {"schluessel": "geschuetzt", "text": "Geschützter Sex", "emoji": "🛡️"},
        {"schluessel": "ungeschuetzt", "text": "Ungeschützter Sex", "emoji": "❤️‍🔥"},
    ],
}

# Teil 10c: Notizen kann man wie eine Kategorie teilen
NOTIZ_MAX = 2000


def kategorien_fuer(rolle):
    """Die Kategorien, wie sie ein Konto sieht (beim Partnerkonto ohne die nur_besitzerin-Teile)."""
    ergebnis = []
    for schluessel, k in KATEGORIEN.items():
        if k.get("nur_besitzerin") and rolle != "besitzerin":
            continue
        optionen = [o for o in k["optionen"] if rolle == "besitzerin" or not o["nur_besitzerin"]]
        ergebnis.append({
            "schluessel": schluessel, "titel": k["titel"], "hinweis": k.get("hinweis", ""),
            "nur_periode": k.get("nur_periode", False), "eins_aus": k.get("eins_aus", []),
            "allein": k.get("allein", []),
            "optionen": [{"schluessel": o["schluessel"], "text": o["text"], "emoji": o["emoji"]} for o in optionen],
        })
    return ergebnis
