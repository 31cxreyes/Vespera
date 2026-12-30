# Agentes de Vespera

Configurados en `02_Vespera/.opencode/agents/` y `02_Vespera/opencode.jsonc`. Todos tienen acceso total a herramientas (`shell`, edicion, web, navegador, subagentes, skills, MCP).

| Agente | Modo | Rol |
|--------|------|-----|
| `director` | primary | Capataz: ordena el backlog, reparte trabajo, ejecuta el ciclo de automejora y pushea a `main` sin pedir permiso. |
| `constructor` | subagent | Implementa a lo bruto: backend, UI, Tauri, web, pruebas; trae codigo de donde haga falta hasta dejar todo verde. |
| `critico` | subagent | Auditor brutal: usuario nuevo, seguridad, legal, robustez, rendimiento. Hallazgos P0-P3 con repro. |
| `disenador` | subagent | Disena e implementa `ui/` y `web/` con patrones robados a los mejores productos. |
| `investigador` | subagent | Espia competitivo: ideas y quejas reales de otros launchers con fuentes y fechas. |
| `validador` | subagent | Verifica de forma independiente: corre pruebas, rompe casos limite y aprueba/rechaza con evidencia. |
| `arsenal` | subagent | Caza, instala, configura y prueba herramientas/MCPs/CLIs para acelerar el proyecto (`ARSENAL.md`). |
| `cazador` | subagent | Saquea codigo de otros proyectos, lo adapta y lo deja funcionando (`FUENTES.md`). |
| `seguridad` | subagent | Red team: ataca API local, zips, updater, servidor local y Tauri; parchea y anade pruebas. |

## Arranque

Abrir OpenCode en `02_Vespera` (o en `Launcher-PC`) y usar el agente `director` (ya es el `default_agent` del proyecto).

Ejemplos:

- `Director, revisa el backlog y ejecuta la siguiente vuelta completa.`
- `@critico rompe todo lo que puedas del servidor local y la API.`
- `@arsenal busca e integra herramientas nuevas para pruebas visuales y de seguridad.`
- `@cazador trae una implementacion decente de resolucion de dependencias de mods.`

## Regla de oro: agente caido, agente relanzado

Si un agente se corta por cualquier motivo (limite de uso del proveedor, error de API, timeout, sesion caida, respuesta vacia, cierre inesperado), se vuelve a levantar de inmediato: follow-up al mismo `sessionID` y, si ya no existe, relanzarlo con el encargo completo. Minimo 3 reintentos; si sigue fallando, se parte la tarea o se reasigna a otro agente, pero nunca se deja huerfana. Si el corte es por limite de uso (p. ej. `Free usage limit reached`), se reintenta igual hasta 3 veces; si el limite persiste, el director o los agentes vivos cubren la tarea y el agente original se relanza cuando vuelva el servicio para que revise y complete. Si el director hizo el trabajo de un agente caido, igual lo relanza.

**Al decir "continua"**: cuando Verse diga "continua" o "continue" (o equivalente), el director reactiva a TODOS los agentes del equipo (caidos, inactivos y sin encargo) con tareas concretas y sigue la conversacion y el ciclo de mejora sin esperar otra orden. No alcanza con relanzar solo al ultimo que se corto.

## Reglas que siguen todos

- Pruebas con `VESPERA_DATOS` temporal; nunca `Launcher-PC/datos` ni `%APPDATA%\Vespera`.
- Sin releases/tags/version publicada sin pedido explicito de Verse.
- `nucleo/` solo biblioteca estandar.
- Sin debilitar pruebas, sin stubs, sin `TODO` a medias.
