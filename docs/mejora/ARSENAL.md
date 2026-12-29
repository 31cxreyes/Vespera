# Arsenal de Vespera

Catalogo de herramientas, MCPs, CLIs, librerias y scripts que @arsenal investiga, prueba y deja funcionando para el proyecto.

Estado: `verificado` (probado en esta PC), `instalado` (instalado sin probar a fondo), `candidato` (investigado, sin integrar), `descartado`.

| Herramienta | Para que sirve | Como se instalo | Como se usa | Costo / keys | Estado | Prioridad |
|-------------|----------------|-----------------|-------------|--------------|--------|-----------|
| Python 3.15.3 | Backend, pruebas, empaquetado | Ya en la PC | `python ...` | Gratis | verificado | base |
| Node.js 26.15.0 | `node --check`, capturas UI (`capturas_ui.mjs`) | Ya en la PC | `node ...` | Gratis | verificado | base |
| npm / npx | Instalar linters y utilidades JS | `npm` y `npx` no responden en PATH (revisar instalacion de Node) | — | Gratis | candidato | alta |
| Git 2.56.1 | Control de versiones, push a `main` | Ya en la PC | `git ...` | Gratis | verificado | base |
| Rust / Cargo 1.100.1 | Compilar `escritorio/` (Tauri) | Ya en la PC | `herramientas\construir-instalador.bat` | Gratis | verificado | base |
| Edge (Chromium) | Capturas headless por CDP, regresion visual | Ya en la PC (`Program Files (x86)\Microsoft\Edge\Application\msedge.exe`) | `node pruebas\capturas_ui.mjs <url> <salida>` | Gratis | verificado | base |
| MCP `browse` | Navegador real para QA visual y research | Global (`browse.exe mcp`) | Herramientas `browse_*` | Gratis | verificado | base |
| FFmpeg 9.1 | Convertir/recortar audio y video para la web o pruebas | Ya en la PC | `ffmpeg ...` | Gratis | verificado | media |
| Windows Script Host (`cscript`) | Automatizacion Windows sin dependencias | Ya en la PC | `cscript //nologo script.vbs` | Gratis | verificado | baja |
| GitHub CLI (`gh`) | Releases, issues, PRs, research desde consola, `gh run` de CI | NO instalado (probar `winget install GitHub.cli` o descargar de cli.github.com) | `gh auth login`, `gh release view` | Gratis, requiere login GitHub | candidato | alta |
| ripgrep (`rg`) | Busqueda rapida en el repo y en jars/codigo | NO instalado (descargar de github.com/BurntSushi/ripgrep/releases) | `rg "patron" ui nucleo` | Gratis | candidato | media |
| 7-Zip (`7z`) | Inspeccionar jars, zips y apks | NO instalado | `7z l archivo.jar` | Gratis | candidato | baja |
| oxlint | Lint de JS muy rapido para `ui/js/*.js` y `web/app.js` | Candidato: `npx oxlint ui/js web/app.js` (cuando npm responda) o binario de github.com/oxc-project/oxc | `npx oxlint ...` | Gratis | candidato | alta |
| gitleaks | Escanear secretos en el repo e historial antes de publicar | Candidato: binario de github.com/gitleaks/gitleaks/releases | `gitleaks git` | Gratis | candidato | media |
| Playwright | Alternativa a `capturas_ui.mjs` para E2E y capturas de la web | Candidato: `npm i -D playwright` | `npx playwright test` | Gratis | candidato | baja |
| Lighthouse | Medir la web (`web/`) y accesibilidad | Candidato: `npx lighthouse http://127.0.0.1:8791 --view` | `npx lighthouse ...` | Gratis | candidato | media |
| GitHub Actions | CI visual que ya corre `test_visual.py` en cada push | Ya en `.github/workflows/` | Ver `.github/workflows/` | Gratis en repos publicos | verificado | base |

## Notas de la ronda

- Esta PC tiene Python 3.15.3, Node 26.15.0, Git 2.56.1, Rust 1.100.1, FFmpeg 9.1 y Edge. No tiene `gh`, `rg`, `7z`, `npm`/`npx` funcionales (revisar instalacion de Node si se quiere usar linters via npx).
- Prioridad inmediata: resolver `npm`/`npx`, instalar `gh` y `oxlint`, y probar `gitleaks` contra el repo.

## Recomendaciones abiertas

1. `gh` autenticado: acelera releases, issues y verificacion de CI sin salir de la terminal.
2. `oxlint`: lint instantaneo de los ~14 modulos JS de `ui/` y `web/`.
3. `gitleaks`: chequeo extra antes de cada push a `main`.
