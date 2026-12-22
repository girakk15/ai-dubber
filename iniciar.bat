@echo off
cd /d "%~dp0"
rem na primeira vez, ou se a instalacao parou no meio, instala sozinho
set "FALTA="
for %%p in (Scripts\pythonw.exe Lib\site-packages\onnxruntime Lib\site-packages\sherpa_onnx Lib\site-packages\numpy Lib\site-packages\yt_dlp Lib\site-packages\ctranslate2 Lib\site-packages\sentencepiece Lib\site-packages\espeakng_loader) do if not exist ".venv\%%p" set "FALTA=1"
if defined FALTA call "%~dp0instalar.bat" auto
if not exist ".venv\Scripts\pythonw.exe" exit /b 1
start "" ".venv\Scripts\pythonw.exe" programa\app.py
