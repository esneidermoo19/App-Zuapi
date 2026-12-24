Feature: Dividir un PDF
  Como usuario quiero separar un PDF en varios archivos,
  pagina por pagina o por rangos que yo elijo.

  Background:
    Given el servicio esta activo
    And el tamano maximo de archivo es 50 MB

  Scenario: Dividir por cada pagina (sin rangos)
    When subo "informe.pdf" de 3 paginas sin indicar rangos
    Then recibo un job con estado "queued"
    And al consultar el job termina en estado "done"
    And puedo descargar un archivo ".zip" con 3 PDF de 1 pagina cada uno

  Scenario: Dividir por rangos
    When subo "informe.pdf" de 10 paginas con los rangos "1-3,4-10"
    Then el job termina en estado "done"
    And puedo descargar un archivo ".zip" con 2 PDF de 3 y 7 paginas

  Scenario: Rangos con paginas sueltas
    When subo "informe.pdf" de 10 paginas con los rangos "1,5-6,10"
    Then el zip contiene 3 PDF de 1, 2 y 1 paginas

  Scenario: Nombres de los archivos del zip
    When divido "informe.pdf" con los rangos "1-3,4-10"
    Then el zip contiene "informe_1-3.pdf" e "informe_4-10.pdf"

  Scenario: Rangos mal escritos
    When subo "informe.pdf" con los rangos "3-1,abc"
    Then recibo un error 422 con el codigo "invalid_ranges"

  Scenario: Rango fuera del documento
    When subo "informe.pdf" de 5 paginas con los rangos "4-8"
    Then el job termina en estado "failed"
    And el error indica "page_out_of_range"

  Scenario: Formato de entrada no soportado
    When subo un archivo "nota.docx"
    Then recibo un error 422 con el codigo "unsupported_format"

  Scenario: PDF con contrasena
    When subo un PDF que pide contrasena al abrirse
    Then el job termina en estado "failed"
    And el error indica "password_protected"

  Scenario: Archivo corrupto
    When subo "roto.pdf" que no es un PDF valido
    Then el job termina en estado "failed"
    And el error indica "invalid_file"

  Scenario: Archivo demasiado grande
    When subo un archivo de 80 MB
    Then recibo un error 413 con el codigo "file_too_large"
