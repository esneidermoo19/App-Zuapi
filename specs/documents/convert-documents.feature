Feature: Convertir documentos entre PDF, Word y Excel
  Como usuario quiero convertir un PDF a Word, o un Word o Excel a PDF,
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

  Scenario: Conversion exitosa de Excel a PDF
    When subo un archivo "ventas.xlsx" valido con varias hojas
    Then al consultar el job termina en estado "done"
    And puedo descargar un archivo con extension ".pdf"
    And el PDF contiene los datos de todas las hojas visibles

  Scenario: Formatos antiguos de Office a PDF
    When subo un archivo "carta.doc" o "ventas.xls" valido
    Then al consultar el job termina en estado "done"
    And puedo descargar un archivo con extension ".pdf"

  Scenario: Hoja de Excel ancha
    When subo un Excel con mas columnas de las que caben en una pagina vertical
    Then la hoja sale en horizontal y se reduce para que quepan todas sus columnas
    And ninguna fila queda partida entre paginas

  Scenario: Hoja de Excel demasiado ancha para una pagina
    When subo un Excel que en una sola pagina quedaria ilegible
    Then la hoja se reparte a lo ancho en varias paginas con un tamano legible

  Scenario: Excel con impresion ya configurada
    Given una hoja con ajuste a pagina, escala o saltos de columna propios
    When subo el archivo
    Then el PDF respeta esa configuracion

  Scenario: Archivo de Office corrupto
    When subo un archivo ".docx", ".doc", ".xlsx" o ".xls" cuyo contenido no es de ese formato
    Then el job termina en estado "failed"
    And el error indica "invalid_file"

  Scenario: Archivo de Office con contrasena
    When subo un DOCX o XLSX protegido con contrasena de apertura
    Then el job termina en estado "failed"
    And el error indica "password_protected"

  Scenario: PDF con contrasena
    When subo un PDF que pide contrasena al abrirse
    Then el job termina en estado "failed"
    And el error indica "password_protected"

  Scenario: Bomba de descompresion en un Excel
    When subo un XLSX que se descomprime de forma desmesurada
    Then el job termina en estado "failed"
    And el error indica "file_too_complex"

  Scenario: La conversion a PDF tarda demasiado
    When LibreOffice supera el tiempo maximo de conversion
    Then el job termina en estado "failed"
    And el error indica "timeout"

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

  Scenario: Foto grande dentro del PDF
    When subo un PDF que contiene una foto grande en JPEG
    Then el DOCX conserva la foto con todos sus pixeles
    And el DOCX no pesa mucho mas que el PDF

  Scenario: Grafico o captura dentro del PDF
    When subo un PDF que contiene un grafico de colores planos
    Then el DOCX guarda el grafico sin perdida de calidad
