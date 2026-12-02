#!/bin/bash
# Installation und Neueinrichtung von Partnership (Teil 17b)
#
# Aufruf, nachdem das Repository nach /opt/partnership geklont wurde:
#     sudo bash /opt/partnership/installation/installieren.sh
#
# Das Skript kann beliebig oft laufen. Vorhandene Schlüssel und die Datenbank
# werden nie überschrieben. Beim erneuten Aufruf stehen die bisherigen Werte
# als Vorgabe im Menü.

set -euo pipefail
# --------------------------------------------------------------- Grundlagen

ORDNER="/opt/partnership"
VORLAGEN="$ORDNER/installation"
GEHEIM="/etc/partnership"
DATEN="/var/lib/partnership"
ZERT="/etc/nginx/partnership"
KONFIG="$GEHEIM/installation.conf"
TITEL="Partnership-Installation"

PAKETE=(python3 python3-venv git sqlite3 nginx openssl nfs-common sudo whiptail wget ca-certificates)
UNITS=(partnership.service partnership-taeglich.service partnership-taeglich.timer
       partnership-frage.service partnership-frage.timer partnership-mail.service
       partnership-mail.timer partnership-nas.service partnership-nas.timer)
TIMER=(partnership-taeglich.timer partnership-frage.timer partnership-mail.timer partnership-nas.timer)

fehler() {
    echo "FEHLER: $1" >&2
    exit 1
}

[ "$(id -u)" -eq 0 ] || fehler "Bitte mit sudo starten: sudo bash $ORDNER/installation/installieren.sh"
[ -f "$ORDNER/app.py" ] || fehler "app.py nicht gefunden. Das Repository muss nach $ORDNER geklont sein."
[ -f "$ORDNER/requirements.txt" ] || fehler "requirements.txt fehlt in $ORDNER."
if [ -f "$DATEN/partnership.db" ] && [ ! -f "$GEHEIM/daten_key" ]; then
    fehler "Es gibt eine Datenbank, aber keinen $GEHEIM/daten_key. Bitte erst den Schlüssel aus der Sicherung zurückspielen, sonst sind die Einträge unlesbar."
fi
# ----------------------------------------------------- Pakete prüfen/laden

fehlende=()
for paket in "${PAKETE[@]}"; do
    if ! dpkg-query -W -f='${Status}' "$paket" 2>/dev/null | grep -q "install ok installed"; then
        fehlende+=("$paket")
    fi
done
if [ "${#fehlende[@]}" -gt 0 ]; then
    echo "Folgende Pakete fehlen und werden installiert: ${fehlende[*]}"
    apt-get update
    apt-get install -y "${fehlende[@]}"
else
    echo "Alle benötigten Pakete sind vorhanden."
fi
# ------------------------------------------------- Bisherige Werte lesen

wert_aus_konfig() {
    # wert_aus_konfig NAME VORGABE
    local wert=""
    if [ -f "$KONFIG" ]; then
        wert="$(grep -E "^$1=" "$KONFIG" | tail -n 1 | cut -d= -f2- || true)"
    fi
    echo "${wert:-$2}"
}

uhrzeit_aus_timer() {
    # uhrzeit_aus_timer DATEI VORGABE   (liest z. B. "08:00" aus OnCalendar=*-*-* 08:00:00)
    local wert=""
    if [ -f "$1" ]; then
        wert="$(grep -oE '^OnCalendar=\*-\*-\* [0-9]{2}:[0-9]{2}' "$1" | grep -oE '[0-9]{2}:[0-9]{2}$' || true)"
    fi
    echo "${wert:-$2}"
}

ADRESSE="$(wert_aus_konfig ADRESSE partnership.home.arpa)"
UHR_TAEGLICH="$(wert_aus_konfig UHRZEIT_TAEGLICH "$(uhrzeit_aus_timer /etc/systemd/system/partnership-taeglich.timer 08:00)")"
UHR_FRAGE="$(wert_aus_konfig UHRZEIT_FRAGE "$(uhrzeit_aus_timer /etc/systemd/system/partnership-frage.timer 06:00)")"
HEIMORDNER="$(getent passwd "${SUDO_USER:-root}" | cut -d: -f6)"
HEIMORDNER="${HEIMORDNER:-/root}"
# ------------------------------------------------------------------- Menü

abbruch() {
    whiptail --title "$TITEL" --msgbox "Installation abgebrochen. Es wurde nichts eingerichtet." 8 60
    exit 1
}

