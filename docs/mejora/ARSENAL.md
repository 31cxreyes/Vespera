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
| GitHub CLI (`gh`) | Releases, issues, PRs, research desde consola, `gh run` de CI | Instalado con winget (`C:\Program Files\GitHub CLI\gh.exe`, 2.108.0); falta `gh auth login` de Verse | `gh auth login`, `gh release view` | Gratis, requiere login GitHub | instalado | alta |
| ripgrep (`rg`) | Busqueda rapida en el repo y en jars/codigo | `winget install BurntSushi.ripgrep.MSVC` (16.0.0; exe en `%LOCALAPPDATA%\Microsoft\WinGet\Packages\...\rg.exe`) | `rg "patron" ui nucleo` | Gratis | verificado | media |
| 7-Zip (`7z`) | Inspeccionar jars, zips y apks | NO instalado | `7z l archivo.jar` | Gratis | candidato | baja |
| oxlint | Lint de JS muy rapido para `ui/js/*.js` y `web/app.js` | `npm.cmd install -g oxlint` (1.100.0); config en `.oxlintrc.json` (`no-unused-vars` solo variables locales) | `oxlint.cmd ui\js web\app.js --deny-warnings` | Gratis | verificado (limpio, enchufado a CI) | alta |
| ruff | Lint/formato de Python en `nucleo/`, `pruebas/`, `servidor.py` | `uv tool install ruff` (0.17.8, en `~\.local\bin\ruff.exe`); `ruff.toml` con `select = ["E9", "F"]`; enchufado a `verificar.yml` | `ruff check nucleo pruebas herramientas servidor.py lanzar_cli.py` | Gratis | verificado (limpio) | alta |
| gitleaks | Escanear secretos en el repo e historial antes de publicar | `winget install Gitleaks.Gitleaks` (8.30.1; exe en `%LOCALAPPDATA%\Microsoft\WinGet\Packages\...\gitleaks.exe`) | `gitleaks git . --no-banner --redact` | Gratis | verificado (91 commits sin fugas) | media |
| axe-core 4.14.1 | Auditoria de accesibilidad WCAG (contraste, nombres accesibles, ARIA, labels, ids duplicados) sobre la UI real | `npm.cmd install --no-save --no-package-lock axe-core@4.14.1` en la raiz (sin `package.json` ni lock; `node_modules/` en `.gitignore`); CI lo instala en el job `visual` antes de la regresion. `capturas_ui.mjs` carga `axe.min.js` desde `VESPERA_AXE` o `node_modules` (raiz/pruebas) y lo inyecta por `Runtime.evaluate` en el CDP de Edge | `VESPERA_VISUAL=1 python -m unittest pruebas.test_visual -v`; `axe.run(document, { resultTypes: ["violations"], runOnly: tags wcag2a/wcag2aa/wcag21a/wcag21aa/wcag22aa })` por estado; `test_visual.py` falla si hay hallazgos | Gratis, sin cuenta ni API | verificado (integrado en `capturas_ui.mjs`, `test_visual.py` y CI; 4.14.1 sigue siendo `latest` en npm) | alta |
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

## Nota de ronda — accesibilidad UI (2026-12-29, integrada)

- `axe-core` 4.14.1 quedo integrado en `pruebas/capturas_ui.mjs` (carga `axe.min.js` desde `VESPERA_AXE` o `node_modules` de la raiz/pruebas, `axe: true` y `estados[].axe` en `reporte.json`), en `pruebas/test_visual.py` (`test_accesibilidad_axe_sin_violaciones`) y en `.github/workflows/verificar.yml` (job `visual`, `npm install --no-save --no-package-lock axe-core@4.14.1` antes de la regresion).
- Verificacion de solo lectura (2026-12-29): `verificar.yml` parsea como YAML valido (3 jobs: `pruebas`, `secretos`, `visual`). En un directorio vacio, `npm.cmd install --no-save --no-package-lock axe-core@4.14.1` deja `node_modules/axe-core/axe.min.js` sin crear `package.json` ni `package-lock.json`, y `node --check` y `oxlint --deny-warnings` siguen en 0. En el job `visual`, `node --check` y `oxlint` corren antes de la instalacion y `oxlint` se instala global (`oxlint@1.100.0`), asi que `node_modules` no interfiere.
- CSP: `ui/index.html`, `web/index.html`, `mock_ui.py` y `escritorio/src-tauri` no definen CSP. Prueba con Edge headless 159 y cabecera estricta `Content-Security-Policy: default-src 'self'; script-src 'self'; style-src 'self'; object-src 'none'`: `axe.min.js` inyectado por `Runtime.evaluate` corrio igual (CDP no esta sujeto al CSP de la pagina) y detecto violaciones (`button-name`, `image-alt`, `page-has-heading-one`).
- No hace falta fijar `VESPERA_AXE` en el workflow: `capturas_ui.mjs` resuelve `join(AQUI, "..", "node_modules", ...)` relativo al script (independiente del cwd) y el `npm install` en la raiz deja el paquete ahi. `VESPERA_AXE` queda solo como override local/empaquetado. Ojo: si falta `node_modules`, `axe` se apaga en silencio (`reporte.axe=false` y el test hace `return`), asi que en local hay que correr el `npm.cmd install ...` para paridad con CI.
- `axe-core@4.14.1` sigue siendo `latest` en npm (`dist-tags`: `latest: 4.14.1`, `next: 4.14.1-canary.a2d21d2`).
- Prueba previa real (Edge 159, `mock_ui.py`, 1320x820) donde axe detecto 2 fallos que el chequeo viejo no veia: `select-name` (critical) en `#ajuste-jvm-preset` (`ajustes`) y `label-content-name-mismatch` (serious) en `button[data-vista="local"]` (`inicio`/`ajustes`/`instancias`). Ahora son bloqueantes en `test_visual.py` si reaparecen.

## Recomendaciones abiertas

1. `gh auth login` (lo hace Verse): releases e issues desde consola y verificar CI.
2. Revisar el primer run de `verificar.yml` en GitHub Actions con los pasos nuevos de ruff, oxlint y axe-core.
3. Correr `gitleaks git . --redact` antes de cada push a `main` junto con `revisar-publicacion.py`.
4. En local, correr `npm.cmd install --no-save --no-package-lock axe-core@4.14.1` una vez (o antes de `test_visual`) para que axe no se omita; al actualizar axe-core, cambiar la version en el workflow y en la documentacion.
