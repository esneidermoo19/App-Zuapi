Feature: Tema claro y tema oscuro
  Como usuario quiero usar Zuapi con tema claro u oscuro. El amarillo es la
  insignia de la app y se mantiene en los dos temas: marca, boton principal,
  herramienta elegida y zona de carga activa.

  Scenario: Sin preferencia guardada se sigue al sistema
    Given no he elegido tema antes
    And mi sistema usa modo oscuro
    When abro la pagina
    Then la pagina se muestra con el tema oscuro

  Scenario: Cambiar de tema
    Given la pagina se muestra con el tema claro
    When pulso el boton "Tema oscuro"
    Then la pagina se muestra con el tema oscuro
    And el boton "Tema oscuro" queda marcado como activo

  Scenario: El tema elegido se recuerda
    Given elegi el tema oscuro
    When vuelvo a abrir la pagina
    Then la pagina se muestra con el tema oscuro aunque mi sistema use modo claro

  Scenario: Sin parpadeo al cargar
    Given elegi el tema oscuro
    When abro la pagina
    Then el tema se aplica antes de pintar la app, con un script propio (sin scripts en linea por la CSP)

  Scenario: Color de la barra del navegador y de las apps
    When cambio de tema
    Then la etiqueta "theme-color" usa el color de fondo del tema elegido

  Scenario: El texto sobre amarillo siempre es oscuro
    Given cualquiera de los dos temas
    Then el texto e iconos sobre fondo amarillo usan tinta oscura con contraste AA