# Serveradresse
while true; do
    ADRESSE="$(whiptail --title "$TITEL" --inputbox \
        "Unter welchem Namen ist Partnership im Heimnetz erreichbar?\n\nDer Name muss im DNS (z. B. Pi-hole) auf diesen Server zeigen.\nEine IPv4-Adresse geht auch." \
        13 70 "$ADRESSE" 3>&1 1>&2 2>&3)" || abbruch
    if [[ "$ADRESSE" =~ ^[A-Za-z0-9]([A-Za-z0-9-]*[A-Za-z0-9])?(\.[A-Za-z0-9]([A-Za-z0-9-]*[A-Za-z0-9])?)*$ ]]; then
        break
    fi
    whiptail --title "$TITEL" --msgbox "\"$ADRESSE\" ist kein gültiger Name.\nErlaubt sind Buchstaben, Ziffern, Bindestriche und Punkte." 9 70
done
if [[ "$ADRESSE" =~ ^[0-9.]+$ ]]; then
    SAN="IP:$ADRESSE"
else
    SAN="DNS:$ADRESSE"
fi
for ip in $(hostname -I 2>/dev/null); do
    case "$ip" in *:*) continue ;; esac   # IPv6 auslassen
    [ "IP:$ip" = "$SAN" ] || SAN="$SAN,IP:$ip"
done
# Zertifikat
zert_passt() {
    # Gibt es Zertifikat und Schlüssel, gehören sie zusammen und ist das Zertifikat noch gültig?
    [ -f "$ZERT/server.crt" ] && [ -f "$ZERT/server.key" ] || return 1
    [ "$(openssl x509 -in "$ZERT/server.crt" -noout -pubkey 2>/dev/null)" = \
      "$(openssl pkey -in "$ZERT/server.key" -pubout 2>/dev/null)" ] || return 1
    openssl x509 -in "$ZERT/server.crt" -noout -checkend 0 >/dev/null 2>&1
}

eintraege=()
text="Wie soll Partnership zu seinem HTTPS-Zertifikat kommen?"
if zert_passt; then
    bis="$(openssl x509 -in "$ZERT/server.crt" -noout -enddate | cut -d= -f2)"
    namen="$(openssl x509 -in "$ZERT/server.crt" -noout -ext subjectAltName 2>/dev/null | tail -n +2 | xargs || true)"
    text="$text\n\nVorhanden: gültig bis $bis\n$namen"
    eintraege+=("behalten" "Vorhandenes Zertifikat behalten")
fi
eintraege+=("ca"      "Antrag für eigene Zertifizierungsstelle (CA-VM)"
            "dateien" "Fertige Zertifikatsdateien angeben"
            "selbst"  "Kleine Zertifizierungsstelle hier erstellen")
ZERT_ART="$(whiptail --title "$TITEL" --menu "$text" 20 76 4 "${eintraege[@]}" 3>&1 1>&2 2>&3)" || abbruch

ZERT_DATEI=""
SCHLUESSEL_DATEI=""
if [ "$ZERT_ART" = "dateien" ]; then
    while true; do
        ZERT_DATEI="$(whiptail --title "$TITEL" --inputbox "Pfad zum Zertifikat (PEM, z. B. server.crt):" \
            10 70 "$HEIMORDNER/server.crt" 3>&1 1>&2 2>&3)" || abbruch
        SCHLUESSEL_DATEI="$(whiptail --title "$TITEL" --inputbox "Pfad zum privaten Schlüssel (PEM, z. B. server.key):" \
            10 70 "$HEIMORDNER/server.key" 3>&1 1>&2 2>&3)" || abbruch
        if [ -f "$ZERT_DATEI" ] && [ -f "$SCHLUESSEL_DATEI" ] && \
           [ "$(openssl x509 -in "$ZERT_DATEI" -noout -pubkey 2>/dev/null)" = \
             "$(openssl pkey -in "$SCHLUESSEL_DATEI" -pubout 2>/dev/null)" ] && \
           openssl x509 -in "$ZERT_DATEI" -noout -checkend 0 >/dev/null 2>&1; then
            break
        fi
        whiptail --title "$TITEL" --msgbox "Die Dateien fehlen, passen nicht zusammen oder das Zertifikat ist abgelaufen." 8 70
    done
