Feature: Pantalla de conversion de PDF a Word
  Como usuario quiero subir un PDF y descargar el Word
  sin salir de la pagina.

  Background:
    Given la pantalla muestra el campo "Archivo de documento" y el boton "Convertir"

  Scenario: Boton deshabilitado sin archivo
    Given no he elegido ningun archivo
    Then el boton "Convertir" esta deshabilitado

  Scenario: Arrastrar un archivo al area de carga
    When arrastro un archivo sobre el area de carga
    Then el area de carga se resalta mientras el archivo esta encima
    And al soltarlo el archivo queda elegido y puedo convertir

  Scenario: Conversion exitosa
    When elijo un archivo PDF y pulso "Convertir"
    Then la app envia el archivo a POST /api/v1/documents/convert
    And consulta GET /api/v1/jobs/{job_id} cada cierto tiempo mientras el estado sea "queued" o "processing"
    And cuando el estado es "done" muestra el enlace "Descargar" hacia /api/v1/jobs/{job_id}/download

  Scenario: El servidor rechaza el archivo
    When el servidor responde 413 con el codigo "file_too_large"
    Then se muestra una alerta con el mensaje del servidor
    And no se muestra el enlace "Descargar"

  Scenario: La conversion falla
    When el job termina en estado "failed" con el error "invalid_file"
    Then se muestra una alerta que dice "El documento no es valido"

  Scenario: PDF con contrasena
    When el job termina en estado "failed" con el error "password_protected"
    Then se muestra una alerta que dice que el archivo tiene contrasena

  Scenario: Convertir otro archivo
    Given una conversion terminada
    When elijo otro archivo
    Then el resultado anterior desaparece y puedo convertir de nuevo

  Scenario: El job tarda demasiado
    Given el job sigue en estado "processing" tras el maximo de consultas
    Then la app deja de consultar
    And se muestra una alerta que dice "La conversion esta tardando demasiado"

  Scenario: No hay conexion con el servidor
    When el servidor no responde
    Then se muestra una alerta que menciona "servidor"
    And el boton "Convertir" vuelve a estar habilitado

  Scenario: Salir de la pantalla durante una conversion
    When el componente se desmonta mientras hay una consulta pendiente
    Then no se hacen mas consultas
