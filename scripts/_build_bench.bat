@echo off
call "C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat" >nul
cd /d D:\AI\runtimes\benchmark-models\src-llama\build-cu12
ninja llama-bench
echo BENCH_BUILD_RC=%ERRORLEVEL%