fi
# Uhrzeiten
uhrzeit_fragen() {
    # uhrzeit_fragen TEXT VORGABE   (gibt HH:MM aus)
    local wert="$2"
    while true; do
        wert="$(whiptail --title "$TITEL" --inputbox "$1 (HH:MM)" 9 70 "$wert" 3>&1 1>&2 2>&3)" || abbruch
        if [[ "$wert" =~ ^([01][0-9]|2[0-3]):[0-5][0-9]$ ]]; then
            echo "$wert"
            return
        fi
        whiptail --title "$TITEL" --msgbox "Bitte die Uhrzeit als HH:MM angeben, z. B. 08:00." 8 60
    done
}
UHR_TAEGLICH="$(uhrzeit_fragen "Um wie viel Uhr kommt das tägliche Update?" "$UHR_TAEGLICH")"
UHR_FRAGE="$(uhrzeit_fragen "Um wie viel Uhr kommt die Frage des Tages?" "$UHR_FRAGE")"

# Kartendaten
KARTE="nein"
if [ -f "$DATEN/orte.db" ] && [ -f "$DATEN/welt.json" ]; then
    whiptail --title "$TITEL" --defaultno --yesno \
        "Die Kartendaten sind schon da.\n\nTrotzdem neu herunterladen (gut 20 MB)?" 10 70 && KARTE="ja"
else
    whiptail --title "$TITEL" --yesno \
        "Kartendaten für die Weltkarte herunterladen (gut 20 MB)?\n\nQuellen: GeoNames (CC BY 4.0) und Natural Earth (gemeinfrei)." 11 70 && KARTE="ja"
fi

# Zusammenfassung
whiptail --title "$TITEL" --yesno \
    "Bitte prüfen:\n\nAdresse:          https://$ADRESSE\nZertifikat:       $ZERT_ART\nTägliches Update: $UHR_TAEGLICH Uhr\nFrage des Tages:  $UHR_FRAGE Uhr\nKartendaten:      $KARTE\n\nJetzt einrichten?" \
    17 70 || abbruch
# --------------------------------------------- Benutzer, Ordner, Konfiguration

if ! id partnership >/dev/null 2>&1; then
    adduser --system --group --home "$DATEN" partnership
fi
install -d -o partnership -g partnership -m 750 "$DATEN"
install -d -o root -g partnership -m 750 "$GEHEIM"
install -d -o root -g root -m 700 "$ZERT"

cat > "$KONFIG" <<KONFIGENDE
# Partnership-Einstellungen, geschrieben von installation/installieren.sh
ADRESSE=$ADRESSE
UHRZEIT_TAEGLICH=$UHR_TAEGLICH
UHRZEIT_FRAGE=$UHR_FRAGE
KONFIGENDE
chmod 640 "$KONFIG"
chown root:partnership "$KONFIG"
echo "Einstellungen in $KONFIG gespeichert."

# ------------------------------------------------ Python-Umgebung (.venv)

EIGENTUEMER="$(stat -c %U "$ORDNER")"   # wem der Programmordner gehört, dem gehört auch .venv
if [ ! -x "$ORDNER/.venv/bin/python" ]; then
    echo "Lege .venv an ..."
    sudo -u "$EIGENTUEMER" python3 -m venv "$ORDNER/.venv"
fi
echo "Installiere Python-Pakete aus requirements.txt ..."
sudo -u "$EIGENTUEMER" "$ORDNER/.venv/bin/pip" install -q -r "$ORDNER/requirements.txt"
PY="$ORDNER/.venv/bin/python"
# ----------------------------------------- Schlüssel (nur wenn sie fehlen)

if [ ! -f "$GEHEIM/secret_key" ]; then
    ( umask 027; "$PY" -c "import secrets; print(secrets.token_hex(32))" > "$GEHEIM/secret_key" )
    chown root:partnership "$GEHEIM/secret_key"
    chmod 640 "$GEHEIM/secret_key"
    echo "secret_key angelegt."
fi

if [ ! -f "$GEHEIM/daten_key" ]; then
    "$PY" "$ORDNER/schluessel_erzeugen.py"
    NEUER_DATENSCHLUESSEL="ja"
fi

if [ ! -f "$GEHEIM/vapid_private.pem" ]; then
    "$PY" "$ORDNER/vapid_erzeugen.py"
fi
# ------------------------------------------------------------- Zertifikat

case "$ZERT_ART" in
    ca)
        if [ ! -f "$ZERT/server.key" ]; then
            ( umask 077; openssl genrsa -out "$ZERT/server.key" 2048 )
        fi
        openssl req -new -key "$ZERT/server.key" -subj "/CN=$ADRESSE" -out "$HEIMORDNER/server.csr"
        cat > "$HEIMORDNER/server.ext" <<EXTENDE
