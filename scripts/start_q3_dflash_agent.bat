@echo off
setlocal
set "PATH=C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.8\bin;%PATH%"
set "ROOT=D:\!Projects\benchmark-models"
set "BIN=%ROOT%\src-llama\llama.cpp\build-cu12-e1\bin\llama-server.exe"
set "M=D:\LMStudio\models\unsloth\Qwen3.6-35B-A3B-MTP-GGUF"
"%BIN%" ^
 -m "%M%\Qwen3.6-35B-A3B-MTP-UD-Q3_K_XL.gguf" ^
 --model-draft "%M%\Qwen3.6-35B-A3B-DFlash-williamliao-Q8_0.gguf" ^
 --spec-type draft-dflash --spec-draft-n-min 1 --spec-draft-n-max 4 --spec-draft-ngl all ^
 --alias qwen3.6-q3-dflash --fit on --fit-ctx 262144 -c 262144 -np 1 ^
 -ctk q4_0 -ctv q4_0 -fa on -t 12 -b 2048 -ub 512 ^
 --jinja --host 0.0.0.0 --port 11200 ^
 >> "%ROOT%\scripts\q3_dflash_agent_server.log" 2>&1
