#!/usr/bin/env bash
# Install mybooth on Raspberry Pi OS (Bookworm or newer).
set -euo pipefail

# Box-drawing helper for information and prompts; wraps long lines.
box() {
  local w=60
  local text="$1"
  local fill chunk
  printf -v fill '%*s' "$((w + 2))" ''
  fill="${fill// /─}"
  printf '┌%s┐\n' "$fill"
  while (( ${#text} > w )); do
    chunk="${text:0:w}"
    if [[ "$chunk" == *" "* ]]; then
      chunk="${chunk% *}"
    fi
    printf '│ %-*s │\n' "$w" "$chunk"
    text="${text#"$chunk"}"
    text="${text# }"
  done
  if [[ -n "$text" ]]; then
    printf '│ %-*s │\n' "$w" "$text"
  fi
  printf '└%s┘\n' "$fill"
}

msg() {
  local icon="$1"
  shift
  box "$icon $*"
}

write_launcher() {
  local output="$1"
  cat >"$output" <<EOF
[Desktop Entry]
Version=1.0
Type=Application
Name=mybooth Fotobox
Comment=Fotobox starten
Exec=/usr/bin/env sh -c 'systemctl --user import-environment DISPLAY WAYLAND_DISPLAY XAUTHORITY XDG_RUNTIME_DIR 2>/dev/null; exec systemctl --user start mybooth.service'
Path=$INSTALL_DIR
Icon=$INSTALL_DIR/images/camera2.png
Terminal=false
Categories=Graphics;Utility;
StartupNotify=false
X-GNOME-Autostart-enabled=true
EOF
}

SOURCE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LOCAL_SOURCE_DIR="$SOURCE_DIR"
INSTALL_DIR="${1:-/opt/mybooth}"
RUN_USER="${SUDO_USER:-${USER:-}}"

if [[ -z "$RUN_USER" || "$RUN_USER" == "root" ]]; then
    msg "❌" "Bitte als normaler Benutzer ausfuehren; sudo wird fuer die Installation verwendet." >&2
    exit 1
fi
if ! [[ "$RUN_USER" =~ ^[a-z_][a-z0-9_-]*$ ]]; then
    msg "❌" "Ungueltiger Benutzername: $RUN_USER" >&2
    exit 1
fi
if ! command -v sudo >/dev/null 2>&1; then
    msg "❌" "sudo wird fuer die Installation benoetigt." >&2
    exit 1
fi

RUN_GROUP="$(id -gn "$RUN_USER")"
RUN_HOME="$(getent passwd "$RUN_USER" | cut -d: -f6)"
VENV_DIR="$INSTALL_DIR/.venv"
OLD_SERVICE_FILE="/etc/systemd/system/mybooth.service"
USER_RUNTIME_DIR="/run/user/$(id -u "$RUN_USER")"
AUTOSTART_DIR="$RUN_HOME/.config/autostart"
AUTOSTART_FILE="$AUTOSTART_DIR/mybooth.desktop"
LOCK_FILE="$RUN_HOME/.mybooth.lock"
USER_SYSTEMD_DIR="$RUN_HOME/.config/systemd/user"
USER_SERVICE_FILE="$USER_SYSTEMD_DIR/mybooth.service"
MENU_APPLICATIONS_DIR="$RUN_HOME/.local/share/applications"
MENU_FILE="$MENU_APPLICATIONS_DIR/mybooth.desktop"

UPDATE_MODE=false
if [[ -f "$INSTALL_DIR/mybooth.py" ]]; then
    UPDATE_MODE=true
    msg "🔄" "Bestehende Installation in $INSTALL_DIR erkannt (mybooth.py vorhanden) - Update-Modus."
fi

msg "⚙️" "Pruefe Installer-Voraussetzungen ..."
if [[ "$UPDATE_MODE" == false ]]; then
    sudo apt-get update
    sudo apt-get install -y git
elif ! command -v git >/dev/null 2>&1; then
    sudo apt-get update
    sudo apt-get install -y git
fi

UPDATE_DIR="$(mktemp -d)"
trap 'rm -rf "$UPDATE_DIR"' EXIT
msg "⬇️" "Lade neuesten Stand von GitHub (bpw23/mybooth/master) ..."
if ! git clone --depth 1 --single-branch --branch master \
    https://github.com/bpw23/mybooth.git "$UPDATE_DIR/source"; then
    msg "❌" "GitHub-Update fehlgeschlagen; Installation abgebrochen." >&2
    exit 1
fi
SOURCE_DIR="$UPDATE_DIR/source"
GITHUB_SHA="$(git -C "$SOURCE_DIR" rev-parse HEAD)"
GITHUB_VERSION="$(git -C "$SOURCE_DIR" log -1 --format='%h %s')"
msg "🏷️" "GitHub-Version: $GITHUB_VERSION"
msg "🏷️" "GitHub-Commit: $GITHUB_SHA"

mapfile -t APT_PACKAGES < <(sed '/^[[:space:]]*#/d;/^[[:space:]]*$/d' "$SOURCE_DIR/raspberry-pi-apt-requirements.txt")
if ((${#APT_PACKAGES[@]} == 0)); then
    msg "❌" "Keine Systempakete in raspberry-pi-apt-requirements.txt gefunden." >&2
    exit 1
fi

if [[ "$UPDATE_MODE" == false ]]; then
    msg "📦" "Installiere Systempakete ..."
    sudo apt-get install -y "${APT_PACKAGES[@]}"
else
    msg "ℹ️" "Update-Modus: Systempakete bleiben unveraendert."
fi

DESKTOP_DIR="$(sudo -u "$RUN_USER" env HOME="$RUN_HOME" xdg-user-dir DESKTOP 2>/dev/null || true)"
if [[ -z "$DESKTOP_DIR" || "$DESKTOP_DIR" != /* ]]; then
    DESKTOP_DIR="$RUN_HOME/Desktop"
    if [[ -d "$RUN_HOME/desktop" && ! -d "$DESKTOP_DIR" ]]; then
        DESKTOP_DIR="$RUN_HOME/desktop"
    fi
fi
DESKTOP_FILE="$DESKTOP_DIR/mybooth.desktop"

if [[ "$UPDATE_MODE" == false ]]; then
    msg "🔌" "Richte USB-/GPIO-Rechte ein ..."
    for group in gpio plugdev dialout; do
        if getent group "$group" >/dev/null; then
            sudo usermod -a -G "$group" "$RUN_USER"
        fi
    done

    # GVFS can claim the camera before mybooth and cause "Could not claim the USB device".
    # Mask only this user's monitor; other GVFS backends remain untouched.
    if [[ -S "$USER_RUNTIME_DIR/bus" ]]; then
        sudo -u "$RUN_USER" env \
            XDG_RUNTIME_DIR="$USER_RUNTIME_DIR" \
            DBUS_SESSION_BUS_ADDRESS="unix:path=$USER_RUNTIME_DIR/bus" \
            systemctl --user mask --now gvfs-gphoto2-volume-monitor.service >/dev/null 2>&1 || true
    fi
    sudo -u "$RUN_USER" mkdir -p "$USER_SYSTEMD_DIR"
    sudo -u "$RUN_USER" ln -sfn /dev/null "$USER_SYSTEMD_DIR/gvfs-gphoto2-volume-monitor.service"

    # Apply the libgphoto2 udev rules without retriggering all USB devices.
    if command -v udevadm >/dev/null 2>&1; then
        sudo udevadm control --reload-rules
    fi
else
    msg "ℹ️" "Update-Modus: USB-/GPIO- und GVFS-Konfiguration bleibt unveraendert."
fi

msg "📁" "Kopiere Anwendung nach $INSTALL_DIR ..."
sudo mkdir -p "$INSTALL_DIR"
RSYNC_EXCLUDES=(
    --exclude='.git/'
    --exclude='.venv/'
    --exclude='__pycache__/'
    --exclude='*.log'
    --exclude='config.json'
    --exclude='counter.json'
    --exclude='uploaded_files.json'
    --exclude='uploaded_files.json.tmp'
)
if [[ "$(readlink -f "$LOCAL_SOURCE_DIR")" == "$(readlink -f "$INSTALL_DIR")" ]]; then
    RSYNC_EXCLUDES+=(--exclude='install.sh')
    msg "ℹ️" "App-Dateien werden aktualisiert; das laufende install.sh bleibt unveraendert."
fi
if [[ "$(readlink -f "$SOURCE_DIR")" != "$(readlink -f "$INSTALL_DIR")" ]]; then
    sudo rsync -a "${RSYNC_EXCLUDES[@]}" "$SOURCE_DIR/" "$INSTALL_DIR/"
else
    msg "ℹ️" "Quelle und Ziel sind identisch; Dateikopie uebersprungen."
fi
if [[ ! -f "$INSTALL_DIR/config.json" ]]; then
    if [[ -f "$LOCAL_SOURCE_DIR/config.json" ]]; then
        sudo cp "$LOCAL_SOURCE_DIR/config.json" "$INSTALL_DIR/config.json"
    elif [[ -f "$SOURCE_DIR/config.json" ]]; then
        sudo cp "$SOURCE_DIR/config.json" "$INSTALL_DIR/config.json"
    else
        msg "ℹ️" "Keine config.json gefunden; eine Standardkonfiguration wird beim ersten Start erstellt."
    fi
fi
sudo chown -R "$RUN_USER:$RUN_GROUP" "$INSTALL_DIR"

if [[ ! -x "$VENV_DIR/bin/python" ]]; then
    msg "🐍" "Erstelle Python-Umgebung ..."
    sudo -u "$RUN_USER" python3 -m venv --system-site-packages "$VENV_DIR"
fi

UPGRADE_PYTHON=false
if [[ "$UPDATE_MODE" == true ]]; then
    msg "❓" "Update-Modus: Python-Pakete der vorhandenen Umgebung behandeln."
    msg "❓" "Alle Python-Pakete installieren/aktualisieren? [j/N]"
    read -r -p "Antwort: " REPLY || REPLY=""
    case "$REPLY" in
        [jJ]|[jJ][aA]|[jJ][aA][hH]|[yY]|[yY][eE][sS]) UPGRADE_PYTHON=true ;;
    esac
    if [[ "$UPGRADE_PYTHON" == false ]]; then
        msg "ℹ️" "Bestehende Python-Pakete bleiben unveraendert; nur fehlende Pakete werden installiert."
    fi
fi

msg "📦" "Installiere Python-Pakete ..."
if [[ "$UPDATE_MODE" == true && "$UPGRADE_PYTHON" == false ]]; then
    sudo -u "$RUN_USER" "$VENV_DIR/bin/python" -m pip install --disable-pip-version-check -r "$INSTALL_DIR/requirements.txt"
else
    sudo -u "$RUN_USER" "$VENV_DIR/bin/python" -m pip install --disable-pip-version-check --upgrade pip setuptools wheel
    if [[ "$UPDATE_MODE" == true ]]; then
        sudo -u "$RUN_USER" "$VENV_DIR/bin/python" -m pip install --disable-pip-version-check --upgrade -r "$INSTALL_DIR/requirements.txt"
    else
        sudo -u "$RUN_USER" "$VENV_DIR/bin/python" -m pip install --disable-pip-version-check -r "$INSTALL_DIR/requirements.txt"
    fi
fi
msg "📷" "Pruefe gphoto2-Python-Bindings ..."
if ! sudo -u "$RUN_USER" "$VENV_DIR/bin/python" -c 'import gphoto2 as gp; gp.Camera; gp.check_result'; then
    msg "❌" "gphoto2 Python-Bindings sind nicht verfuegbar oder nicht kompatibel." >&2
    exit 1
fi

sudo -u "$RUN_USER" mkdir -p "$RUN_HOME/Pictures/fotobox/raw" "$RUN_HOME/Pictures/fotobox/complete"

msg "🖥️" "Erstelle Startmenü-Eintrag ..."
MENU_TMP="$(mktemp)"
write_launcher "$MENU_TMP"
sudo -u "$RUN_USER" mkdir -p "$MENU_APPLICATIONS_DIR"
sudo -u "$RUN_USER" install -m 644 "$MENU_TMP" "$MENU_FILE"
rm -f "$MENU_TMP"

if [[ "$UPDATE_MODE" == true ]]; then
    msg "🏷️" "Installierte GitHub-Version: $GITHUB_VERSION"
    msg "✅" "Update abgeschlossen. Systemdienst und Autostart blieben unveraendert."
    msg "🖥️" "Startmenü: $MENU_FILE"
    msg "🚀" "Fotobox neu starten: systemctl --user restart mybooth.service"
    msg "📄" "Log: $INSTALL_DIR/mybooth.log"
    exit 0
fi

# Remove the old system service so it cannot start a second instance.
if [[ -f "$OLD_SERVICE_FILE" ]]; then
    msg "⚠️" "Entferne alten mybooth-systemd-Dienst ..."
    sudo systemctl disable --now mybooth.service >/dev/null 2>&1 || true
    sudo rm -f "$OLD_SERVICE_FILE"
    sudo systemctl daemon-reload >/dev/null 2>&1 || true
fi

msg "⚙️" "Erstelle systemd-User-Dienst (Restart=on-failure) ..."
USER_SERVICE_TMP="$(mktemp)"
cat >"$USER_SERVICE_TMP" <<EOF
[Unit]
Description=mybooth Fotobox
After=graphical-session.target

[Service]
Type=simple
WorkingDirectory=$INSTALL_DIR
ExecStart=/usr/bin/flock -n $LOCK_FILE $VENV_DIR/bin/python $INSTALL_DIR/mybooth.py
Restart=on-failure
RestartSec=3

[Install]
WantedBy=graphical-session.target
EOF
sudo -u "$RUN_USER" mkdir -p "$USER_SYSTEMD_DIR"
sudo -u "$RUN_USER" install -m 644 "$USER_SERVICE_TMP" "$USER_SERVICE_FILE"
rm -f "$USER_SERVICE_TMP"

msg "🖥️" "Erstelle Desktop-Starter und Autostart mit Kamera-Icon ..."
DESKTOP_TMP="$(mktemp)"
write_launcher "$DESKTOP_TMP"
sudo -u "$RUN_USER" mkdir -p "$DESKTOP_DIR" "$AUTOSTART_DIR"
sudo -u "$RUN_USER" install -m 755 "$DESKTOP_TMP" "$DESKTOP_FILE"
if [[ "${2:-}" == "--no-start" ]]; then
    sudo -u "$RUN_USER" rm -f "$AUTOSTART_FILE"
else
    sudo -u "$RUN_USER" install -m 755 "$DESKTOP_TMP" "$AUTOSTART_FILE"
fi
rm -f "$DESKTOP_TMP"
if command -v gio >/dev/null 2>&1; then
    if [[ -S "$USER_RUNTIME_DIR/bus" ]]; then
        sudo -u "$RUN_USER" env \
            XDG_RUNTIME_DIR="$USER_RUNTIME_DIR" \
            DBUS_SESSION_BUS_ADDRESS="unix:path=$USER_RUNTIME_DIR/bus" \
            gio set "$DESKTOP_FILE" metadata::trusted true >/dev/null 2>&1 || true
    elif command -v dbus-run-session >/dev/null 2>&1; then
        sudo -u "$RUN_USER" env HOME="$RUN_HOME" \
            dbus-run-session -- gio set "$DESKTOP_FILE" metadata::trusted true >/dev/null 2>&1 || true
    fi
fi

if [[ -S "$USER_RUNTIME_DIR/bus" ]]; then
    sudo -u "$RUN_USER" XDG_RUNTIME_DIR="$USER_RUNTIME_DIR" \
        systemctl --user daemon-reload >/dev/null 2>&1 || true
fi

msg "🏷️" "Installierte GitHub-Version: $GITHUB_VERSION"
msg "✅" "Installation abgeschlossen."
if [[ "${2:-}" == "--no-start" ]]; then
    msg "ℹ️" "Autostart wurde nicht eingerichtet (--no-start)."
else
    msg "🖥️" "Autostart: $AUTOSTART_FILE"
fi
msg "⚙️" "User-Service: $USER_SERVICE_FILE (Restart=on-failure)"
msg "🚀" "Start: systemctl --user start mybooth.service"
msg "🐍" "Direktstart: $VENV_DIR/bin/python $INSTALL_DIR/mybooth.py"
msg "ℹ️" "Status: systemctl --user status mybooth.service"
msg "🖥️" "Desktop: $DESKTOP_FILE"
msg "🖥️" "Startmenü: $MENU_FILE"
msg "📄" "Log: $INSTALL_DIR/mybooth.log"
msg "⚠️" "Hinweis: Bitte einmal neu starten, damit die USB-Gruppenrechte und GVFS-Maskierung vollständig greifen."
msg "📷" "Kamera: gphoto2 --auto-detect && gphoto2 --list-config"
