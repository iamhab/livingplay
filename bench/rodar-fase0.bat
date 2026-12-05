@echo off
rem SPDX-License-Identifier: MIT
rem Copyright (c) 2026 André Habib - Livingplay (https://github.com/iamhab/livingplay)
rem Fase 0: testes isolados e medicoes. Nao usa a rede do YouTube nem os seus dados.
chcp 65001 >nul
cd /d "%~dp0.."
set "PY=.venv\Scripts\python.exe"
if not exist "%PY%" (
  echo Nao encontrei %CD%\%PY%
  pause
  exit /b 1
)
echo.
echo  Feche o Livingplay. Deixe o computador ligado e sem uso por cerca de 1 hora:
echo  janelas do programa vao abrir e fechar sozinhas. Nao as minimize.
echo.
pause
echo Instalando as ferramentas de desenvolvimento (py-spy e Playwright)...
"%PY%" -m pip install --quiet --only-binary=:all: py-spy
if errorlevel 1 echo AVISO: py-spy nao instalou; sigo sem ele.
"%PY%" -m pip install --quiet --only-binary=:all: playwright
if errorlevel 1 (
  echo AVISO: Playwright nao instalou; sigo sem ele.
) else (
  "%PY%" -m playwright install chromium
  if errorlevel 1 echo AVISO: o Chromium do Playwright nao foi baixado.
)
"%PY%" bench\fase0.py %*
echo.
pause
