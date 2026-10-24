param([switch]$AutoFit)
$ErrorActionPreference = 'Stop'
$taskBinary = 'D:/AI/runtimes/runtime-mirai/build-cu12/bin/Release/llama-server.exe'
$taskModel = 'D:/AI/models/hf/alesha-pro/Qwen3.8-27B-S-mirai-GGUF/Qwen3.8-27B-S-mirai.gguf'
if (-not (Test-Path -LiteralPath $taskBinary)) { throw 'Mirai runtime is not built.' }
if (-not (Test-Path -LiteralPath $taskModel)) { throw 'Mirai model download is not complete.' }
if (Get-NetTCPConnection -State Listen -LocalPort 8110 -ErrorAction SilentlyContinue) { throw 'Port 8110 is already occupied.' }
$taskArguments = @('-m', $taskModel, '--host', '127.0.0.1', '--port', '8110', '--alias', 'Mirai-S', '--jinja', '-c', '524288', '--kv-unified-per-slot', '262144', '-np', '2', '-ctk', 'q4_0', '-ctv', 'q4_0', '-fa', 'on', '--spec-type', 'draft-mtp', '--spec-draft-n-max', '3', '-b', '1024', '-ub', '512', '--slots')
if ($AutoFit) { $taskArguments += @('--fit', 'on') } else { $taskArguments += @('-ngl', '99', '--fit', 'off') }
$taskStamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$taskLog = Join-Path $PSScriptRoot "mirai-256k-2slots-$taskStamp"
$taskProcess = Start-Process -FilePath $taskBinary -ArgumentList $taskArguments -WorkingDirectory (Split-Path $taskBinary) -WindowStyle Hidden -RedirectStandardOutput "$taskLog.out.log" -RedirectStandardError "$taskLog.err.log" -PassThru
@{ pid = $taskProcess.Id; binary = $taskBinary; arguments = $taskArguments; stdout = "$taskLog.out.log"; stderr = "$taskLog.err.log" } | ConvertTo-Json -Depth 4 | Set-Content "$taskLog.launch.json" -Encoding utf8
Write-Output "PID=$($taskProcess.Id)"
Write-Output "LOG=$taskLog.err.log"
