#!/bin/bash
# Deinstallation von Partnership (Teil 23b)
#
# Aufruf:
#     sudo bash /opt/partnership/installation/deinstallieren.sh
#
# Stufe 1 ("dienste") entfernt Dienste, Timer, nginx-Seite, sudoers-Zeile und
# Hilfsskript. Daten, Schlüssel, Zertifikat und Code bleiben. installieren.sh
# richtet danach alles wieder ein.
# Stufe 2 ("alles") löscht zusätzlich Datenbank, Schlüssel, Zertifikat und den
# Systembenutzer partnership.
# /opt/partnership und die Pakete bleiben immer.

set -euo pipefail
# --------------------------------------------------------------- Grundlagen

ORDNER="/opt/partnership"
GEHEIM="/etc/partnership"
DATEN="/var/lib/partnership"
ZERT="/etc/nginx/partnership"
NAS="/mnt/partnership-nas"
TITEL="Partnership-Deinstallation"

UNITS=(partnership.service partnership-taeglich.service partnership-taeglich.timer
       partnership-frage.service partnership-frage.timer partnership-mail.service
       partnership-mail.timer partnership-nas.service partnership-nas.timer)

if [ "$(id -u)" -ne 0 ]; then
    echo "FEHLER: Bitte mit sudo starten: sudo bash $ORDNER/installation/deinstallieren.sh" >&2
    exit 1
fi

abbruch() {
    whiptail --title "$TITEL" --msgbox "Abgebrochen. Es wurde nichts geändert." 8 60
    exit 1
}
# ------------------------------------------------------------------- Menü

STUFE="$(whiptail --title "$TITEL" --menu "Was soll entfernt werden?" 14 78 2 \
    "dienste" "Nur Dienste entfernen (Daten, Schlüssel und Code bleiben)" \
    "alles"   "Alles löschen: auch Datenbank, Schlüssel und Zertifikat" 3>&1 1>&2 2>&3)" || abbruch

if [ "$STUFE" = "dienste" ]; then
    whiptail --title "$TITEL" --yesno \
        "Partnership wird angehalten und die Dienste werden entfernt.\n\nDatenbank, Schlüssel, Zertifikat und Code bleiben. Mit installieren.sh ist alles wieder da.\n\nFortfahren?" \
        13 70 || abbruch
else
    letzte=""
    if [ -f "$DATEN/partnership.db" ]; then
        letzte="$(sqlite3 -readonly "$DATEN/partnership.db" \
            "SELECT wert FROM einstellungen WHERE name = 'sicherung_letzter_erfolg'" 2>/dev/null || true)"
    fi
    eingabe="$(whiptail --title "$TITEL" --inputbox \
        "ACHTUNG: Datenbank, Schlüssel und Zertifikat werden endgültig gelöscht.\n\nLetzte NAS-Sicherung: ${letzte:-keine bekannt}\nOhne Sicherung UND passenden daten_key sind eure Einträge verloren.\n\nZum Bestätigen LÖSCHEN eintippen:" \
        16 76 3>&1 1>&2 2>&3)" || abbruch
    [ "$eingabe" = "LÖSCHEN" ] || abbruch
fi
# ---------------------------------------------------- Dienste und Timer

for unit in "${UNITS[@]}"; do
    systemctl disable --now "$unit" 2>/dev/null || true
done
for unit in "${UNITS[@]}"; do
    rm -f "/etc/systemd/system/$unit"
done
systemctl daemon-reload
systemctl reset-failed 'partnership*' 2>/dev/null || true
echo "Dienste und Timer entfernt."
# -------------------------------------------------------------------- NAS

NAS_STATUS=""
if findmnt -rn --mountpoint "$NAS" >/dev/null 2>&1; then
    umount "$NAS" || NAS_STATUS="ACHTUNG: $NAS ließ sich nicht aushängen. Später: sudo umount $NAS"
fi
if [ -z "$NAS_STATUS" ]; then
    rmdir "$NAS" 2>/dev/null || true
fi
# ---------------------------------------- nginx, sudoers, Hilfsskript

rm -f /etc/nginx/sites-enabled/partnership /etc/nginx/sites-available/partnership
NGINX_STATUS="nginx-Seite entfernt."
if nginx -t 2>/dev/null; then
    systemctl reload nginx 2>/dev/null || true
else
    NGINX_STATUS="ACHTUNG: nginx meldet einen Fehler in einer anderen Seite. Details: sudo nginx -t"
fi
rm -f /etc/sudoers.d/partnership /usr/local/sbin/partnership-nfs
echo "$NGINX_STATUS sudoers-Zeile und Hilfsskript entfernt."
# ------------------------------------------------- Stufe 2: alles löschen

if [ "$STUFE" = "alles" ]; then
    rm -rf "$DATEN" "$GEHEIM" "$ZERT"
    if id partnership >/dev/null 2>&1; then
        userdel partnership || echo "ACHTUNG: Benutzer partnership ließ sich nicht löschen."
    fi
    if getent group partnership >/dev/null; then
        groupdel partnership || echo "ACHTUNG: Gruppe partnership ließ sich nicht löschen."
    fi
    echo "Datenbank, Schlüssel, Zertifikat und Systembenutzer gelöscht."
    REST="Gelöscht: $DATEN, $GEHEIM, $ZERT und der Benutzer partnership."
else
    REST="Geblieben: $DATEN, $GEHEIM und $ZERT.\nWieder einrichten: sudo bash $ORDNER/installation/installieren.sh"
fi
# ----------------------------------------------------------- Zusammenfassung

whiptail --title "$TITEL" --msgbox \
    "Fertig. Partnership läuft nicht mehr.\n\n$NGINX_STATUS\n$NAS_STATUS\n$REST\n\nImmer geblieben: der Code in $ORDNER und die Pakete.\nCode löschen: sudo rm -r $ORDNER" \
    18 78 || true

echo "Fertig."

