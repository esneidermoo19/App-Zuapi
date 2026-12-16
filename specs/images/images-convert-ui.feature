Feature: Pantalla de fotos a PDF o Word
  Como usuario quiero subir fotos y descargar un PDF o un Word
  sin salir de la pagina.

  Background:
    Given la pantalla muestra el campo "Fotos", el selector "Formato de salida" con "PDF" y "Word (texto editable)" y el boton "Convertir"

  Scenario: Boton deshabilitado sin fotos
    Given no he elegido ninguna foto
    Then el boton "Convertir" esta deshabilitado

  Scenario: Ordenar las fotos
    Given elegi "1.jpg" y "2.jpg"
    When muevo "2.jpg" al primer lugar
    Then al convertir la app envia "2.jpg" y luego "1.jpg"

  Scenario: Fotos a PDF
    When elijo fotos, el formato "PDF" y pulso "Convertir"
    Then la app envia las fotos a POST /api/v1/images/to-pdf

  Scenario: Fotos a Word
    When elijo fotos, el formato "Word (texto editable)" y pulso "Convertir"
    Then la app envia las fotos a POST /api/v1/images/to-docx
    And se muestra el aviso "Funciona mejor con fotos nitidas de texto impreso"

  Scenario: Conversion exitosa
    When el job termina en estado "done"
    Then se muestra el enlace "Descargar" hacia /api/v1/jobs/{job_id}/download

  Scenario: Foto sin texto
    When el job termina en estado "failed" con el error "no_text_found"
    Then se muestra una alerta que dice "No se encontro texto en las fotos"

  Scenario: No hay conexion con el servidor
    When el servidor no responde
    Then se muestra una alerta que menciona "servidor"
