"""Pool mit Hinweisen für das tägliche Update (Teil 7b).

Einfach Sätze ergänzen, ändern oder löschen. Jede Liste braucht mindestens einen Eintrag.
Hinweise mit "# NHS" stammen aus https://www.nhs.uk/conditions/period-pain/
"""

# Für das Partnerkonto
PARTNER = {
    "periode": [
        "Biete ihr eine Wärmflasche an, in ein Tuch gewickelt.",          # NHS
        "Frag, ob du ihr ein warmes Bad einlassen sollst.",              # NHS
        "Biete ihr eine sanfte Massage von Bauch oder Rücken an.",        # NHS
        "Schlag einen ruhigen Spaziergang vor, wenn ihr danach ist.",     # NHS
        "Übernimm heute eine Aufgabe im Haushalt, die sonst sie macht.",
        "Frag, ob sie Lust auf ihren Lieblingstee hat.",
        "Plant einen gemütlichen Abend mit Decke und Film.",
        "Frag einfach: Was würde dir heute guttun?",
        "Bring auf dem Heimweg eine Kleinigkeit mit, über die sie sich freut.",
        "Schau, ob genug Periodenprodukte da sind, und biete an, welche zu besorgen.",
        "Koch heute etwas, das sie gern isst.",
        "Frag, worauf sie heute Lust hat, statt selbst etwas Anstrengendes zu planen.",
    ],
    "kurz_davor": [
        "Schau, ob Periodenprodukte und Wärmflasche bereitliegen.",
        "Plant für die nächsten Tage etwas Ruhiges ein.",
        "Frag, ob du ihr in den nächsten Tagen etwas abnehmen kannst.",
        "Füll den Vorrat ihres Lieblingstees auf.",
        "Frag, wie es ihr gerade geht, und hör einfach zu.",
        "Besorg ihre Lieblingsschokolade oder eine andere Kleinigkeit für die nächsten Tage.",
    ],
    "allgemein": [
        "Sag ihr heute, wofür du ihr dankbar bist.",
        "Schreib ihr zwischendurch eine liebe Nachricht.",
        "Plant euer nächstes gemeinsames Date.",
        "Mach ihr ein Kompliment, das nichts mit dem Aussehen zu tun hat.",
        "Frag nach ihrem Tag und hör richtig zu, ohne Handy.",
        "Übernimm heute ungefragt eine kleine Aufgabe.",
        "Erinnert euch an einen schönen gemeinsamen Moment.",
        "Macht heute Abend zusammen einen Spaziergang.",
        "Überrasch sie mit Frühstück oder einem Kaffee.",
        "Umarm sie heute einmal länger als sonst.",
        "Fragt euch gegenseitig, worauf ihr euch diese Woche freut.",
        "Kocht heute zusammen.",
    ],
}

# Für das Hauptkonto: an Periodentagen Tipps aus der NHS-Seite zu Regelschmerzen,
# sonst Ideen für euch beide (Teil 19)

BESITZERIN = {
    "periode": [
        "Bei Regelschmerzen kann eine Wärmflasche auf dem Bauch helfen, in ein Tuch gewickelt.",
        "Bei Regelschmerzen kann ein warmes Bad oder eine warme Dusche helfen.",
        "Bei Regelschmerzen kann leichte Bewegung helfen, zum Beispiel Spazierengehen, Yoga oder Radfahren.",
        "Bei Regelschmerzen kann es helfen, Bauch und Rücken zu massieren.",
    ],
    "kurz_davor": [],          # leer: dann kommt ein Hinweis aus "allgemein"
    "allgemein": [
        "Plant zusammen einen Ausflug fürs nächste Wochenende.",
        "Kocht heute Abend zusammen etwas, das ihr noch nie gekocht habt.",
        "Macht einen Spaziergang und lasst die Handys zu Hause.",
        "Spielt heute Abend ein Brett- oder Kartenspiel.",
        "Schaut euch alte Fotos an und erzählt euch, was ihr damals erlebt habt.",
        "Probiert ein Café oder Restaurant aus, in dem ihr noch nie wart.",
        "Sucht euch einen Film aus, den ihr beide noch nicht kennt.",
        "Schreib deinem Schatz zwischendurch eine liebe Nachricht.",
        "Sag deinem Schatz heute, wofür du dankbar bist.",
        "Mach deinem Schatz ein Kompliment, das nichts mit dem Aussehen zu tun hat.",
        "Überrasch deinen Schatz mit Frühstück oder einem Kaffee.",
        "Leg deinem Schatz einen Zettel mit einem lieben Satz hin.",
        "Übernimm heute ungefragt eine Aufgabe, die sonst dein Schatz erledigt.",
        "Umarm deinen Schatz heute einmal länger als sonst.",
    ],
}
