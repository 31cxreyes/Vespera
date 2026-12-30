# Arsenal de Vespera

Catalogo de herramientas, MCPs, CLIs, librerias y scripts que @arsenal investiga, prueba y deja funcionando para el proyecto.

Estado: `verificado` (probado en esta PC), `instalado` (instalado sin probar a fondo), `candidato` (investigado, sin integrar), `descartado`.

| Herramienta | Para que sirve | Como se instalo | Como se usa | Costo / keys | Estado | Prioridad |
|-------------|----------------|-----------------|-------------|--------------|--------|-----------|
| Python 3.15.3 | Backend, pruebas, empaquetado | Ya en la PC | `python ...` | Gratis | verificado | base |
| Node.js 26.15.0 | `node --check`, capturas UI (`capturas_ui.mjs`) | Ya en la PC | `node ...` | Gratis | verificado | base |
| npm / npx | Instalar linters y utilidades JS | Ya en la PC como `npm.cmd` / `npx.cmd` (npm 11.21.3; ExecutionPolicy bloquea los `.ps1`) | `npm.cmd ...`, `npx.cmd ...` | Gratis | verificado | base |
| Git 2.56.1 | Control de versiones, push a `main` | Ya en la PC | `git ...` | Gratis | verificado | base |
| Rust / Cargo 1.100.1 | Compilar `escritorio/` (Tauri) | Ya en la PC | `herramientas\construir-instalador.bat` | Gratis | verificado | base |
| Edge (Chromium) | Capturas headless por CDP, regresion visual | Ya en la PC (`Program Files (x86)\Microsoft\Edge\Application\msedge.exe`) | `node pruebas\capturas_ui.mjs <url> <salida>` | Gratis | verificado | base |
| MCP `browse` | Navegador real para QA visual y research | Global (`browse.exe mcp`) | Herramientas `browse_*` | Gratis | verificado | base |
| FFmpeg 9.1 | Convertir/recortar audio y video para la web o pruebas | Ya en la PC | `ffmpeg ...` | Gratis | verificado | media |
| Windows Script Host (`cscript`) | Automatizacion Windows sin dependencias | Ya en la PC | `cscript //nologo script.vbs` | Gratis | verificado | baja |
| GitHub CLI (`gh`) | Releases, issues, PRs, research desde consola, `gh run` de CI | Instalado con winget (`C:\Program Files\GitHub CLI\gh.exe`, 2.108.0); sesion activa de `31cxreyes` (`gh auth status` OK, scopes `repo`/`workflow`) | `gh run view <id> --json ...`, `gh run view --job=<id> --log`, `gh release view` | Gratis, requiere login GitHub | verificado | alta |
| ripgrep (`rg`) | Busqueda rapida en el repo y en jars/codigo | `winget install BurntSushi.ripgrep.MSVC` (16.0.0; exe en `%LOCALAPPDATA%\Microsoft\WinGet\Packages\...\rg.exe`) | `rg "patron" ui nucleo` | Gratis | verificado | media |
| 7-Zip (`7z`) | Inspeccionar jars, zips y apks | NO instalado | `7z l archivo.jar` | Gratis | candidato | baja |
| oxlint | Lint de JS muy rapido para `ui/js/*.js` y `web/app.js` | `npm.cmd install -g oxlint` (1.100.0); config en `.oxlintrc.json` (`no-unused-vars` solo variables locales) | `oxlint.cmd ui\js web\app.js --deny-warnings` | Gratis | verificado (limpio, enchufado a CI) | alta |
| ruff | Lint/formato de Python en `nucleo/`, `pruebas/`, `servidor.py` | `uv tool install ruff` (0.17.8, en `~\.local\bin\ruff.exe`); `ruff.toml` con `select = ["E9", "F"]`; enchufado a `verificar.yml` | `ruff check nucleo pruebas herramientas servidor.py lanzar_cli.py` | Gratis | verificado (limpio) | alta |
| gitleaks | Escanear secretos en el repo e historial antes de publicar | `winget install Gitleaks.Gitleaks` (8.30.1; exe en `%LOCALAPPDATA%\Microsoft\WinGet\Packages\...\gitleaks.exe`) | `gitleaks git . --no-banner --redact` | Gratis | verificado (91 commits sin fugas) | media |
| axe-core 4.14.1 | Auditoria de accesibilidad WCAG (contraste, nombres accesibles, ARIA, labels, ids duplicados) sobre la UI real | **OBLIGATORIO** en la regresion visual. `npm.cmd install --no-save --no-package-lock --ignore-scripts axe-core@4.14.1` en la raiz (CI job `visual`; sin `package.json` ni lock, `node_modules/` en `.gitignore`). `capturas_ui.mjs` resuelve la ruta con `createRequire(import.meta.url).resolve("axe-core/axe.min.js")`, override `VESPERA_AXE` y fallback `Launcher-PC/node_modules/axe-core/axe.min.js` (sin depender del cwd); inyecta `axe.min.js` por `Runtime.evaluate` en el CDP de Edge | `VESPERA_VISUAL=1 python -m unittest pruebas.test_visual -v`; `axe.run(document, { resultTypes: ["violations"], runOnly: tags wcag2a/wcag2aa/wcag21a/wcag21aa/wcag22aa })` por estado; `test_accesibilidad_axe_sin_violaciones` falla si `reporte.axe` es falso o hay hallazgos (sin bypass silencioso); CDP con timeout de 60 s por comando | Gratis, sin cuenta ni API | verificado (obligatorio e integrado en `capturas_ui.mjs`, `test_visual.py` y CI; 4.14.1 = `latest` en npm; run 52665539910 en verde) | alta |
| @axe-core/cli | Wrapper CLI de axe con Selenium | Descartado para esta PC: depende de `chromedriver ~154` y Chrome; aqui hay Edge 159 y no hay Chrome | `axe <url>` | Gratis | descartado | baja |
| pa11y | Auditoria de accesibilidad por CLI | Descartado: arrastra Puppeteer con su propio Chromium; duplica el Edge/CDP que ya funciona | `pa11y <url>` | Gratis | descartado | baja |
| Playwright | Alternativa a `capturas_ui.mjs` para E2E y capturas de la web | Candidato: `npm.cmd i -D playwright`; no conviene para el flujo actual (duplica Edge/CDP y suma navegadores, ~150 MB), solo si hace falta E2E cross-browser | `npx.cmd playwright test` | Gratis | candidato | baja |
| Lighthouse | Medir rendimiento/SEO/accesibilidad de la web (`web/`), no de la UI local | Candidato para `web/`; pesado (~40 MB) y usa axe-core por debajo: `npx.cmd lighthouse http://127.0.0.1:8791 --only-categories=accessibility` con `CHROME_PATH` apuntando a Edge | `npx.cmd lighthouse ...` | Gratis | candidato | media |
| GitHub Actions | CI visual que ya corre `test_visual.py` en cada push | Ya en `.github/workflows/` | Ver `.github/workflows/` | Gratis en repos publicos | verificado | base |

