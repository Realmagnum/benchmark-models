@echo off
set PATH=C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.8\bin;%PATH%
"D:\!Projects\benchmark-models\runtime-mainline\build-cu12\bin\Release\llama-server.exe" -m "D:/LMStudio/models/unsloth/Qwen3.6-35B-A3B-MTP-GGUF/Qwen3.6-35B-A3B-MTP-UD-Q4_K_XL.gguf" --alias local -ngl 999 -ncmoe 16 -c 32768 -ctk q8_0 -ctv q8_0 -fa on -t 12 -b 4096 -ub 4096 --spec-type draft-mtp --spec-draft-n-min 1 --spec-draft-n-max 3 --chat-template-kwargs "{\"enable_thinking\":false}" --host 127.0.0.1 --port 8110 > "D:\!Projects\benchmark-models\scripts\llama_restart_b2.log" 2>&1
