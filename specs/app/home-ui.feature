Feature: Pantalla principal con selector de herramientas
  Como usuario quiero elegir que quiero hacer con mi archivo y ver solo esa
  herramienta, sin recorrer una pagina larga con todas a la vez.

  Background:
    Given la pantalla muestra el titulo "Conversor de archivos"
    And un selector con las herramientas "Convertir audio", "PDF a Word",
      "Word y Excel a PDF", "Quitar fondo", "Unir o dividir PDF",
      "Organizar páginas", "Comprimir PDF", "Proteger PDF", "Fotos a PDF o Word" y "Pasar a Markdown"

  Scenario: Herramienta por defecto
    Given abro la pagina sin ningun enlace a una herramienta
    Then esta seleccionada "Convertir audio"
    And solo se ve el panel de esa herramienta

  Scenario: Cambiar de herramienta
    When elijo "Unir o dividir PDF" en el selector
    Then se ve el panel "Unir y dividir PDF"
    And el panel anterior queda oculto
    And la direccion de la pagina termina en "#pdf"

  Scenario: Abrir una herramienta desde un enlace
    Given abro la pagina con la direccion terminada en "#markdown"
    Then esta seleccionada "Pasar a Markdown"

  Scenario: Volver a una herramienta conserva su estado
    Given elegi un archivo en "Convertir audio"
    When cambio a otra herramienta y vuelvo a "Convertir audio"
    Then el archivo sigue elegido

  Scenario: Navegar el selector con el teclado
    Given el foco esta en "Convertir audio"
    When pulso la flecha hacia abajo
    Then queda seleccionada "PDF a Word" y recibe el foco

  Scenario: En el celular la herramienta elegida queda de primera
    Given estoy en un celular y el selector se muestra como carrusel horizontal
    When toco "Comprimir PDF" en el carrusel
    Then el carrusel se desliza con una animacion hasta dejar "Comprimir PDF" al inicio
    And el panel de la herramienta aparece con un desliz corto
    And si pedi reducir el movimiento, el cambio es inmediato y sin animacion

  Scenario: En escritorio la lista no se mueve
    Given el selector se muestra como lista vertical
    When elijo otra herramienta
    Then la lista no se desplaza
