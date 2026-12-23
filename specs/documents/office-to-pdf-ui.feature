Feature: Pantalla de Word y Excel a PDF
  Como usuario quiero subir un Word o un Excel y descargar el PDF
  sin salir de la pagina.

  Background:
    Given la pantalla muestra el campo "Archivo de Word o Excel" y el boton "Convertir a PDF"

  Scenario: Boton deshabilitado sin archivo
    Given no he elegido ningun archivo
    Then el boton "Convertir a PDF" esta deshabilitado

  Scenario: Formatos aceptados
    Then el campo acepta archivos ".docx", ".doc", ".xlsx" y ".xls"

  Scenario: Conversion exitosa
    When elijo un archivo Excel y pulso "Convertir a PDF"
    Then la app envia el archivo a POST /api/v1/documents/convert
    And cuando el estado es "done" muestra el enlace "Descargar" hacia /api/v1/jobs/{job_id}/download

  Scenario: La conversion falla
    When el job termina en "failed" con "invalid_file", "password_protected", "file_too_complex" o "timeout"
    Then se muestra una alerta que explica la causa
    And no se muestra el enlace "Descargar"
