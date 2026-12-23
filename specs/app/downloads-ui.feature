Feature: Descargar Zuapi para PC, Android y iPhone
  Como usuario quiero instalar Zuapi en mi PC o en mi movil para abrirlo
  como cualquier otra aplicacion, sin buscar la pagina cada vez.

  Las aplicaciones abren https://zuapi.ttr.lat en su propia ventana: la conversion
  sigue ocurriendo en el servidor, asi que necesitan internet y siempre muestran
  la ultima version. iOS no admite APK: en iPhone y iPad se instala desde Safari.

  Background:
    Given la pantalla principal tiene una seccion "Descarga Zuapi"
    And la barra superior tiene un enlace "Descargar la app" que lleva a "#descargar"

  Scenario: Descargar para Windows
    Then la tarjeta "Windows" enlaza a "/descargas/Zuapi-Setup.exe"

  Scenario: Descargar para Android
    Then la tarjeta "Android" enlaza a "/descargas/Zuapi.apk"

  Scenario: Instalar en iPhone o iPad
    Then la tarjeta "iPhone y iPad" explica como anadir Zuapi a la pantalla de inicio desde Safari
    And no ofrece ningun archivo para descargar

  Scenario: Destacar el dispositivo del visitante
    Given abro la pagina desde un telefono Android
    Then solo la tarjeta "Android" lleva la etiqueta "Tu dispositivo"

  Scenario: Ir a las descargas no cambia la herramienta elegida
    Given tengo seleccionada "Unir o dividir PDF"
    When pulso "Descargar la app"
    Then sigue seleccionada "Unir o dividir PDF"

  Scenario: Dentro de la aplicacion instalada
    Given abro Zuapi desde la aplicacion instalada
    Then no se muestran la seccion "Descarga Zuapi" ni el enlace "Descargar la app"
