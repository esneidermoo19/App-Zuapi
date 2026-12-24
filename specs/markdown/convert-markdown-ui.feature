Feature: Pantalla de conversion a Markdown
  Como usuario quiero subir un Excel, PDF o Word y descargar el Markdown
  sin salir de la pagina.

  Background:
    Given la pantalla muestra el campo "Archivo (Excel, PDF o Word)" y el boton "Convertir a Markdown"

  Scenario: Boton deshabilitado sin archivo
    Given no he elegido ningun archivo
    Then el boton "Convertir a Markdown" esta deshabilitado

  Scenario: Conversion exitosa
    When elijo "datos.xlsx" y pulso "Convertir a Markdown"
    Then la app envia el archivo a POST /api/v1/markdown/convert
    And cuando el estado es "done" muestra el enlace "Descargar" hacia /api/v1/jobs/{job_id}/download

  Scenario: PDF sin texto
    When el job termina en estado "failed" con el error "no_text_found"
    Then se muestra una alerta que dice "El PDF no tiene texto (puede ser un escaneo)"

  Scenario: PDF con contrasena
    When el job termina en estado "failed" con el error "password_protected"
    Then se muestra una alerta que dice que el archivo tiene contrasena

  Scenario: No hay conexion con el servidor
    When el servidor no responde
    Then se muestra una alerta que menciona "servidor"
