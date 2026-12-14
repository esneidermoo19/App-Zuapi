Feature: Quitar el fondo de una imagen
  Como usuario quiero subir una imagen y obtener el mismo contenido
  sin fondo, en formato PNG con transparencia.

  Background:
    Given el servicio esta activo
    And el tamano maximo de archivo es 50 MB

  Scenario: Quitado de fondo exitoso
    When subo un archivo "foto.jpg" valido
    Then recibo un job con estado "queued"
    And al consultar el job termina en estado "done"
    And puedo descargar un archivo con extension ".png"

  Scenario: Formato de entrada no soportado
    When subo un archivo "nota.txt"
    Then recibo un error 422 con el codigo "unsupported_format"

  Scenario: Archivo corrupto
    When subo un archivo "rota.png" que no es una imagen valida
    Then el job termina en estado "failed"
    And el error indica "invalid_file"

  Scenario: Archivo demasiado grande
    When subo un archivo de 80 MB
    Then recibo un error 413 con el codigo "file_too_large"
