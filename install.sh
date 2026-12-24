#!/bin/bash

set -euo pipefail

APP_NAME="ArchStore"
APP_ID="archstore"
INSTALL_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/archstore"
BIN_DIR="${XDG_BIN_HOME:-$HOME/.local/bin}"
DESKTOP_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
ICON_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/icons/hicolor/scalable/apps"
CONFIG_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/archstore"
SOURCE_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"

usage() {
    cat <<'EOF'
Usage: ./install.sh [--uninstall] [--purge]

  --uninstall  Remove ArchStore and its desktop entry.
  --purge      With --uninstall, also remove saved settings and logs.
  -h, --help   Show this help.
EOF
}

uninstall=false
purge=false
while (($#)); do
    case "$1" in
        --uninstall) uninstall=true ;;
        --purge) purge=true ;;
        -h|--help) usage; exit 0 ;;
        *) echo "Unknown option: $1" >&2; usage >&2; exit 2 ;;
    esac
    shift
done

if [[ "$uninstall" == true ]]; then
    rm -rf -- "$INSTALL_DIR"
    rm -f -- "$BIN_DIR/archstore" "$DESKTOP_DIR/archstore.desktop" "$ICON_DIR/archstore.svg"
    sudo rm -f -- /usr/lib/archstore/archstore-helper \
        /usr/share/polkit-1/actions/org.archstore.package-operation.policy \
        /etc/polkit-1/rules.d/50-org.archstore.rules
    sudo rmdir --ignore-fail-on-non-empty /usr/lib/archstore 2>/dev/null || true
    if [[ "$purge" == true ]]; then
        rm -rf -- "$CONFIG_DIR"
    fi
    command -v update-desktop-database >/dev/null &&
        update-desktop-database "$DESKTOP_DIR" >/dev/null 2>&1 || true
    echo "$APP_NAME was uninstalled."
    exit 0
fi

if [[ -r /etc/os-release ]]; then
    source /etc/os-release
    if [[ "${ID:-}" != "arch" && " ${ID_LIKE:-} " != *" arch "* ]]; then
        echo "ArchStore requires Arch Linux or a compatible Arch-based distribution." >&2
        exit 1
    fi
else
    echo "Could not verify that this is an Arch Linux system." >&2
    exit 1
fi

if [[ $(id -u) -eq 0 ]]; then
    echo "Do not run the installer as root. It installs in your home directory." >&2
    exit 1
fi

if ! command -v pacman >/dev/null; then
    echo "Pacman was not found." >&2
    exit 1
fi

dependencies=(python python-pyside6 polkit pacman-contrib appstream archlinux-appstream-data git base-devel)
missing=()
for package in "${dependencies[@]}"; do
    pacman -Qq "$package" >/dev/null 2>&1 || missing+=("$package")
done

