#!/usr/bin/env bash
# Genera frontend/public/descargas/Zuapi-Setup.exe desde Linux.
# Requiere Go, NSIS (makensis) y Python 3 con Pillow (para el .ico).
set -euo pipefail
cd "$(dirname "$0")"

mkdir -p build
python3 -c '
from PIL import Image
Image.open("winres/icon.png").save("build/zuapi.ico", sizes=[(s, s) for s in (16, 32, 48, 256)])'
go run github.com/tc-hib/go-winres@v0.3.3 make --arch amd64
GOOS=windows GOARCH=amd64 CGO_ENABLED=0 \
  go build -trimpath -ldflags "-s -w -H=windowsgui" -o build/Zuapi.exe .
makensis -V2 installer.nsi
cp build/Zuapi-Setup.exe ../../frontend/public/descargas/Zuapi-Setup.exe
