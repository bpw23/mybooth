[![License: GPL v3](https://img.shields.io/badge/License-GPLv3-blue.svg)](https://www.gnu.org/licenses/gpl-3.0)
[![made-with-python](https://img.shields.io/badge/Made%20with-Python-1f425f.svg)](https://www.python.org/)
![GitHub code size in bytes](https://img.shields.io/github/languages/code-size/bpw23/mybooth)
![GitHub All Releases](https://github.com/bpw23/mybooth/releases)(https://img.shields.io/github/downloads/bpw23/mybooth/total)
![GitHub issues](https://img.shields.io/github/issues-raw/bpw23/mybooth)


# mybooth
a simple python photobooth app for the RaspberryPi.
Using GPIOs for the user input.

## Installation auf Raspberry Pi OS

Voraussetzung ist Raspberry Pi OS Bookworm oder neuer mit Desktop und eine per USB angeschlossene, von gphoto2 unterstützte Kamera. Den Installer aus dem Projektverzeichnis ausführen:

```bash
./install.sh
```

Der Installer lädt bei jedem Start den aktuellen `master`-Stand von GitHub und zeigt Commit und Commit-Meldung als Versionskennzeichnung an. Lokale Codeänderungen werden dabei nicht übernommen. Bestehende `config.json`-, `counter.json`- und `uploaded_files.json`-Dateien werden nicht überschrieben; fehlt eine Konfiguration, wird beim ersten Start eine Standardkonfiguration erstellt. Der Installer installiert die Systempakete, eine Python-Umgebung unter `/opt/mybooth`, die USB-/GPIO-Rechte und einen Autostart-Eintrag für die grafische Desktop-Sitzung. Ein alter `mybooth`-systemd-Dienst wird deaktiviert und entfernt.

Optional mit eigenem Installationsverzeichnis und ohne Autostart-Eintrag (der Desktop-Link bleibt erhalten):

```bash
./install.sh /opt/mybooth --no-start
```

Autostart und Log:

```text
~/.config/autostart/mybooth.desktop
/opt/mybooth/mybooth.log
```

Der Autostart verwendet die laufende grafische Desktop-Sitzung; eine separate `DISPLAY`- oder `XAUTHORITY`-Konfiguration ist nicht erforderlich.

Die installierte Anwendung mit ihrer Python-Umgebung starten:

```bash
systemctl --user start mybooth.service
# alternativ direkt:
/opt/mybooth/.venv/bin/python /opt/mybooth/mybooth.py
```

Nicht mit dem System-Python aus einem Downloadordner wie `~/Downloads/mybooth` starten; dabei werden die in `/opt/mybooth/.venv` installierten Pakete nicht gefunden.

Für die Kamera werden die udev-Regeln von `libgphoto2` und die Debian-Paket-Bindings `python3-gphoto2` benötigt. Der Installer prüft den Import der Bindings in der Python-Umgebung und lädt die udev-Regeln neu. Der GVFS-gphoto2-Monitor wird für den Installationsbenutzer maskiert, damit er die Kamera nicht vor mybooth belegt; andere GVFS-Funktionen bleiben unverändert. Nach der Installation einmal neu starten, damit die `plugdev`- und `dialout`-Gruppenrechte sowie die Maskierung vollständig greifen. Kamera und Config-Widgets können mit `gphoto2 --auto-detect` und `gphoto2 --list-config` geprüft werden.

## Desktop-Starter

Der Installer legt `mybooth.desktop` im konfigurierten XDG-Desktop-Verzeichnis des Installationsbenutzers an (üblicherweise `~/Desktop` beziehungsweise `~/desktop`) und einen entsprechenden Eintrag in `~/.config/autostart/`. Das Icon verwendet `images/camera2.png`. Desktop-Starter und Autostart verwenden dieselbe `flock`-Sperre; schon laufende Instanzen werden dadurch nicht doppelt gestartet.

## USB-Hinweis beim Start

Sobald die grafische Oberfläche gestartet ist, prüft die Anwendung, ob ein USB-Stick eingebunden ist. Ist kein Stick vorhanden, wird ein Hinweis angezeigt. Eine beliebige Tastatur-, Hardware- oder Maustaste überspringt den Hinweis. Wird währenddessen ein Stick eingebunden, setzt die Anwendung den Start automatisch fort. Anschließend folgt die FTP-Speicherprüfung.

## Fokus vor dem Countdown

Der Standard versucht, Autofokus über `main/actions/autofocusdrive` (auch `actions/autofocusdrive` oder `autofocusdrive`) auszulösen. Ob ein solcher Widget existiert und wie er heißt, hängt von Kamera, Treiber und Firmware ab. Ohne unterstützten Widget läuft der Countdown mit der bisherigen Kamera-Standardfokussierung weiter.

Bei einer abweichenden Kamera können die Widgets in `config.json` angepasst werden:

```json
{
  "focus_enabled": true,
  "focus_widgets": ["main/actions/autofocusdrive"],
  "focus_value": 1,
  "preview_fps": 5,
  "focus_timeout": 15,
  "job_timeout": 45
}
```

Vor der Aufnahme werden Live-View und das Ausgabeziel zurückgesetzt, damit eine Preview den Autofokus der Aufnahme nicht verhindern kann.

Bei einem nicht antwortenden Kamera-Job beendet das Watchdog das Programm nach dem konfigurierten Timeout mit Fehlerstatus. Die Anwendung kann über den Desktop-Starter oder beim nächsten Desktop-Login erneut gestartet werden. Upload- und Startup-Jobs haben eigene Worker und Timeouts; dabei wird zur jeweiligen Haupt- beziehungsweise Startansicht zurückgekehrt, ohne die Kamera zu blockieren.

## FTP-Speicher und automatische Löschung

Jeder erfolgreiche Upload wird in `uploaded_files.json` registriert. Beim Start wird dieses Upload-Register geprüft und ein Hinweis auf dem Bildschirm eingeblendet. Für registrierte Dateien wird das Serverdatum per FTP `MDTM` abgefragt. Dateien, die älter als 30 Tage sind, werden mit FTP `DELE` vom Server gelöscht und danach aus dem Register entfernt. Eine Löschung erfolgt nur nach erfolgreicher `MDTM`-Abfrage; bei einem `MDTM`-Fehler bleibt der Eintrag zur späteren Wiederholung erhalten.

Es werden ausschließlich vom Programm registrierte Dateien berücksichtigt; andere Serverdateien und lokale Fotos bleiben unverändert. Register-Einträge sind an Server und Upload-Pfad gebunden. Andere Server werden übersprungen, andere Pfade auf dem konfigurierten Server werden separat geprüft. Bei FTP-Fehlern bleibt der Register-Eintrag erhalten, damit die Prüfung später wiederholt werden kann. Ein beschädigtes Register wird nicht überschrieben.

Die Retention kann mit `ftp_retention_enabled`, `ftp_retention_days` und `ftp_upload_path` in `config.json` angepasst werden. `ftp_download_base_url` legt den Basis-Link für den QR-Download fest.

## Optionsmenü und Serververwaltung

Das Optionsmenü zeigt die Einstellungen jetzt als bedienbare Oberfläche an. Boolean-Werte werden per Mausklick umgeschaltet, Zahlen über `-` und `+` verändert. Text- und Listenwerte können durch einen Klick auf den Wert und anschließendes Tippen bearbeitet werden; Enter speichert, Escape bricht ab. Die Änderungen werden direkt in `config.json` geschrieben.

Links zeigt das Menü den konfigurierten FTP-Server und Upload-Pfad, die Anzahl der Dateien und Bilder sowie die Summe ihrer Dateigrößen. „Aktualisieren“ fragt die Werte erneut asynchron ab. Der Button unten löscht nach einer Sicherheitsabfrage alle erkannten Bilddateien in diesem Verzeichnis unabhängig von ihrem Alter; andere Dateitypen und andere Serververzeichnisse bleiben unverändert. Gelöschte Dateien werden auch aus `uploaded_files.json` entfernt. Die Timeouts für diese Menü-Jobs können optional über `settings_ftp_timeout` und `delete_all_timeout` konfiguriert werden.

## Testmodus ohne Raspberry-Pi-Hardware

Auf Systemen ohne `/proc/device-tree/model`, beispielsweise einem x86-Rechner mit Raspberry Pi OS Desktop, startet die Anwendung automatisch im Demo-Modus. GPIO wird dann nicht benötigt; Tastatur und Maus können verwendet werden. Eine Demo-Kamera erzeugt Testbilder, ohne gphoto2 oder USB-Kamera zu verwenden. FTP-Retention, Uploads, FTP-Abfragen und Server-Löschungen sowie das Herunterfahren des Systems sind im Demo-Modus deaktiviert.

Auf einem echten Raspberry Pi bleibt der Hardware-Modus der Standard. Der Modus kann durch den optionalen Eintrag `"demo_mode": true` oder `"demo_mode": false` in `config.json` überschrieben werden.
