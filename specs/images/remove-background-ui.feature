Feature: Pantalla para quitar el fondo de una imagen
  Como usuario quiero subir una imagen y descargar el resultado sin fondo
  sin salir de la pagina.

  Background:
    Given la pantalla muestra el campo "Archivo de imagen" y el boton "Quitar fondo"

  Scenario: Boton deshabilitado sin archivo
    Given no he elegido ningun archivo
    Then el boton "Quitar fondo" esta deshabilitado

  Scenario: Arrastrar una imagen al area de carga
    When arrastro una imagen sobre el area de carga
    Then el area de carga se resalta mientras la imagen esta encima
    And al soltarla la imagen queda elegida y puedo quitar el fondo

  Scenario: Pegar una imagen copiada
    When pego una imagen copiada en la pantalla
    Then la imagen queda elegida y puedo quitar el fondo

  Scenario: Vista previa antes de convertir
    When elijo una imagen
    Then se muestra una vista previa de la imagen original

  Scenario: Vista previa del resultado
    Given un quitado de fondo terminado
    Then se muestran la imagen original y el resultado sin fondo

  Scenario: Quitado de fondo exitoso
    When elijo una imagen y pulso "Quitar fondo"
    Then la app envia el archivo a POST /api/v1/images/remove-background
    And consulta GET /api/v1/jobs/{job_id} cada cierto tiempo mientras el estado sea "queued" o "processing"
    And cuando el estado es "done" muestra el enlace "Descargar" hacia /api/v1/jobs/{job_id}/download

  Scenario: El servidor rechaza el archivo
    When el servidor responde 413 con el codigo "file_too_large"
    Then se muestra una alerta con el mensaje del servidor
    And no se muestra el enlace "Descargar"

  Scenario: El quitado de fondo falla
    When el job termina en estado "failed" con el error "invalid_file"
    Then se muestra una alerta que dice "La imagen no es valida"

  Scenario: Elegir otra imagen
    Given un quitado de fondo terminado
    When elijo otra imagen
    Then el resultado anterior desaparece y puedo quitar el fondo de nuevo

  Scenario: El job tarda demasiado
    Given el job sigue en estado "processing" tras el maximo de consultas
    Then la app deja de consultar
    And se muestra una alerta que dice "La conversion esta tardando demasiado"

  Scenario: No hay conexion con el servidor
    When el servidor no responde
    Then se muestra una alerta que menciona "servidor"
    And el boton "Quitar fondo" vuelve a estar habilitado

  Scenario: Salir de la pantalla durante una conversion
    When el componente se desmonta mientras hay una consulta pendiente
    Then no se hacen mas consultas