## Notas de la ronda (V11, 2026-12-29)

- Verificado en esta PC: Python 3.15.3, Node 26.15.0, `npm.cmd`/`npx.cmd` 11.21.3 (los `.ps1` estan bloqueados por ExecutionPolicy), Git 2.56.1, Rust 1.100.1, FFmpeg 9.1, Edge.
- `gh` 2.108.0 instalado en `C:\Program Files\GitHub CLI\gh.exe` via winget, sin sesion todavia (`gh auth login` lo corre Verse).
- `oxlint` 1.100.0 limpio con `--deny-warnings` (`ui/js` y `web/app.js`); `.oxlintrc.json` deja `no-unused-vars` solo para variables locales porque las funciones de nivel superior se invocan desde HTML u otros modulos.
- `ruff` 0.17.8 limpio con `ruff.toml` (`select = ["E9", "F"]`) tras corregir 13 imports/variables sin usar; ambos linters agregados a `.github/workflows/verificar.yml`.
- `gitleaks` 8.30.1 y `ripgrep` 16.0.0 (MSVC) instalados via winget y probados; `gitleaks git . --redact` escaneo 91 commits sin fugas.
- `7z` y `pwsh` 7 siguen ausentes; `openssl` de Git (`C:\Program Files\Git\usr\bin\openssl.exe`) sirve para `nucleo/tls.py`.

