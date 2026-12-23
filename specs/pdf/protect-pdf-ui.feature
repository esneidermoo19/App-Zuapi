Feature: Pantalla de proteger PDF
  Como usuario quiero poner o quitar la contrasena de un PDF sin salir de la pagina.

  Background:
    Given la pantalla muestra las opciones "Poner contraseña" y "Quitar contraseña"

  Scenario: Poner contrasena
    Given elegi un PDF
    Then el boton "Poner contraseña" esta deshabilitado hasta que escribo una contrasena
    And al pulsarlo la app envia el archivo y la contrasena a POST /api/v1/pdf/protect

  Scenario: Ver la contrasena que escribo
    When pulso "Mostrar"
    Then la contrasena se ve como texto
    And el boton pasa a decir "Ocultar"

  Scenario: Quitar contrasena
    Given elegi la opcion "Quitar contraseña", un PDF y escribi su contrasena
    When pulso "Quitar contraseña"
    Then la app envia el archivo y la contrasena a POST /api/v1/pdf/unlock

  Scenario: Cambiar de opcion conserva el archivo y borra la contrasena
    Given elegi un PDF y escribi una contrasena
    When cambio de opcion
    Then el PDF sigue elegido y la contrasena queda vacia

  Scenario: Conversion exitosa
    When el job termina en estado "done"
    Then se muestra el enlace "Descargar" hacia /api/v1/jobs/{job_id}/download

  Scenario Outline: Errores del job
    When el job falla con el error "<codigo>"
    Then se muestra una alerta que dice "<mensaje>"

    Examples:
      | codigo         | mensaje                             |
      | wrong_password | La contraseña no es correcta        |
      | not_protected  | Este PDF no tiene contraseña        |
      | pdf_protected  | Este PDF ya está protegido          |
      | invalid_file   | El archivo no es un PDF válido      |
