Feature: Comprimir un PDF
  Como usuario quiero que mi PDF pese menos para poder enviarlo por correo,
  sin que se dane el texto.

  Background:
    Given el servicio esta activo
    And el tamano maximo de archivo es 50 MB
    And los niveles son "low", "medium" (por defecto) y "high"

  Scenario: Comprimir un PDF con imagenes pesadas
    When subo "escaneo.pdf" con una imagen de 300 ppp sin indicar nivel
    Then recibo un job con estado "queued"
    And al consultar el job termina en estado "done"
    And el job indica en "result_size" el tamano del resultado
    And puedo descargar "escaneo_comprimido.pdf", que pesa menos de la mitad

  Scenario: Un nivel mas alto pesa menos
    When comprimo el mismo PDF con los niveles "low", "medium" y "high"
    Then cada resultado pesa menos que el anterior

  Scenario: El texto y los enlaces se conservan
    When comprimo un PDF con texto, enlaces y marcadores
    Then el resultado tiene las mismas paginas, texto, enlaces y marcadores

  Scenario: Un PDF que no se puede reducir
    When comprimo un PDF que ya estaba optimizado
    Then el job termina en estado "done"
    And el resultado es identico al original

  Scenario: Nivel no soportado
    When subo "informe.pdf" con el nivel "extremo"
    Then recibo un error 422 con el codigo "unsupported_level"

  Scenario: PDF protegido con contrasena
    When subo un PDF que pide contrasena para abrirse
    Then el job termina en estado "failed"
    And el error indica "password_protected"

  Scenario: La compresion tarda demasiado
    When la compresion supera el tiempo maximo
    Then el job termina en estado "failed"
    And el error indica "timeout"

  Scenario: Formato de entrada no soportado
    When subo un archivo "nota.docx"
    Then recibo un error 422 con el codigo "unsupported_format"

  Scenario: Archivo corrupto
    When subo "roto.pdf" que no es un PDF valido
    Then el job termina en estado "failed"
    And el error indica "invalid_file"

  Scenario: Archivo demasiado grande
    When subo un archivo de 80 MB
    Then recibo un error 413 con el codigo "file_too_large"
