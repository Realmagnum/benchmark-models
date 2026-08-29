@echo off
REM Конфигурация llama.cpp под Ninja с VS-окружением и nvcc 12.8
call "C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat" >nul 2>&1
set CUDA_HOME=C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.8
set CUDACXX=C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.8\bin\nvcc.exe
set PATH=C:\Users\realmagnum\AppData\Local\hermes\hermes-agent\venv\Scripts;%PATH%
cd /d D:\!Projects\benchmark-models\src-llama\llama.cpp
rmdir /s /q build-cu12 2>nul
mkdir build-cu12
cd build-cu12
echo === cmake Ninja + nvcc 12.8 (vcvars) ===
"C:\Program Files\CMake\bin\cmake.exe" .. -G Ninja ^
  -DCMAKE_BUILD_TYPE=Release ^
  -DCMAKE_CUDA_COMPILER="C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.8\bin\nvcc.exe" ^
  -DGGML_CUDA=ON -DGGML_CUDA_FAST_MATH=ON -DGGML_CUDA_ARCHITECTURES=89 ^
  -DLLAMA_CURL=OFF -DLLAMA_SERVER=ON -DGGML_NATIVE=OFF ^
  > D:\!Projects\benchmark-models\downloads\build_cmake_config4.log 2>&1
echo cmake exit: %ERRORLEVEL%
