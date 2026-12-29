@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0.."

rem Backend de Vespera para la red local con HTTPS autofirmado.
rem Genera datos\tls\vespera.crt y vespera.key con el openssl de Git.
rem El telefono (navegador) muestra una advertencia de certificado la primera vez:
rem continuar solo en una red local de confianza. La clave se imprime abajo.
rem Si Windows pregunta por el firewall, permitir en redes privadas.

python servidor.py --host 0.0.0.0 --puerto 8765 --https
if errorlevel 1 (
  echo.
  echo No pude iniciar el servidor HTTPS del telefono.
  pause
  exit /b 1
)
