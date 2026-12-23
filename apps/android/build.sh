#!/usr/bin/env bash
# Genera frontend/public/descargas/Zuapi.apk firmado.
# Requiere JDK 17+, Gradle 8.9+, el SDK de Android (ANDROID_HOME) y la clave de firma:
#   ZUAPI_KEYSTORE           ruta absoluta al archivo .jks (fuera del repositorio)
#   ZUAPI_KEYSTORE_PASSWORD  su contrasena
# Usa siempre la misma clave: Android rechaza una actualizacion firmada con otra.
set -euo pipefail
cd "$(dirname "$0")"

: "${ZUAPI_KEYSTORE:?Falta la ruta de la clave de firma}"
: "${ZUAPI_KEYSTORE_PASSWORD:?Falta la contrasena de la clave de firma}"

gradle --no-daemon :app:lintRelease :app:assembleRelease
cp app/build/outputs/apk/release/app-release.apk ../../frontend/public/descargas/Zuapi.apk
