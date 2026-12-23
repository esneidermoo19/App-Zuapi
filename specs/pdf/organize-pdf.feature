Feature: Organizar las paginas de un PDF
  Como usuario quiero reordenar, girar y quitar paginas de un PDF
  y descargar un unico PDF con el resultado.

  El campo "pages" lista las paginas del resultado en orden, separadas por coma
  y contando desde 1. Una pagina puede llevar un giro en grados a la derecha
  ("3:90"), que se suma al que ya tenia. Las paginas que no aparecen se quitan.

  Background:
    Given el servicio esta activo
    And el tamano maximo de archivo es 50 MB

  Scenario: Reordenar paginas
    When subo "informe.pdf" de 3 paginas con las paginas "3,1,2"
    Then recibo un job con estado "queued"
    And al consultar el job termina en estado "done"
    And puedo descargar un archivo ".pdf" con las paginas 3, 1 y 2 en ese orden

  Scenario: Quitar paginas
    When subo "informe.pdf" de 3 paginas con las paginas "1,3"
    Then el PDF descargado tiene 2 paginas
    And el contenido de la pagina 2 no queda dentro del archivo

  Scenario: Girar paginas
    When subo "informe.pdf" de 2 paginas con las paginas "1:90,2"
    Then la pagina 1 queda girada 90 grados y la 2 no cambia

  Scenario: Girar una pagina que ya estaba girada
    Given un PDF cuya pagina 1 ya tiene un giro de 270 grados
    When lo subo con las paginas "1:180"
    Then la pagina 1 queda con un giro de 90 grados

  Scenario: Nombre del archivo
    When organizo "informe.pdf"
    Then el archivo descargado se llama "informe_organizado.pdf"

  Scenario: Lista de paginas mal escrita
    When subo "informe.pdf" con las paginas "", "abc", "0", "1:45", "1-3" o "1,1"
    Then recibo un error 422 con el codigo "invalid_pages"

  Scenario: Pagina fuera del documento
    When subo "informe.pdf" de 2 paginas con las paginas "1,3"
    Then el job termina en estado "failed"
    And el error indica "page_out_of_range"

  Scenario: Formato de entrada no soportado
    When subo un archivo "nota.docx"
    Then recibo un error 422 con el codigo "unsupported_format"

  Scenario: Archivo corrupto
    When subo "roto.pdf" que no es un PDF valido
    Then el job termina en estado "failed"
    And el error indica "invalid_file"

  Scenario: PDF con demasiadas paginas
    Given el maximo de paginas por PDF es 1000
    When subo un PDF de 1001 paginas
    Then el job termina en estado "failed"
    And el error indica "file_too_complex"

  Scenario: Archivo demasiado grande
    When subo un archivo de 80 MB
    Then recibo un error 413 con el codigo "file_too_large"
