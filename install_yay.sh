#!/bin/bash

set -e

echo "ArchStore: preparing to build Yay from the AUR"
echo "The build directory will be temporary and removed after completion."

if ! command -v git >/dev/null 2>&1; then
    echo "Error: git is not installed." >&2
    exit 1
fi

if ! command -v makepkg >/dev/null 2>&1; then
    echo "Error: base-devel is not installed." >&2
    exit 1
fi

build_dir=$(mktemp -d)
trap 'rm -rf -- "$build_dir"' EXIT

git clone --depth 1 https://aur.archlinux.org/yay.git "$build_dir/yay"
cd "$build_dir/yay"

echo
echo "Review any PKGBUILD changes before continuing."
echo "The source and build files are in:"
echo "$build_dir/yay"
echo

read -r -p "Type BUILD to run 'makepkg -si', or press Enter to cancel: " answer
if [[ "$answer" == "BUILD" ]]; then
    makepkg -si
else
    echo "Yay build cancelled."
fi

read -r -p "Press Enter to close this terminal: "
