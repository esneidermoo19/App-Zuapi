Feature: Pantalla de organizar paginas de un PDF
  Como usuario quiero ver las paginas de mi PDF en miniatura para
  reordenarlas, girarlas o quitarlas antes de descargar el resultado.

  Las miniaturas se dibujan en el navegador: el archivo solo se sube al guardar.

  Background:
    Given elegi "informe.pdf" de 3 paginas en "Organizar páginas"

  Scenario: Ver las miniaturas
    Then veo una miniatura por cada pagina, en orden
    And el boton "Guardar PDF" esta deshabilitado porque aun no hay cambios

  Scenario: Mover una pagina con los botones
    When muevo la pagina 3 dos veces hacia atras
    Then el orden es 3, 1, 2

  Scenario: Mover una pagina arrastrando
    When arrastro la pagina 1 hasta el lugar de la pagina 3
    Then el orden es 2, 3, 1

  Scenario: Girar una pagina
    When giro la pagina 2
    Then su miniatura se ve girada 90 grados a la derecha

  Scenario: Girar todas las paginas
    When pulso "Girar todas"
    Then todas las miniaturas se ven giradas 90 grados

  Scenario: Quitar una pagina
    When quito la pagina 2
    Then quedan las paginas 1 y 3

  Scenario: No se puede quitar la ultima pagina
    Given quite dos paginas
    Then el boton de quitar la que queda esta deshabilitado

  Scenario: Deshacer
    Given quite la pagina 2
    When pulso "Deshacer"
    Then vuelven a verse las paginas 1, 2 y 3

  Scenario: Volver al original
    Given gire una pagina y movi otra
    When pulso "Restablecer"
    Then las paginas quedan como en el archivo original

  Scenario: Guardar
    Given movi la pagina 3 al principio, gire la 1 y quite la 2
    When pulso "Guardar PDF"
    Then la app envia el archivo y las paginas "3,1:90" a POST /api/v1/pdf/organize
    And al terminar se muestra el enlace "Descargar" hacia /api/v1/jobs/{job_id}/download

  Scenario: Cambiar algo despues de guardar
    Given ya aparece el enlace "Descargar"
    When giro una pagina
    Then el enlace desaparece hasta que vuelva a guardar

  Scenario: El archivo no se puede leer
    When elijo un archivo que no es un PDF valido
    Then se muestra una alerta que dice "No se pudo leer el PDF"

  Scenario: PDF con contrasena
    When elijo un PDF protegido con contrasena
    Then se muestra una alerta que menciona "contraseña"

  Scenario: PDF con demasiadas paginas
    When el job termina en estado "failed" con el error "file_too_complex"
    Then se muestra una alerta que menciona "demasiado grande o complejo"

  Scenario: No hay conexion con el servidor
    When guardo y el servidor no responde
    Then se muestra una alerta que menciona "servidor"
