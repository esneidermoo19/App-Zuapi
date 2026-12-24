Feature: Unir PDF y fotos en un solo PDF
  Como usuario quiero subir varios PDF o fotos y obtener un unico PDF
  con todas las paginas en el orden en que los subi.

  Background:
    Given el servicio esta activo
    And el tamano maximo total es 50 MB
    And el maximo de archivos por job es 20

  Scenario: Unir dos PDF
    When subo "a.pdf" de 2 paginas y "b.pdf" de 3 paginas
    Then recibo un job con estado "queued"
    And al consultar el job termina en estado "done"
    And puedo descargar un archivo ".pdf" de 5 paginas
    And las paginas de "a.pdf" van antes que las de "b.pdf"

  Scenario: Unir PDF con fotos
    When subo "a.pdf" de 2 paginas, "foto.jpg" y "captura.png"
    Then el job termina en estado "done"
    And puedo descargar un archivo ".pdf" de 4 paginas
    And cada foto ocupa una pagina propia, derecha y de tamano A4 como maximo

  Scenario: Formatos admitidos
    Then se aceptan archivos pdf, jpg, jpeg, png y webp

  Scenario: Menos de dos archivos
    When subo solo "a.pdf"
    Then recibo un error 422 con el codigo "not_enough_files"

  Scenario: Demasiados archivos
    When subo 21 archivos
    Then recibo un error 422 con el codigo "too_many_files"

  Scenario: Formato de entrada no soportado
    When subo "a.pdf" y "nota.txt"
    Then recibo un error 422 con el codigo "unsupported_format"

  Scenario: PDF con contrasena
    When subo "a.pdf" y un PDF que pide contrasena al abrirse
    Then el job termina en estado "failed"
    And el error indica "password_protected"

  Scenario: Archivo corrupto
    When subo "a.pdf" y "roto.pdf" que no es un PDF valido
    Then el job termina en estado "failed"
    And el error indica "invalid_file"

  Scenario: Archivos demasiado grandes en total
    When subo dos archivos de 30 MB cada uno
    Then recibo un error 413 con el codigo "file_too_large"
