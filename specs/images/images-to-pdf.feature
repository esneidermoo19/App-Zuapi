Feature: Convertir fotos a PDF
  Como usuario quiero juntar una o varias fotos en un PDF,
  una foto por pagina, en el orden en que las subi.

  Background:
    Given el servicio esta activo
    And el tamano maximo total es 50 MB
    And el maximo de archivos por job es 20

  Scenario: Una foto a PDF
    When subo "foto.jpg" valido
    Then recibo un job con estado "queued"
    And al consultar el job termina en estado "done"
    And puedo descargar un archivo ".pdf" de 1 pagina

  Scenario: Varias fotos a PDF
    When subo "1.jpg", "2.png" y "3.webp"
    Then el job termina en estado "done"
    And puedo descargar un archivo ".pdf" de 3 paginas en ese orden

  Scenario: Fotos con transparencia
    When subo "logo.png" con fondo transparente
    Then la pagina del PDF muestra la imagen sobre fondo blanco

  Scenario: Demasiados archivos
    When subo 21 fotos
    Then recibo un error 422 con el codigo "too_many_files"

  Scenario: Formato de entrada no soportado
    When subo "nota.txt"
    Then recibo un error 422 con el codigo "unsupported_format"

  Scenario: Archivo corrupto
    When subo "rota.png" que no es una imagen valida
    Then el job termina en estado "failed"
    And el error indica "invalid_file"

  Scenario: Archivos demasiado grandes en total
    When subo dos fotos de 30 MB cada una
    Then recibo un error 413 con el codigo "file_too_large"
