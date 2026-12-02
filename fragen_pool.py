"""Fragen-Pool für die Frage des Tages (Teil 7c).

Wird nur beim allerersten Start in die Datenbank geladen. Danach pflegt ihr die Fragen in der App
(Einstellungen > Fragen). Änderungen an dieser Datei wirken sich danach nicht mehr aus.

Jede Frage:
    "text":          die Frage
    "antworten":     Liste mit Antwortmöglichkeiten, fehlt = freie Antwort
    "wiederkehrend": True = kann öfter kommen, fehlt = nur einmal
    "faktor":        nur bei wiederkehrenden Fragen: 1 = selten, 10 = oft
"""

SKALA = ["1 – gar nicht", "2", "3", "4", "5 – sehr"]

FRAGEN = [
    # ---------- Einmalig: Erinnerungen ----------
    {"text": "Woran erinnerst du dich bei unserem ersten Treffen am meisten?"},
    {"text": "Wann hast du gemerkt, dass du mehr für mich empfindest?"},
    {"text": "Was war unser bisher schönster gemeinsamer Urlaub oder Ausflug?"},
    {"text": "Welches Lied verbindest du mit uns?"},
    {"text": "Was war der lustigste Moment, den wir zusammen erlebt haben?"},
    {"text": "Welches Foto von uns magst du am liebsten, und warum?"},
    {"text": "Welcher Moment mit mir hat dich besonders berührt?"},
    {"text": "Was hast du am Anfang unserer Beziehung über mich gedacht, was heute ganz anders ist?"},
    {"text": "Welche kleine Geste von mir ist dir in Erinnerung geblieben?"},
    {"text": "Wann hast du dich mir besonders nah gefühlt?"},

    # ---------- Einmalig: Kennenlernen ----------
    {"text": "Was hast du als Kind am liebsten gespielt?"},
    {"text": "Welchen Traum hattest du als Kind für dein Leben?"},
    {"text": "Welche Eigenschaft hast du von deinen Eltern, die du magst?"},
    {"text": "Wofür bist du in deinem Leben besonders dankbar?"},
    {"text": "Was würdest du tun, wenn du ein Jahr lang nicht arbeiten müsstest?"},
    {"text": "Welches Buch, welcher Film oder welche Serie hat dich geprägt?"},
    {"text": "Wobei vergisst du komplett die Zeit?"},
    {"text": "Was ist eine Kleinigkeit, die dir den Tag rettet?"},
    {"text": "Wovor hattest du früher Angst, heute aber nicht mehr?"},
    {"text": "Was möchtest du unbedingt noch lernen?"},
    {"text": "Wie sieht für dich ein perfekter Sonntag aus?"},
    {"text": "Welches Essen erinnert dich an Zuhause?"},

    # ---------- Einmalig: Zukunft ----------
    {"text": "Wohin möchtest du unbedingt einmal mit mir reisen?"},
    {"text": "Wie stellst du dir uns in zehn Jahren vor?"},
    {"text": "Welche Tradition möchtest du mit mir anfangen?"},
    {"text": "Was möchtest du mit mir einmal gemeinsam ausprobieren?"},
    {"text": "Wie würde unser Traumzuhause aussehen?"},
    {"text": "Was wünschst du dir für unser nächstes gemeinsames Jahr?"},

    # ---------- Einmalig: zum Schmunzeln (mit Auswahl) ----------
    {"text": "Wer von uns beiden ist morgens zuerst wach?", "antworten": ["Ich", "Du", "Kommt drauf an"]},
    {"text": "Wer von uns sucht öfter etwas, das direkt vor der Nase liegt?", "antworten": ["Ich", "Du", "Beide gleich"]},
    {"text": "Lieber Berge oder Meer?", "antworten": ["Berge", "Meer", "Beides"]},
    {"text": "Lieber gemütlich zu Hause oder unterwegs?", "antworten": ["Zu Hause", "Unterwegs", "Je nach Laune"]},
    {"text": "Wer von uns beiden ist der bessere Koch?", "antworten": ["Ich", "Du", "Wir sind ein Team"]},
    {"text": "Wer von uns würde in einem Horrorfilm zuerst schreien?", "antworten": ["Ich", "Du", "Beide gleichzeitig"]},
    {"text": "Frühstück: eher süß oder herzhaft?", "antworten": ["Süß", "Herzhaft", "Beides"]},
    {"text": "Wer von uns gewinnt öfter bei Spielen?", "antworten": ["Ich", "Du", "Ausgeglichen"]},

    # ---------- Wiederkehrend: kurze Stimmungsfragen (Skala) ----------
    {"text": "Wie verbunden fühlst du dich heute mit mir?", "antworten": SKALA, "wiederkehrend": True, "faktor": 7},
    {"text": "Wie viel Energie hast du heute?", "antworten": SKALA, "wiederkehrend": True, "faktor": 6},
    {"text": "Wie gestresst bist du gerade?", "antworten": SKALA, "wiederkehrend": True, "faktor": 6},
    {"text": "Wie zufrieden bist du gerade mit der Zeit, die wir zusammen verbringen?", "antworten": SKALA, "wiederkehrend": True, "faktor": 4},
    {"text": "Wie zufrieden bist du gerade mit unserer Nähe und Zärtlichkeit?", "antworten": SKALA, "wiederkehrend": True, "faktor": 3},
    {"text": "Wie gut hast du heute geschlafen?", "antworten": SKALA, "wiederkehrend": True, "faktor": 4},

    # ---------- Wiederkehrend: Auswahl ----------
    {"text": "Worauf hast du heute Abend am meisten Lust?", "antworten": ["Kuscheln", "Rausgehen", "Etwas Leckeres essen", "Ruhe für mich", "Etwas zusammen spielen"], "wiederkehrend": True, "faktor": 8},
    {"text": "Was würde dir diese Woche am meisten helfen?", "antworten": ["Mehr Zeit zu zweit", "Mehr Zeit für mich", "Hilfe im Alltag", "Etwas Schönes planen", "Einfach zuhören"], "wiederkehrend": True, "faktor": 5},
    {"text": "Wie möchtest du heute am liebsten Zuneigung bekommen?", "antworten": ["Worte", "Umarmung", "Zeit zusammen", "Eine kleine Hilfe", "Eine Überraschung"], "wiederkehrend": True, "faktor": 5},

    # ---------- Wiederkehrend: freie Antwort ----------
    {"text": "Worauf freust du dich diese Woche?", "wiederkehrend": True, "faktor": 6},
    {"text": "Was hat dich gestern zum Lächeln gebracht?", "wiederkehrend": True, "faktor": 7},
    {"text": "Wofür bist du heute dankbar?", "wiederkehrend": True, "faktor": 7},
    {"text": "Was kann ich heute für dich tun?", "wiederkehrend": True, "faktor": 8},
    {"text": "Was hast du in letzter Zeit an mir besonders geschätzt?", "wiederkehrend": True, "faktor": 5},
    {"text": "Was beschäftigt dich gerade?", "wiederkehrend": True, "faktor": 5},
    {"text": "Was sollen wir als Nächstes zusammen unternehmen?", "wiederkehrend": True, "faktor": 4},
    {"text": "Welcher Moment aus den letzten Tagen war besonders schön?", "wiederkehrend": True, "faktor": 5},
    {"text": "Gibt es etwas, das du mir schon länger sagen wolltest?", "wiederkehrend": True, "faktor": 2},
    {"text": "Was hast du diese Woche über dich gelernt?", "wiederkehrend": True, "faktor": 3},
    {"text": "Worauf bist du gerade stolz?", "wiederkehrend": True, "faktor": 4},
    {"text": "Was wünschst du dir für das nächste Wochenende?", "wiederkehrend": True, "faktor": 5},
    {"text": "Welches Lied passt gerade zu deiner Stimmung?", "wiederkehrend": True, "faktor": 3},
]
