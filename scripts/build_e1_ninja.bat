@echo off
REM E1: сборка свежего llama.cpp master (458681e/b10729) — Ninja, nvcc 12.8, sm_89
REM Отдельная директория build-cu12-e1, чтобы не трогать работающий сервер из build-cu12.
call "C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat" >nul 2>&1
set CUDA_HOME=C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.8
set CUDACXX=C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.8\bin\nvcc.exe
set PATH=C:\Users\realmagnum\AppData\Local\hermes\hermes-agent\venv\Scripts;%PATH%
cd /d D:\!Projects\benchmark-models\src-llama\llama.cpp
if not exist build-cu12-e1 mkdir build-cu12-e1
cd build-cu12-e1
echo === cmake Ninja + nvcc 12.8 (vcvars) ===
"C:\Program Files\CMake\bin\cmake.exe" .. -G Ninja ^
  -DCMAKE_BUILD_TYPE=Release ^
  -DCMAKE_CUDA_COMPILER="C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.8\bin\nvcc.exe" ^
  -DGGML_CUDA=ON -DGGML_CUDA_FAST_MATH=ON -DGGML_CUDA_ARCHITECTURES=89 ^
  -DLLAMA_CURL=OFF -DLLAMA_SERVER=ON -DGGML_NATIVE=OFF ^
  > D:\!Projects\benchmark-models\downloads\build_e1_configure.log 2>&1
echo cmake exit: %ERRORLEVEL%
echo === ninja build (llama-server) ===
ninja llama-server > D:\!Projects\benchmark-models\downloads\build_e1_ninja.log 2>&1
echo ninja exit: %ERRORLEVEL%