if ((${#missing[@]})); then
    echo "Installing system packages: ${missing[*]}"
    sudo pacman -S --needed "${missing[@]}"
fi

mkdir -p -- "$INSTALL_DIR/assets" "$INSTALL_DIR/src/backend" "$INSTALL_DIR/src/core" "$INSTALL_DIR/src/database" "$INSTALL_DIR/src/metadata" "$INSTALL_DIR/src/system" "$INSTALL_DIR/src/ui" "$INSTALL_DIR/ui_gtk" "$BIN_DIR" "$DESKTOP_DIR" "$ICON_DIR"
install -m 0644 "$SOURCE_DIR/archstore.py" "$INSTALL_DIR/archstore.py"
install -m 0644 "$SOURCE_DIR/main.py" "$INSTALL_DIR/main.py"
install -m 0644 "$SOURCE_DIR/main_gtk.py" "$INSTALL_DIR/main_gtk.py"
install -m 0644 "$SOURCE_DIR/requirements.txt" "$INSTALL_DIR/requirements.txt"
install -m 0644 "$SOURCE_DIR/src/__init__.py" "$INSTALL_DIR/src/__init__.py"
install -m 0644 "$SOURCE_DIR/src/core/__init__.py" "$INSTALL_DIR/src/core/__init__.py"
install -m 0644 "$SOURCE_DIR/src/core/config.py" "$INSTALL_DIR/src/core/config.py"
install -m 0644 "$SOURCE_DIR/src/core/application.py" "$INSTALL_DIR/src/core/application.py"
install -m 0644 "$SOURCE_DIR/src/backend/__init__.py" "$INSTALL_DIR/src/backend/__init__.py"
install -m 0644 "$SOURCE_DIR/src/backend/package_service.py" "$INSTALL_DIR/src/backend/package_service.py"
install -m 0644 "$SOURCE_DIR/src/database/__init__.py" "$INSTALL_DIR/src/database/__init__.py"
install -m 0644 "$SOURCE_DIR/src/database/database.py" "$INSTALL_DIR/src/database/database.py"
install -m 0644 "$SOURCE_DIR/src/metadata/__init__.py" "$INSTALL_DIR/src/metadata/__init__.py"
install -m 0644 "$SOURCE_DIR/src/metadata/appstream.py" "$INSTALL_DIR/src/metadata/appstream.py"
install -m 0644 "$SOURCE_DIR/src/system/__init__.py" "$INSTALL_DIR/src/system/__init__.py"
install -m 0644 "$SOURCE_DIR/src/system/privileges.py" "$INSTALL_DIR/src/system/privileges.py"
install -m 0644 "$SOURCE_DIR/src/system/errors.py" "$INSTALL_DIR/src/system/errors.py"
install -m 0644 "$SOURCE_DIR/src/system/snapshots.py" "$INSTALL_DIR/src/system/snapshots.py"
install -m 0644 "$SOURCE_DIR/src/system/process_manager.py" "$INSTALL_DIR/src/system/process_manager.py"
install -m 0644 "$SOURCE_DIR/src/ui/main.qml" "$INSTALL_DIR/src/ui/main.qml"
install -m 0644 "$SOURCE_DIR/ui_gtk/__init__.py" "$INSTALL_DIR/ui_gtk/__init__.py"
install -m 0644 "$SOURCE_DIR/ui_gtk/window.py" "$INSTALL_DIR/ui_gtk/window.py"
install -m 0644 "$SOURCE_DIR/assets/archstore.svg" "$ICON_DIR/archstore.svg"
install -m 0644 "$SOURCE_DIR/assets/archstore.svg" "$INSTALL_DIR/assets/archstore.svg"

cat > "$BIN_DIR/archstore" <<EOF
#!/bin/sh
exec python3 '$INSTALL_DIR/main.py' "\$@"
EOF
chmod 0755 "$BIN_DIR/archstore"

cat > "$DESKTOP_DIR/archstore.desktop" <<EOF
[Desktop Entry]
Name=ArchStore
GenericName=Software Store
Comment=Discover and manage Arch Linux software
Exec=$BIN_DIR/archstore
Icon=$APP_ID
Terminal=false
Type=Application
Categories=System;PackageManager;Settings;
Keywords=arch;pacman;yay;package;software;
StartupNotify=true
EOF
chmod 0644 "$DESKTOP_DIR/archstore.desktop"

echo "Installing the ArchStore privileged helper..."
sudo install -d -m 0755 /usr/lib/archstore
sudo install -m 0755 "$SOURCE_DIR/archstore-helper" /usr/lib/archstore/archstore-helper
sudo chown root:root /usr/lib/archstore/archstore-helper
sudo install -d -m 0755 /usr/share/polkit-1/actions
sudo install -m 0644 "$SOURCE_DIR/archstore-policy.polkit" \
    /usr/share/polkit-1/actions/org.archstore.package-operation.policy
sudo install -d -m 0755 /etc/polkit-1/rules.d
sudo install -m 0644 "$SOURCE_DIR/50-org.archstore.rules" \
    /etc/polkit-1/rules.d/50-org.archstore.rules

if command -v gtk-update-icon-cache >/dev/null; then
    hicolor_dir="${XDG_DATA_HOME:-$HOME/.local/share}/icons/hicolor"
    gtk-update-icon-cache -f -q "$hicolor_dir" 2>/dev/null || true
fi
if command -v update-desktop-database >/dev/null; then
    update-desktop-database "$DESKTOP_DIR" >/dev/null 2>&1 || true
fi

echo
echo "$APP_NAME installed."
echo "Open it from your application menu or run: archstore"