## Nota de ronda — accesibilidad UI (ronda 0545260, estado final)

- `axe-core` 4.14.1 es **obligatorio** en la regresion visual: `test_accesibilidad_axe_sin_violaciones` hace `assertTrue(reporte.get("axe"))` y falla si axe no cargo o si hay hallazgos; se quito el bypass silencioso que antes hacia `return` cuando `reporte.axe` era falso.
- Resolucion de ruta en `capturas_ui.mjs`: `createRequire(import.meta.url).resolve("axe-core/axe.min.js")` (sin depender del cwd), override `VESPERA_AXE` y fallback `Launcher-PC/node_modules/axe-core/axe.min.js`; si nada existe, `AXE` queda vacio y la regresion falla explicitamente. En CI alcanza con `node_modules`; `VESPERA_AXE` es solo override local.
- CI (`.github/workflows/verificar.yml`, job `visual`): `npm install --no-save --no-package-lock --ignore-scripts axe-core@4.14.1` antes de la regresion. `--ignore-scripts` evita scripts de instalacion; no crea `package.json` ni lock. `node --check` y `oxlint` (global `1.100.0`) corren antes y no interfieren. YAML valido (3 jobs).
- Robustez CDP en `capturas_ui.mjs`: timeout de 60 s por comando (`CDP sin respuesta: <method>`), rechazo de pendientes al cerrar/errorear el WebSocket (`conexion con Edge cerrada/con error`), y timeouts en los fetch de arranque (`AbortSignal.timeout(2000)` para `/json/version`, `5000` para `/json/new`). `test_visual.py` reintenta una vez ante `net::ERR_*`, `conexion con Edge` o `CDP sin respuesta`.
- Evidencia CI (run `52665539910`, commit `0545260`, job `visual` `162984094898`, 1m49s, success): paso `axe-core para la regresion visual` → `added 1 package in 840ms`; `test_accesibilidad_axe_sin_violaciones ... ok`; `Ran 5 tests in 76.237s` / `OK`. El log no imprime `axe=N` porque `test_visual.py` captura el stdout de `capturas_ui.mjs` (solo se ve si falla); el assert obligatorio + el paso de npm ya prueban que axe cargo. Imprimir `capturas=... axe=...` en `test_visual.py` seria solo trazabilidad opcional, no necesario para el gate.
- CSP: `ui/index.html`, `web/index.html`, `mock_ui.py` y `escritorio/src-tauri` no definen CSP; con cabecera estricta probada en Edge headless 159, `Runtime.evaluate` no queda sujeto al CSP y axe corrio igual.
- Local: sin `node_modules` el test falla a proposito con mensaje claro; correr `npm.cmd install --no-save --no-package-lock --ignore-scripts axe-core@4.14.1` o definir `VESPERA_AXE`. `axe-core@4.14.1` sigue siendo `latest` en npm.

## Recomendaciones abiertas

1. En local, instalar axe una vez (`npm.cmd install --no-save --no-package-lock --ignore-scripts axe-core@4.14.1`) antes de `VESPERA_VISUAL=1 python -m unittest pruebas.test_visual -v`; sin eso el test falla a proposito.
2. Al actualizar `axe-core`, cambiar la version en `.github/workflows/verificar.yml`, `capturas_ui.mjs` (si aplica) y este documento; verificar `npm view axe-core version` antes.
3. Opcional (no hecho, fuera de alcance): que `test_visual.py` imprima `capturas=... axe=...` o el numero de estados auditados para trazabilidad en el log de CI.
4. `7z` y `pwsh` 7 siguen ausentes; `gh` ya tiene sesion activa (`31cxreyes`) y `gitleaks git . --redact` sigue siendo el chequeo previo a push.
