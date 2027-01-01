#!/usr/bin/env bash
# Install mybooth on Raspberry Pi OS (Bookworm or newer).
set -euo pipefail

SOURCE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
INSTALL_DIR="${1:-/opt/mybooth}"
RUN_USER="${SUDO_USER:-${USER:-}}"

if [[ -z "$RUN_USER" || "$RUN_USER" == "root" ]]; then
    echo "Bitte als normaler Benutzer ausfuehren; sudo wird fuer die Installation verwendet." >&2
    exit 1
fi
if ! [[ "$RUN_USER" =~ ^[a-z_][a-z0-9_-]*$ ]]; then
    echo "Ungueltiger Benutzername: $RUN_USER" >&2
    exit 1
fi
if ! command -v sudo >/dev/null 2>&1; then
    echo "sudo wird fuer die Installation benoetigt." >&2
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

mapfile -t APT_PACKAGES < <(sed '/^[[:space:]]*#/d;/^[[:space:]]*$/d' "$SOURCE_DIR/raspberry-pi-apt-requirements.txt")
if ((${#APT_PACKAGES[@]} == 0)); then
    echo "Keine Systempakete in raspberry-pi-apt-requirements.txt gefunden." >&2
    exit 1
fi

echo "Installiere Systempakete ..."
sudo apt-get update
sudo apt-get install -y "${APT_PACKAGES[@]}"

DESKTOP_DIR="$(sudo -u "$RUN_USER" env HOME="$RUN_HOME" xdg-user-dir DESKTOP 2>/dev/null || true)"
if [[ -z "$DESKTOP_DIR" || "$DESKTOP_DIR" != /* ]]; then
    DESKTOP_DIR="$RUN_HOME/Desktop"
    if [[ -d "$RUN_HOME/desktop" && ! -d "$DESKTOP_DIR" ]]; then
        DESKTOP_DIR="$RUN_HOME/desktop"
    fi
fi
DESKTOP_FILE="$DESKTOP_DIR/mybooth.desktop"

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

echo "Kopiere Anwendung nach $INSTALL_DIR ..."
sudo mkdir -p "$INSTALL_DIR"
if [[ "$(readlink -f "$SOURCE_DIR")" != "$(readlink -f "$INSTALL_DIR")" ]]; then
    sudo rsync -a \
        --exclude='.git/' \
        --exclude='.venv/' \
        --exclude='__pycache__/' \
        --exclude='*.log' \
        --exclude='config.json' \
        --exclude='counter.json' \
        --exclude='uploaded_files.json' \
        --exclude='uploaded_files.json.tmp' \
        "$SOURCE_DIR/" "$INSTALL_DIR/"
fi
if [[ ! -f "$INSTALL_DIR/config.json" ]]; then
    if [[ ! -f "$SOURCE_DIR/config.json" ]]; then
        echo "Keine config.json zum Kopieren gefunden." >&2
        exit 1
    fi
    sudo cp "$SOURCE_DIR/config.json" "$INSTALL_DIR/config.json"
fi
sudo chown -R "$RUN_USER:$RUN_GROUP" "$INSTALL_DIR"

if [[ ! -x "$VENV_DIR/bin/python" ]]; then
    echo "Erstelle Python-Umgebung ..."
    sudo -u "$RUN_USER" python3 -m venv --system-site-packages "$VENV_DIR"
fi

echo "Installiere Python-Abhaengigkeiten ..."
sudo -u "$RUN_USER" "$VENV_DIR/bin/python" -m pip install --disable-pip-version-check --upgrade pip setuptools wheel
sudo -u "$RUN_USER" "$VENV_DIR/bin/python" -m pip install --disable-pip-version-check -r "$INSTALL_DIR/requirements.txt"
if ! sudo -u "$RUN_USER" "$VENV_DIR/bin/python" -c 'import gphoto2 as gp; gp.Camera; gp.check_result'; then
    echo "gphoto2 Python-Bindings sind nicht verfuegbar oder nicht kompatibel." >&2
    exit 1
fi

sudo -u "$RUN_USER" mkdir -p "$RUN_HOME/Pictures/fotobox/raw" "$RUN_HOME/Pictures/fotobox/complete"

# Remove the old system service so it cannot start a second instance.
if [[ -f "$OLD_SERVICE_FILE" ]]; then
    echo "Entferne alten mybooth-systemd-Dienst ..."
    sudo systemctl disable --now mybooth.service >/dev/null 2>&1 || true
    sudo rm -f "$OLD_SERVICE_FILE"
    sudo systemctl daemon-reload >/dev/null 2>&1 || true
fi

echo "Erstelle systemd-User-Dienst (Restart=on-failure) ..."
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

echo "Erstelle Desktop-Starter und Autostart mit Kamera-Icon ..."
DESKTOP_TMP="$(mktemp)"
cat >"$DESKTOP_TMP" <<EOF
[Desktop Entry]
Version=1.0
Type=Application
Name=mybooth Fotobox
Comment=Fotobox starten
Exec=/usr/bin/env sh -c 'systemctl --user import-environment DISPLAY WAYLAND_DISPLAY XAUTHORITY XDG_RUNTIME_DIR 2>/dev/null; exec systemctl --user start mybooth.service'
Path=$INSTALL_DIR
Icon=$INSTALL_DIR/images/camera2.png
Terminal=false
Categories=Graphics;
StartupNotify=false
X-GNOME-Autostart-enabled=true
EOF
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

echo "Installation abgeschlossen."
if [[ "${2:-}" == "--no-start" ]]; then
    echo "Autostart wurde nicht eingerichtet (--no-start)."
else
    echo "Autostart: $AUTOSTART_FILE"
fi
echo "User-Service: $USER_SERVICE_FILE (Restart=on-failure)"
echo "Status: systemctl --user status mybooth.service"
echo "Desktop: $DESKTOP_FILE"
echo "Log: $INSTALL_DIR/mybooth.log"
echo "Hinweis: Bitte einmal neu starten, damit die USB-Gruppenrechte und GVFS-Maskierung vollständig greifen."
echo "Kamera: gphoto2 --auto-detect && gphoto2 --list-config"
