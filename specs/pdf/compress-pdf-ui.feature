Feature: Pantalla de comprimir PDF
  Como usuario quiero reducir el peso de un PDF y ver cuanto bajo.

  Background:
    Given la pantalla muestra los niveles "Mejor calidad", "Recomendada" y "Menor peso"

  Scenario: Boton deshabilitado sin archivo
    Then el boton "Comprimir" esta deshabilitado
    And esta elegido el nivel "Recomendada"

  Scenario: Enviar el archivo y el nivel
    Given elegi un PDF
    When elijo "Menor peso" y pulso "Comprimir"
    Then la app envia el archivo y el nivel "high" a POST /api/v1/pdf/compress

  Scenario: Compresion exitosa
    Given elegi un PDF de 10 MB
    When el job termina en estado "done" con un resultado de 2,5 MB
    Then se muestra "De 10 MB a 2,5 MB (75 % menos)"
    And se muestra el enlace "Descargar" hacia /api/v1/jobs/{job_id}/download

  Scenario: El PDF no se puede reducir
    When el resultado pesa igual que el original
    Then se muestra "Este PDF ya estaba optimizado"

  Scenario: El resultado sigue siendo pesado para el correo
    When el resultado pesa mas de 25 MB
    Then se avisa que muchos correos no aceptan mas de 25 MB

  Scenario: PDF protegido con contrasena
    When el job termina en estado "failed" con el error "password_protected"
    Then se muestra una alerta que menciona "contrasena"

  Scenario: No hay conexion con el servidor
    When el servidor no responde
    Then se muestra una alerta que menciona "servidor"
