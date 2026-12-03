# Partnership installieren

Partnership ist eine Web-App für zwei Personen: Zyklus und Vorhersage, Tageseinträge, Frage des Tages, Meilensteine mit Weltkarte und Mail-Benachrichtigungen. Sie läuft auf einem eigenen Server im Heimnetz. Gesundheitsdaten werden verschlüsselt in der Datenbank gespeichert und verlassen den Server nicht. Ausnahme sind Push-Mitteilungen über die Dienste von Apple und Google.

## Voraussetzungen

- Ein Server mit **Ubuntu 24.04** (eine VM reicht), erreichbar im Heimnetz, mit Internetzugang für Pakete und Push-Mitteilungen.
- Ein Benutzer mit `sudo`-Rechten.
- Ein **Name im Heimnetz-DNS**, z. B. `partnership.home.arpa`, der auf die IP des Servers zeigt. `home.arpa` ist für Heimnetze vorgesehen ([RFC 8375](https://www.rfc-editor.org/rfc/rfc8375)). Bei Pi-hole geht das unter „Local DNS → DNS Records“.
- Für Push aufs iPhone: iOS 16.4 oder neuer ([WebKit: Web Push for Web Apps on iOS and iPadOS](https://webkit.org/blog/13878/web-push-for-web-apps-on-ios-and-ipados/)).

Von unterwegs erreicht man Partnership nur über ein VPN ins Heimnetz (z. B. WireGuard). Partnership ist nicht für das offene Internet gedacht.

## 1. Code holen

```bash
sudo git clone <Adresse des Repositorys> /opt/partnership
sudo chown -R "$USER": /opt/partnership
```

Der Ordner muss genau `/opt/partnership` heißen. Er gehört dem Benutzer, der den Code pflegt, nicht dem Dienst.

## 2. Installationsskript starten

```bash
sudo bash /opt/partnership/installation/installieren.sh
```

Das Skript installiert die fehlenden Pakete (`python3-venv`, `nginx`, `openssl`, `nfs-common`, `whiptail` und weitere) und fragt dann in einem Menü:

| Frage | Vorgabe |
|---|---|
| Neu installieren oder aus einer Sicherung wiederherstellen | neu installieren (siehe Abschnitt 6) |
| Serveradresse | `partnership.home.arpa` |
| HTTPS-Zertifikat | siehe unten |
| Uhrzeit des täglichen Updates | 08:00 |
| Uhrzeit der Frage des Tages | 06:00 |
| Kartendaten herunterladen (gut 20 MB) | ja |

Nach der Zusammenfassung richtet es alles ein:
- den Systembenutzer `partnership` und die Ordner
- die Python-Umgebung aus `requirements.txt`
- die Schlüssel
- das Zertifikat
- die systemd-Dienste und -Timer
- die nginx-Seite

Das Skript kann jederzeit erneut laufen, z. B. um Uhrzeiten zu ändern. Vorhandene Schlüssel und die Datenbank überschreibt es nie.

### Das HTTPS-Zertifikat

Ohne vertrauenswürdiges HTTPS gibt es keine App-Installation und keine Push-Mitteilungen. Das Skript bietet drei Wege:

- **selbst:** Das Skript erstellt eine kleine Zertifizierungsstelle nur für diesen Server und unterschreibt damit das Server-Zertifikat. Ihr eigener Schlüssel wird danach sofort gelöscht. Die Datei `partnership-ca.crt` liegt anschließend im Home-Ordner und muss auf jedes Gerät (Abschnitt 3). Das Server-Zertifikat gilt 825 Tage, so lange, wie Apple höchstens erlaubt ([Apple: Requirements for trusted certificates](https://support.apple.com/en-us/103769)). Danach das Skript erneut mit „selbst“ starten und die neue `partnership-ca.crt` verteilen.
- **ca:** für eine schon vorhandene eigene Zertifizierungsstelle. Das Skript legt `server.csr` und `server.ext` in den Home-Ordner. Auf dem Rechner mit der Zertifizierungsstelle unterschreibt man so:
  ```bash
  openssl x509 -req -in server.csr -CA ca.crt -CAkey ca.key -CAcreateserial \
    -days 825 -sha256 -extfile server.ext -out server.crt
  ```
  `server.crt` kommt nach `/etc/nginx/partnership/`. Danach das Skript erneut starten und „behalten“ wählen.
- **dateien:** fertiges Zertifikat und Schlüssel (PEM) angeben.

## 3. Zertifikat auf die Geräte bringen

Nur nötig bei „selbst“ oder „ca“. Die Datei `partnership-ca.crt` bzw. `ca.crt` ist öffentlich und darf z. B. per Mail verschickt werden. Den Schlüssel einer Zertifizierungsstelle gibt man nie weiter.

**iPhone:** Die Datei in Mail oder Dateien antippen, dann unter **Einstellungen → Profil geladen** installieren. Danach unter **Einstellungen → Allgemein → Info → Zertifikatsvertrauenseinstellungen** das volle Vertrauen einschalten ([Apple Support 102390](https://support.apple.com/de-de/102390)).

**Android:** In den Einstellungen nach „Zertifikat“ suchen, dann **CA-Zertifikat installieren** und die Datei wählen. Der genaue Weg hängt vom Hersteller ab.

**Windows (Edge, Chrome):** Die Datei doppelklicken, **Zertifikat installieren → Aktueller Benutzer → Vertrauenswürdige Stammzertifizierungsstellen**. Danach den Browser neu starten.

## 4. Einrichten im Browser

1. `https://partnership.home.arpa` (bzw. die eigene Adresse) öffnen.
2. Beim ersten Aufruf erscheint die Einrichtung. Dort legt man das **Hauptkonto** und das **Partnerkonto** an.
3. Als App installieren:
   - iPhone: in Safari Teilen → **Zum Home-Bildschirm**
   - Android: in Chrome Menü → **App installieren**
4. Die App vom Home-Bildschirm öffnen, dann Profil → **Mitteilungen** → **Mitteilungen einschalten**. Auf dem iPhone geht das nur in der installierten App, nicht in Safari.
5. Unter Profil → **Sicherung und Server** eine Kontakt-E-Mail für die Push-Dienste eintragen und die Sicherung aufs NAS (NFS) einrichten.

## 5. Sicherung

**Das Wichtigste:** `/etc/partnership/daten_key` getrennt von der Datenbank sichern, z. B. im Passwort-Manager. Ohne diesen Schlüssel ist die Datenbank nicht lesbar. Er gehört deshalb nicht in dieselbe Sicherung wie die Datenbank.

```bash
sudo cat /etc/partnership/daten_key
```

Die Sicherung aufs NAS stellt man im Browser ein. Sie legt `partnership_<Datum>.db.gz` (die Datenbank) und `partnership_<Datum>.code.bundle` (der Code samt Git-Verlauf) ab.

**Empfehlung:** Auch `/etc/partnership/vapid_private.pem` sichern. Mit ihm bleiben die Push-Anmeldungen der Geräte nach einer Wiederherstellung gültig. Ohne ihn schaltet man die Mitteilungen auf jedem Gerät einmal neu ein.

## 6. Wiederherstellen auf einem neuen Server

Man braucht eine Sicherung `partnership_<Datum>.db.gz` (auf dem NAS oder auf den Server kopiert, z. B. per `scp`) und den **passenden** `daten_key`. `vapid_private.pem` ist freiwillig.

1. Code holen wie in Abschnitt 1. Statt aus dem Repository geht das auch aus der Sicherung: `sudo git clone partnership_<Datum>.code.bundle /opt/partnership`.
2. Das Installationsskript starten und **„Aus einer Sicherung wiederherstellen“** wählen:
   ```bash
   sudo bash /opt/partnership/installation/installieren.sh
   ```
3. Die Sicherung wählen: aus einem Ordner auf dem Server oder direkt vom NAS. Für das NAS gibt man Server, Freigabe und Ordner so an wie im Browser unter „Sicherung und Server“. Das NAS wird dafür nur lesend und nur kurz eingehängt.
4. Den `daten_key` einfügen oder den Pfad zu einer Datei angeben. Das Skript prüft, ob er zur Sicherung passt, und fragt sonst noch einmal.
5. Auf Wunsch den Pfad zu `vapid_private.pem` angeben.
6. Danach folgt das normale Menü (Adresse, Zertifikat, Uhrzeiten, Karte).

Zurückgespielt wird erst nach der letzten Bestätigung „Jetzt einrichten?“. Bricht man vorher ab, ist nichts geändert. Eine vorhandene Datenbank und vorhandene Schlüssel löscht das Skript nicht, sondern benennt sie um in `….vor-wiederherstellung-<Datum>`.

Danach meldet man sich mit den bisherigen Benutzernamen und Passwörtern an. Ohne `vapid_private.pem` schaltet man die Mitteilungen auf jedem Gerät einmal neu ein. Mit einem neuen Zertifikat („selbst“) muss die neue `partnership-ca.crt` auf jedes Gerät (Abschnitt 3).

Tipp: Läuft das Skript über SSH, startet man es am besten in `tmux`. Dann läuft es weiter, auch wenn die Verbindung abbricht.

### Von Hand, falls das Skript nicht hilft

1. Abschnitt 1 und 2 wie oben (dabei „Neu installieren“ wählen).
2. Dienste anhalten:
   ```bash
   sudo systemctl stop partnership.service partnership-taeglich.timer partnership-frage.timer partnership-mail.timer partnership-nas.timer
   ```
3. Schlüssel zurückspielen. Der Inhalt kommt aus der eigenen Sicherung:
   ```bash
   sudo nano /etc/partnership/daten_key
   sudo nano /etc/partnership/vapid_private.pem      # falls gesichert
   ```
4. Datenbank zurückspielen:
   ```bash
   gunzip -c partnership_<Datum>.db.gz | sudo tee /var/lib/partnership/partnership.db > /dev/null
   sudo rm -f /var/lib/partnership/partnership.db-wal /var/lib/partnership/partnership.db-shm
   sudo chown partnership:partnership /var/lib/partnership/partnership.db
   sudo chmod 600 /var/lib/partnership/partnership.db
   ```
5. Das Installationsskript noch einmal laufen lassen (alles bestätigen). Es startet die Dienste wieder.

Passt `daten_key` nicht zur Datenbank, startet die App nicht und meldet das in `journalctl -u partnership.service`.

## 7. Aktualisieren

```bash
cd /opt/partnership
git pull
sudo bash installation/installieren.sh
```

Das Skript übernimmt neue Python-Pakete und Units und startet die App neu. Danach die App auf den Geräten einmal schließen und neu öffnen.

## 8. Deinstallieren

```bash
sudo bash /opt/partnership/installation/deinstallieren.sh
```

Das Skript bietet zwei Stufen:

- **dienste:** hält Partnership an und entfernt Dienste, Timer, die nginx-Seite, die sudoers-Zeile und das NAS-Hilfsskript. Datenbank, Schlüssel und Zertifikat bleiben. Mit `installieren.sh` ist danach alles wieder da.
- **alles:** löscht zusätzlich `/var/lib/partnership`, `/etc/partnership`, `/etc/nginx/partnership` und den Systembenutzer `partnership`. Zur Bestätigung muss man `LÖSCHEN` eintippen. Vorher zeigt das Skript, wann die letzte NAS-Sicherung lief. An die Daten kommt man danach nur noch über eine Sicherung und den passenden `daten_key`.

In beiden Fällen bleiben der Code in `/opt/partnership` und die Pakete. Den Code löscht man bei Bedarf mit `sudo rm -r /opt/partnership`. Das Zertifikat auf den Geräten entfernt man dort von Hand.

## Was wo liegt

| Was | Wo |
|---|---|
| Code | `/opt/partnership` |
| Datenbank, Kartendaten | `/var/lib/partnership` (gehört `partnership`) |
| Schlüssel, Einstellungen des Skripts | `/etc/partnership` (root, Gruppe `partnership`) |
| Zertifikat | `/etc/nginx/partnership` |
| Dienste und Timer | `/etc/systemd/system/partnership*` |
| NAS-Hilfsskript | `/usr/local/sbin/partnership-nfs`, `/etc/sudoers.d/partnership` |

Fehlersuche:
```bash
systemctl status partnership.service --no-pager
journalctl -u partnership.service -n 50 --no-pager
systemctl list-timers 'partnership*' --no-pager
sudo nginx -t
```

## Datenquellen

- Orte: [GeoNames](https://www.geonames.org/), Lizenz [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
- Ländergrenzen: [Natural Earth](https://www.naturalearthdata.com/), gemeinfrei

## KI-Nutzung

- Der Code wurde mit Hilfe von Claude Code geschrieben.
