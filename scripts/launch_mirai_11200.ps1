Set-Location 'D:\AI\projects\mirai-s-ada'
& .\tooling\stop.ps1 | Out-Null
Start-Sleep 2
$cmd = 'powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "D:\AI\projects\mirai-s-ada\run_mirai_11200.ps1"'
$r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{ CommandLine = $cmd; CurrentDirectory = 'D:\AI\projects\mirai-s-ada' }
"supervisor pid=$($r.ProcessId) rc=$($r.ReturnValue)"
