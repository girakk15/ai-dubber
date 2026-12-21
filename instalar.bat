@echo off
title Instalando o AI Dubber
cd /d "%~dp0"
echo ==============================================
echo   Instalando o AI Dubber (so 1 vez)
echo ==============================================
echo.
set "PY="
py -3.12 --version >nul 2>nul && set "PY=py -3.12"
if not defined PY py -3.13 --version >nul 2>nul && set "PY=py -3.13"
if not defined PY py -3.11 --version >nul 2>nul && set "PY=py -3.11"
if not defined PY py -3 --version >nul 2>nul && set "PY=py -3"
if not defined PY python --version >nul 2>nul && set "PY=python"
if not defined PY if exist "%LocalAppData%\Programs\Python\Python312\python.exe" set "PY="%LocalAppData%\Programs\Python\Python312\python.exe""
if not defined PY (
  echo Baixando o Python, pelo instalador do Windows...
  winget install -e --id Python.Python.3.12 --source winget --scope user --silent --accept-package-agreements --accept-source-agreements
  if exist "%LocalAppData%\Programs\Python\Python312\python.exe" set "PY="%LocalAppData%\Programs\Python\Python312\python.exe""
)
if not defined PY (
  echo Nao consegui instalar o Python sozinho.
  echo Instale o Python 3.12 e marque "Add python.exe to PATH" na instalacao.
  start https://www.python.org/downloads/release/python-31210/
  pause
  exit /b 1
)
echo Usando: %PY%
%PY% --version
if not exist ".venv\Scripts\python.exe" %PY% -m venv .venv
".venv\Scripts\python.exe" -m pip install --upgrade pip
".venv\Scripts\python.exe" -m pip install --upgrade -r requirements.txt
if errorlevel 1 (
  echo.
  echo Deu erro na instalacao. Tire um print desta tela.
  pause
  exit /b 1
)
rem atalho na area de trabalho, com o icone do programa
powershell -NoProfile -Command "$n='AI Dubber'; $a=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Desktop')+'\'+$n+'.lnk'); $a.TargetPath='%~dp0.venv\Scripts\pythonw.exe'; $a.Arguments='programa\app.py'; $a.WorkingDirectory='%~dp0'; $a.IconLocation='%~dp0web\icones\dublae.ico'; $a.Description='Dubla videos do YouTube na sua lingua'; $a.Save()" >nul 2>nul
echo.
echo ==============================================
echo   Pronto! Da proxima vez, use o atalho "AI Dubber" da area de trabalho
echo ==============================================
if not "%~1"=="auto" pause
