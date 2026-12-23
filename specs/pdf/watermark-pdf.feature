Feature: Agregar marca de agua a un PDF
  Como usuario quiero que todas las paginas de mi PDF lleven
  el icono de Zuapi, un texto mio, o los dos.

  Background:
    Given el servicio esta activo
    And el tamano maximo de archivo es 50 MB
    And la marca es vectorial, semitransparente y va encima del contenido

  Scenario: Icono de Zuapi por defecto
    When subo "informe.pdf" de 3 paginas a POST /api/v1/pdf/watermark sin mas opciones
    Then recibo un job con estado "queued"
    And el job termina en estado "done"
    And puedo descargar "informe_marca.pdf" con 3 paginas
    And cada pagina lleva el icono en el centro
    And el texto original se conserva

  Scenario: Icono con texto
    When agrego el texto "Confidencial · Año 2026"
    Then cada pagina contiene ese texto junto al icono

  Scenario: Solo texto
    When desactivo el icono y agrego el texto "Borrador"
    Then cada pagina contiene "Borrador" y no lleva el icono

  Scenario Outline: Posicion de la marca
    When elijo la posicion "<layout>"
    Then la marca queda <lugar>

    Examples:
      | layout | lugar                                   |
      | center | en el centro de la pagina               |
      | tile   | repetida en diagonal por toda la pagina |
      | corner | en la esquina inferior derecha          |

  Scenario: Paginas giradas o de distinto tamano
    When el PDF tiene paginas giradas y de varios tamanos
    Then la marca se ve derecha y proporcional en cada una

  Scenario: Marca vacia
    When desactivo el icono y no escribo texto
    Then recibo un error 422 con el codigo "empty_watermark"

  Scenario: Texto demasiado largo
    When escribo mas de 60 caracteres
    Then recibo un error 422 con el codigo "watermark_text_too_long"

  Scenario: Posicion desconocida
    When elijo la posicion "arriba"
    Then recibo un error 422 con el codigo "invalid_layout"

  Scenario: PDF protegido
    When subo un PDF cifrado
    Then el job termina en estado "failed"
    And el error indica "pdf_protected"

  Scenario: Formato de entrada no soportado
    When subo "nota.docx"
    Then recibo un error 422 con el codigo "unsupported_format"

  Scenario: Archivo corrupto
    When subo "roto.pdf" que no es un PDF valido
    Then el job termina en estado "failed"
    And el error indica "invalid_file"
