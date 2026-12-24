Feature: Convertir documentos a Markdown
  Como usuario quiero pasar un Excel, PDF o Word a Markdown
  para usar el contenido como texto plano con formato.

  Background:
    Given el servicio esta activo
    And el tamano maximo de archivo es 50 MB

  Scenario: Word a Markdown
    When subo "informe.docx" valido
    Then recibo un job con estado "queued"
    And al consultar el job termina en estado "done"
    And puedo descargar un archivo ".md"
    And los titulos del documento aparecen como encabezados "#"

  Scenario: Excel a Markdown
    When subo "datos.xlsx" con dos hojas
    Then el job termina en estado "done"
    And el archivo ".md" tiene una seccion por hoja con su tabla en formato Markdown

  Scenario: PDF a Markdown
    When subo "informe.pdf" con texto
    Then el job termina en estado "done"
    And el archivo ".md" contiene el texto del PDF

  Scenario: PDF escaneado sin texto
    When subo "escaneo.pdf" que solo tiene imagenes
    Then el job termina en estado "failed"
    And el error indica "no_text_found"

  Scenario: Formato de entrada no soportado
    When subo "nota.txt"
    Then recibo un error 422 con el codigo "unsupported_format"

  Scenario: PDF con contrasena
    When subo un PDF que pide contrasena al abrirse
    Then el job termina en estado "failed"
    And el error indica "password_protected"

  Scenario: Archivo corrupto
    When subo "roto.xlsx" que no es un Excel valido
    Then el job termina en estado "failed"
    And el error indica "invalid_file"

  Scenario: Archivo demasiado grande
    When subo un archivo de 80 MB
    Then recibo un error 413 con el codigo "file_too_large"
