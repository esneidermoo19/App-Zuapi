Feature: Pantalla de unir y dividir PDF
  Como usuario quiero unir o dividir PDF sin salir de la pagina.

  Background:
    Given la pantalla muestra las opciones "Unir" y "Dividir"

  Scenario: Unir, boton deshabilitado con menos de dos archivos
    Given elegi la opcion "Unir" y un solo archivo
    Then el boton "Unir" esta deshabilitado

  Scenario: Unir, ordenar los archivos antes de enviar
    Given elegi la opcion "Unir" y los archivos "a.pdf", "b.pdf" y "foto.jpg"
    When muevo "foto.jpg" al primer lugar
    Then la lista muestra "foto.jpg", "a.pdf", "b.pdf"
    And al pulsar "Unir" la app envia los archivos en ese orden a POST /api/v1/pdf/merge

  Scenario: Unir, quitar un archivo de la lista
    Given elegi tres archivos
    When quito uno de la lista
    Then quedan dos archivos y puedo unir

  Scenario: Dividir por cada pagina
    Given elegi la opcion "Dividir" y un PDF
    When dejo vacio el campo "Rangos" y pulso "Dividir"
    Then la app envia el archivo sin rangos a POST /api/v1/pdf/split

  Scenario: Dividir por rangos
    Given elegi la opcion "Dividir" y un PDF
    When escribo "1-3,4-10" en "Rangos" y pulso "Dividir"
    Then la app envia el archivo y los rangos a POST /api/v1/pdf/split

  Scenario: Conversion exitosa
    When el job termina en estado "done"
    Then se muestra el enlace "Descargar" hacia /api/v1/jobs/{job_id}/download

  Scenario: Rangos invalidos
    When el servidor responde 422 con el codigo "invalid_ranges"
    Then se muestra una alerta con el mensaje del servidor

  Scenario: Rango fuera del documento
    When el job termina en estado "failed" con el error "page_out_of_range"
    Then se muestra una alerta que dice "El rango incluye paginas que no existen"

  Scenario: PDF con contrasena
    When el job termina en estado "failed" con el error "password_protected"
    Then se muestra una alerta que dice que el archivo tiene contrasena

  Scenario: No hay conexion con el servidor
    When el servidor no responde
    Then se muestra una alerta que menciona "servidor"
