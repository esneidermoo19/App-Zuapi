#!/usr/bin/env bash
# Instala el APK publicado en el emulador conectado, lo abre y comprueba que sigue en pantalla.
set -euo pipefail
cd "$(dirname "$0")/../.."

adb install -r frontend/public/descargas/Zuapi.apk
adb logcat -c
adb shell am start -W -n lat.ttr.zuapi/.MainActivity
sleep 20
adb exec-out screencap -p > captura-android.png

if adb logcat -d -b crash | grep -q "lat.ttr.zuapi"; then
  adb logcat -d -b crash
  exit 1
fi
adb shell dumpsys activity activities | grep -E "ResumedActivity.*lat.ttr.zuapi"
