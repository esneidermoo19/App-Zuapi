Feature: Convertir fotos a Word con texto editable (OCR)
  Como usuario quiero subir fotos de texto impreso y obtener un DOCX
  con el texto reconocido para poder editarlo.

  Background:
    Given el servicio esta activo
    And el tamano maximo total es 50 MB
    And el maximo de archivos por job es 20
    And el OCR reconoce espanol e ingles

  Scenario: Una foto con texto
    When subo "pagina.jpg" con texto impreso legible
    Then recibo un job con estado "queued"
    And al consultar el job termina en estado "done"
    And puedo descargar un archivo ".docx"
    And el documento contiene el texto de la foto como texto editable

  Scenario: Varias fotos
    When subo "p1.jpg" y "p2.jpg" con texto
    Then el job termina en estado "done"
    And el texto de cada foto empieza en una pagina nueva, en el orden de subida

  Scenario: Elegir idioma
    When subo "page.jpg" con el idioma "eng"
    Then el OCR usa solo ingles

  Scenario: Idioma no soportado
    When subo "pagina.jpg" con el idioma "fra"
    Then recibo un error 422 con el codigo "unsupported_language"

  Scenario: Foto sin texto
    When subo "paisaje.jpg" sin texto reconocible
    Then el job termina en estado "failed"
    And el error indica "no_text_found"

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
