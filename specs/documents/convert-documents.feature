Feature: Convertir documentos entre PDF y DOCX
  Como usuario quiero convertir un PDF a Word o un Word a PDF
  para poder editar o compartir el documento.

  Background:
    Given el servicio esta activo
    And el tamano maximo de archivo es 50 MB

  Scenario: Conversion exitosa de PDF a DOCX
    When subo un archivo "informe.pdf" valido
    Then recibo un job con estado "queued"
    And al consultar el job termina en estado "done"
    And puedo descargar un archivo con extension ".docx"

  Scenario: Conversion exitosa de DOCX a PDF
    When subo un archivo "informe.docx" valido
    Then recibo un job con estado "queued"
    And al consultar el job termina en estado "done"
    And puedo descargar un archivo con extension ".pdf"

  Scenario: Conversiones simultaneas de DOCX a PDF
    When subo varios archivos "a.docx" y "b.docx" validos al mismo tiempo
    Then todos los jobs terminan en estado "done"
    And puedo descargar cada resultado con extension ".pdf"

  Scenario: Almacenamiento temporal con ruta relativa
    Given el almacenamiento temporal se configura con una ruta relativa
    When subo un archivo "informe.docx" valido
    Then al consultar el job termina en estado "done"
    And puedo descargar un archivo con extension ".pdf"

  Scenario: Formato de entrada no soportado
    When subo un archivo "nota.txt"
    Then recibo un error 422 con el codigo "unsupported_format"

  Scenario: Archivo corrupto
    When subo un archivo "roto.pdf" que no es un PDF valido
    Then el job termina en estado "failed"
    And el error indica "invalid_file"

  Scenario: Archivo demasiado grande
    When subo un archivo de 80 MB
    Then recibo un error 413 con el codigo "file_too_large"

  Scenario: PDF con contenido lado a lado conserva la maquetacion
    When subo un PDF con dos columnas de texto o una barra lateral
    Then el DOCX no usa columnas de seccion ni saltos de columna
    And cada columna queda en su propia celda de una tabla sin bordes

  Scenario: Texto alineado sin bordes no se convierte en tabla
    When subo un PDF con texto alineado en columnas sin lineas de tabla
    Then el DOCX lo escribe como parrafos y no como una tabla invisible

  Scenario: Tablas con bordes conservan el ancho de sus columnas
    When subo un PDF con una tabla con bordes y columnas de distinto ancho
    Then la rejilla de la tabla del DOCX usa el ancho real de cada columna

  Scenario: Vinetas legibles
    When el PDF usa vinetas de las fuentes Symbol o Wingdings
    Then el DOCX muestra las vinetas como caracteres normales, por ejemplo "•"

  Scenario: Imagen con texto al lado
    When subo un PDF con una imagen y texto a su lado
    Then el DOCX coloca la imagen como imagen flotante en su posicion, con el texto rodeandola
    And la imagen no queda metida dentro de una linea de texto
    And el texto al lado de la imagen no lleva una sangria extra del ancho de la imagen
