@echo off
call "C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat" >nul
cd /d D:\!Projects\benchmark-models\src-llama\llama.cpp\build-cu12
ninja llama-bench
echo BENCH_BUILD_RC=%ERRORLEVEL%
