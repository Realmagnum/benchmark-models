@echo off
REM Сборка llama.cpp (Ninja, nvcc 12.8, sm_89) — Release
call "C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat" >nul 2>&1
set CUDA_HOME=C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.8
set PATH=C:\Users\realmagnum\AppData\Local\hermes\hermes-agent\venv\Scripts;%PATH%
cd /d D:\!Projects\benchmark-models\src-llama\llama.cpp\build-cu12
echo === ninja build (llama-server) ===
ninja llama-server > D:\!Projects\benchmark-models\downloads\build_ninja.log 2>&1
echo ninja exit: %ERRORLEVEL%
