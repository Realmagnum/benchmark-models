Set-Location 'D:\!Projects\mirai-s-ada'
& .\tooling\stop.ps1 | Out-Null
Start-Sleep 2
$cmd = 'powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "D:\!Projects\mirai-s-ada\run_mirai_11200.ps1"'
$r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{ CommandLine = $cmd; CurrentDirectory = 'D:\!Projects\mirai-s-ada' }
"supervisor pid=$($r.ProcessId) rc=$($r.ReturnValue)"