basicConstraints = CA:FALSE
keyUsage = critical, digitalSignature, keyEncipherment
extendedKeyUsage = serverAuth
subjectAltName = $SAN
EXTENDE
        chown "${SUDO_USER:-root}:" "$HEIMORDNER/server.csr" "$HEIMORDNER/server.ext"
        echo "Antrag $HEIMORDNER/server.csr und $HEIMORDNER/server.ext geschrieben."
        ;;
    dateien)
        install -o root -g root -m 644 "$ZERT_DATEI" "$ZERT/server.crt.neu"
        install -o root -g root -m 600 "$SCHLUESSEL_DATEI" "$ZERT/server.key.neu"
        mv "$ZERT/server.crt.neu" "$ZERT/server.crt"
        mv "$ZERT/server.key.neu" "$ZERT/server.key"
        echo "Zertifikat übernommen."
        ;;
    selbst)
        # Kleine Zertifizierungsstelle nur für diesen einen Server. Ihr Schlüssel
        # wird nach dem Unterschreiben gelöscht und liegt danach nirgends.
        arbeit="$(mktemp -d)"
        openssl genrsa -out "$arbeit/ca.key" 4096 2>/dev/null
        openssl req -x509 -new -key "$arbeit/ca.key" -sha256 -days 3650 \
            -subj "/CN=Partnership-CA $ADRESSE" \
            -addext "basicConstraints=critical,CA:TRUE" \
            -addext "keyUsage=critical,keyCertSign,cRLSign" \
            -out "$arbeit/ca.crt"
        ( umask 077; openssl genrsa -out "$arbeit/server.key" 2048 2>/dev/null )
        openssl req -new -key "$arbeit/server.key" -subj "/CN=$ADRESSE" -out "$arbeit/server.csr"
        printf 'basicConstraints = CA:FALSE\nkeyUsage = critical, digitalSignature, keyEncipherment\nextendedKeyUsage = serverAuth\nsubjectAltName = %s\n' \
            "$SAN" > "$arbeit/server.ext"
        openssl x509 -req -in "$arbeit/server.csr" -CA "$arbeit/ca.crt" -CAkey "$arbeit/ca.key" \
            -CAcreateserial -days 825 -sha256 -extfile "$arbeit/server.ext" -out "$arbeit/server.crt" 2>/dev/null
        install -o root -g root -m 644 "$arbeit/server.crt" "$ZERT/server.crt"
        install -o root -g root -m 600 "$arbeit/server.key" "$ZERT/server.key"
        install -o "${SUDO_USER:-root}" -m 644 "$arbeit/ca.crt" "$HEIMORDNER/partnership-ca.crt"
        rm -rf "$arbeit"
        echo "Zertifikat erstellt. Fürs Handy: $HEIMORDNER/partnership-ca.crt"
        ;;
esac
# ----------------------------------------- systemd, Hilfsskript, sudoers

for unit in "${UNITS[@]}"; do
    case "$unit" in
        partnership-taeglich.timer) uhr="$UHR_TAEGLICH" ;;
        partnership-frage.timer)    uhr="$UHR_FRAGE" ;;
        *)                          uhr="" ;;
    esac
    sed -e "s|@UHRZEIT@|$uhr|g" "$VORLAGEN/$unit" > "/etc/systemd/system/$unit"
    chmod 644 "/etc/systemd/system/$unit"
done
echo "systemd-Dateien eingerichtet."

install -o root -g root -m 755 "$VORLAGEN/partnership-nfs" /usr/local/sbin/partnership-nfs
sudoers_neu="$(mktemp)"
cp "$VORLAGEN/sudoers-partnership" "$sudoers_neu"
if visudo -cf "$sudoers_neu" >/dev/null; then
    install -o root -g root -m 440 "$sudoers_neu" /etc/sudoers.d/partnership
    rm -f "$sudoers_neu"
else
    rm -f "$sudoers_neu"
    fehler "Die sudoers-Datei ist fehlerhaft und wurde NICHT installiert."
fi
echo "Hilfsskript und sudoers-Zeile für die NAS-Sicherung eingerichtet."

# ------------------------------------------------------------------ nginx

