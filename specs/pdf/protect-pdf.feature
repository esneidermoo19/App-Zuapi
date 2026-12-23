Feature: Poner y quitar la contrasena de un PDF
  Como usuario quiero que mi PDF pida una contrasena al abrirse,
  o quitarsela cuando ya la conozco y no la necesito.

  Background:
    Given el servicio esta activo
    And el tamano maximo de archivo es 50 MB

  Scenario: Poner contrasena
    When subo "contrato.pdf" a POST /api/v1/pdf/protect con la contrasena "clave-segura"
    Then recibo un job con estado "queued"
    And el job termina en estado "done"
    And puedo descargar "contrato_protegido.pdf" con las mismas paginas
    And el PDF no se abre sin contrasena ni con una equivocada
    And el PDF se abre con "clave-segura" y esta cifrado con AES de 256 bits

  Scenario: Contrasena con espacios, tildes y ene
    When protejo "contrato.pdf" con la contrasena "ñandú de día"
    Then el PDF se abre con esa contrasena exacta

  Scenario: Contrasena vacia o demasiado larga
    When envio una contrasena vacia o de mas de 40 caracteres
    Then recibo un error 422 con el codigo "invalid_password"
    And el mensaje no repite la contrasena

  Scenario: El PDF ya tiene proteccion
    When intento poner contrasena a un PDF que ya esta cifrado
    Then el job termina en estado "failed"
    And el error indica "pdf_protected"

  Scenario: Quitar la contrasena que conozco
    When subo un PDF protegido a POST /api/v1/pdf/unlock con su contrasena
    Then el job termina en estado "done"
    And puedo descargar "contrato_sin_contrasena.pdf", que se abre sin contrasena

  Scenario: Quitar con una contrasena equivocada
    When subo un PDF protegido a POST /api/v1/pdf/unlock con otra contrasena
    Then el job termina en estado "failed"
    And el error indica "wrong_password"

  Scenario: Quitar la proteccion de un PDF que solo tiene restricciones
    Given un PDF que se abre sin contrasena pero restringe la edicion con una de propietario
    When lo subo a POST /api/v1/pdf/unlock con otra contrasena
    Then el error indica "wrong_password"
    And con la contrasena de propietario el job termina en estado "done"

  Scenario: Quitar la contrasena de un PDF que no tiene
    When subo un PDF sin cifrar a POST /api/v1/pdf/unlock
    Then el job termina en estado "failed"
    And el error indica "not_protected"

  Scenario: Formato de entrada no soportado
    When subo "nota.docx" a cualquiera de los dos
    Then recibo un error 422 con el codigo "unsupported_format"

  Scenario: Archivo corrupto
    When subo "roto.pdf" que no es un PDF valido a cualquiera de los dos
    Then el job termina en estado "failed"
    And el error indica "invalid_file"

  Scenario: PDF con demasiadas paginas
    When subo a cualquiera de los dos un PDF con mas paginas que el maximo permitido
    Then el job termina en estado "failed"
    And el error indica "file_too_complex"

  Scenario: Archivo demasiado grande
    When subo un archivo que supera el limite a cualquiera de los dos
    Then recibo un error 413 con el codigo "file_too_large"
