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
| Playwright | Alternativa a `capturas_ui.mjs` para E2E y capturas de la web | Candidato: `npm i -D playwright` | `npx playwright test` | Gratis | candidato | baja |
| Lighthouse | Medir la web (`web/`) y accesibilidad | Candidato: `npx lighthouse http://127.0.0.1:8791 --view` | `npx lighthouse ...` | Gratis | candidato | media |
| GitHub Actions | CI visual que ya corre `test_visual.py` en cada push | Ya en `.github/workflows/` | Ver `.github/workflows/` | Gratis en repos publicos | verificado | base |

## Notas de la ronda (V11, 2026-12-29)

- Verificado en esta PC: Python 3.15.3, Node 26.15.0, `npm.cmd`/`npx.cmd` 11.21.3 (los `.ps1` estan bloqueados por ExecutionPolicy), Git 2.56.1, Rust 1.100.1, FFmpeg 9.1, Edge.
- `gh` 2.108.0 instalado en `C:\Program Files\GitHub CLI\gh.exe` via winget, sin sesion todavia (`gh auth login` lo corre Verse).
- `oxlint` 1.100.0 limpio con `--deny-warnings` (`ui/js` y `web/app.js`); `.oxlintrc.json` deja `no-unused-vars` solo para variables locales porque las funciones de nivel superior se invocan desde HTML u otros modulos.
- `ruff` 0.17.8 limpio con `ruff.toml` (`select = ["E9", "F"]`) tras corregir 13 imports/variables sin usar; ambos linters agregados a `.github/workflows/verificar.yml`.
- `gitleaks` 8.30.1 y `ripgrep` 16.0.0 (MSVC) instalados via winget y probados; `gitleaks git . --redact` escaneo 91 commits sin fugas.
- `7z` y `pwsh` 7 siguen ausentes; `openssl` de Git (`C:\Program Files\Git\usr\bin\openssl.exe`) sirve para `nucleo/tls.py`.

## Recomendaciones abiertas

1. `gh auth login` (lo hace Verse): releases e issues desde consola y verificar CI.
2. Revisar el primer run de `verificar.yml` en GitHub Actions con los pasos nuevos de ruff y oxlint.
3. Correr `gitleaks git . --redact` antes de cada push a `main` junto con `revisar-publicacion.py`.
