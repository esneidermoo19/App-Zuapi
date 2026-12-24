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

  Scenario: Foto vertical de celular
    Given una foto guardada acostada, con el giro anotado en sus datos EXIF
    When la subo
    Then la pagina del PDF la muestra derecha

  Scenario: Foto con mas pixeles que una pagina
    When subo una foto de 4000 x 3000 pixeles
    Then la pagina del PDF no supera el tamano A4, en vertical u horizontal segun la foto
    And la foto conserva todos sus pixeles
    And el PDF no pesa mucho mas que la foto

  Scenario: Captura de pantalla en PNG
    When subo una captura en PNG
    Then la imagen del PDF es identica, sin perdida de calidad
    And el PDF no pesa mas del doble que la captura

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
