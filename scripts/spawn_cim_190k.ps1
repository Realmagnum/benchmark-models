$cmd = 'D:\AI\runtimes\benchmark-models\runtime-mirai\build-cu12\bin\Release\llama-server.exe -m D:\AI\models\hf\alesha-pro\Qwen3.8-27B-S-mirai-GGUF\Qwen3.8-27B-S-mirai.gguf --host 0.0.0.0 --port 11200 --alias Mirai-S -c 190000 -np 1 -ctk q4_0 -ctv q4_0 -fa on --spec-type draft-mtp,ngram-simple --spec-draft-n-max 3 --spec-ngram-simple-size-n 4 --spec-ngram-simple-size-m 24 -b 1024 -ub 512 -ngl 99 --fit off --metrics --log-file D:\!Projects\benchmark-models\scripts\mirai_11200.log'
$dir = 'D:\AI\runtimes\benchmark-models\runtime-mirai\build-cu12\bin\Release'
$res = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{ CommandLine = $cmd; CurrentDirectory = $dir }
Write-Output "ReturnValue: $($res.ReturnValue), ProcessId: $($res.ProcessId)"