NGINX_STATUS="nginx-Seite eingerichtet."
if zert_passt; then
    seite="/etc/nginx/sites-available/partnership"
    [ -f "$seite" ] && cp "$seite" "$seite.vorher"
    sed -e "s|@ADRESSE@|$ADRESSE|g" "$VORLAGEN/nginx-partnership" > "$seite"
    ln -sf "$seite" /etc/nginx/sites-enabled/partnership
    if nginx -t 2>/dev/null; then
        rm -f "$seite.vorher"
    else
        if [ -f "$seite.vorher" ]; then mv "$seite.vorher" "$seite"; else rm -f "$seite" /etc/nginx/sites-enabled/partnership; fi
        fehler "nginx meldet einen Fehler in der Konfiguration. Die alte Seite wurde wiederhergestellt. Details: sudo nginx -t"
    fi
else
    NGINX_STATUS="nginx-Seite noch NICHT eingerichtet, weil das Zertifikat fehlt."
fi
# ------------------------------------------------------------- Kartendaten

KARTE_STATUS=""
if [ "$KARTE" = "ja" ]; then
    arbeit="$(mktemp -d)"
    chmod 755 "$arbeit"
    echo "Lade Kartendaten ..."
    if wget -q -O "$arbeit/cities1000.zip" https://download.geonames.org/export/dump/cities1000.zip && \
       wget -q -O "$arbeit/laender.geojson" \
           https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_50m_admin_0_countries.geojson && \
       python3 -m zipfile -e "$arbeit/cities1000.zip" "$arbeit/"; then
        chmod 644 "$arbeit"/*
        if ( cd "$ORDNER" && sudo -u partnership "$PY" karte_aufbereiten.py "$arbeit/cities1000.txt" "$arbeit/laender.geojson" ); then
            KARTE_STATUS="Kartendaten aufbereitet."
        else
            KARTE_STATUS="ACHTUNG: Kartendaten konnten nicht aufbereitet werden."
        fi
    else
        KARTE_STATUS="ACHTUNG: Kartendaten konnten nicht geladen werden. Später das Skript erneut starten."
    fi
    rm -rf "$arbeit"
fi
# ---------------------------------------------------------- Dienste starten

systemctl daemon-reload
systemctl enable --now "${TIMER[@]}"
systemctl enable partnership.service
systemctl restart partnership.service
if zert_passt; then
    systemctl enable nginx
    systemctl reload nginx || systemctl restart nginx
fi
sleep 3

if systemctl is-active --quiet partnership.service; then
    status="Partnership läuft."
else
    status="ACHTUNG: Partnership ist nicht gestartet.\nFehlersuche: journalctl -u partnership.service -n 50"
fi

# Erreicht der Server die Push-Dienste von Apple und Google?
push="$("$PY" - <<'PRUEFENDE'
import urllib.error, urllib.request
fehlt = []
for name, url in (("Apple", "https://web.push.apple.com"), ("Google", "https://fcm.googleapis.com")):
    try:
        urllib.request.urlopen(url, timeout=10)
    except urllib.error.HTTPError:
        pass                      # eine Antwort, auch ein Fehlercode, heißt: erreichbar
    except OSError:
        fehlt.append(name)
print("Push-Dienste erreichbar." if not fehlt else "ACHTUNG: nicht erreichbar: " + ", ".join(fehlt) + ". Ohne sie gibt es keine Mitteilungen.")
PRUEFENDE
)"
# ----------------------------------------------------------- Zusammenfassung

hinweis=""
case "$ZERT_ART" in
    ca)     hinweis="Zertifikat: $HEIMORDNER/server.csr und server.ext auf der CA-VM unterschreiben,\nserver.crt nach $ZERT/ legen und das Skript erneut starten (\"behalten\")." ;;
    selbst) hinweis="Zertifikat: $HEIMORDNER/partnership-ca.crt auf jedes Gerät bringen und ihm vertrauen." ;;
esac
if [ "${NEUER_DATENSCHLUESSEL:-nein}" = "ja" ]; then
    hinweis="$hinweis\n\nWICHTIG: $GEHEIM/daten_key getrennt von der Datenbank sichern!"
fi

whiptail --title "$TITEL" --msgbox \
    "Fertig.\n\n$status\n$NGINX_STATUS\n$push\n$KARTE_STATUS\n\nAdresse im Browser: https://$ADRESSE\nKonten richtest du beim ersten Öffnen im Browser ein.\n\n$hinweis" \
    22 78 || true

echo "Fertig. https://$ADRESSE"
