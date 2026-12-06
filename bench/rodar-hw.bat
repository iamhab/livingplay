@echo off
rem SPDX-License-Identifier: MIT
rem Copyright (c) 2026 Andre Habib - Livingplay (https://github.com/iamhab/livingplay)
rem Compara libx264 com a placa de video (tempo, tamanho, SSIM). So mede.
cd /d "%~dp0.."
call .venv\Scripts\python.exe bench\hw_encode.py %*
pause
