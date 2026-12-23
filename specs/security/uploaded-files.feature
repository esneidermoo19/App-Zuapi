Feature: Proteger el servidor de archivos maliciosos
  Como responsable del servicio quiero que un archivo preparado con mala intencion
  no llegue a los lectores ni agote los recursos del servidor.

  Background:
    Given el servicio esta activo

  Scenario: Archivo disfrazado con otra extension
    When subo un ejecutable renombrado como "foto.png"
    Then el job termina en estado "failed"
    And el error indica "invalid_file"
    And el archivo no se entrega a ningun lector

  Scenario: PDF disfrazado de Word
    When subo un PDF renombrado como "informe.docx"
    Then el job termina en estado "failed"
    And el error indica "invalid_file"

  Scenario: Bomba de descompresion en un Word
    When subo un "informe.docx" que al descomprimirse ocupa mas de 200 MB
    Then el job termina en estado "failed"
    And el error indica "file_too_complex"

  Scenario: Imagen con dimensiones gigantes
    When subo una imagen de mas de 50 megapixeles
    Then el job termina en estado "failed"
    And el error indica "file_too_complex"

  Scenario: PDF con demasiadas paginas
    When subo un PDF con mas paginas que el maximo permitido
    Then el job termina en estado "failed"
    And el error indica "file_too_complex"

  Scenario: Herramienta externa que no termina
    When una conversion supera el tiempo maximo
    Then el proceso se detiene
    And el job termina en estado "failed" con el error "timeout"

  Scenario: Muchas conversiones a la vez
    Given el maximo de jobs simultaneos es 2
    When llegan 3 conversiones al mismo tiempo
    Then solo 2 se procesan a la vez y la tercera espera en estado "queued"
