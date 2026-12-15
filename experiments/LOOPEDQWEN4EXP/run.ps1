# LOOPEDQWEN4EXP run.ps1 - compatibility smoke for looped profiles (T=1 / T=2).
# ASCII-only: Windows PowerShell 5.1 reads no-BOM .ps1 as ANSI; keep English prompt.
param(
  [Parameter(Mandatory=$true)][ValidateSet('t1','t2')]$Mode,
  [int]$Port = 18110,
  [int]$LoadTimeoutSec = 1800,
  [string]$EvidenceRoot = 'D:\AI\evidence\benchmark-models\LOOPEDQWEN4EXP'
)
$ErrorActionPreference = 'Stop'
$Src = if ($Mode -eq 't1') { 'D:\!Projects\llama-swap\profiles\looped-qwen4exp-t1-64k.json' } else { 'D:\!Projects\llama-swap\profiles\looped-qwen4exp-t2-64k.json' }
$ModelName = if ($Mode -eq 't1') { 'looped-qwen4exp-strata*t1-1slot-iq2-xs*64k' } else { 'looped-qwen4exp-strata*t2-1slot-iq2-xs*64k' }
$RunId = "loop-$Mode-64k-$(Get-Date -Format 'yyyyMMdd-HHmmss')"
$Evidence = Join-Path $EvidenceRoot $RunId
New-Item -ItemType Directory -Force -Path $Evidence | Out-Null
$LogFile = Join-Path $Evidence 'server.log'
$ManifestFile = Join-Path $Evidence 'manifest.json'
$ResultFile = Join-Path $Evidence 'result.json'

$python = 'D:\AI\runtimes\strata-flashnext31\control-prep\python\python.exe'
$server = 'D:\AI\runtimes\strata-flashnext31\control-prep\serve\server.py'

"run manifest: mode=$Mode port=$Port profile=$Src engine=$Src" | Tee-Object $ManifestFile -Append
"start: $(Get-Date -Format o)" | Tee-Object $ManifestFile -Append

$listener = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
if ($listener) { throw "port $Port already listening (PID $($listener.OwningProcess))" }

$psi = New-Object System.Diagnostics.ProcessStartInfo
$psi.FileName = $python
$psi.Arguments = @('-u', $server, '--engine', 'strata', '--config', $Src, '--host', '127.0.0.1', '--port', $Port.ToString(), '--no-api-key') -join ' '
$psi.WorkingDirectory = 'D:\AI\projects\Strata'
$psi.RedirectStandardOutput = $true
$psi.RedirectStandardError = $true
$psi.UseShellExecute = $false
$p = [System.Diagnostics.Process]::Start($psi)
$p.EnableRaisingEvents = $true
Start-Sleep -Seconds 5
"engine PID $($p.Id) started" | Tee-Object $ManifestFile -Append

$ready = $false
$deadline = (Get-Date).AddSeconds($LoadTimeoutSec)
while ((Get-Date) -lt $deadline) {
  try {
    $null = Invoke-RestMethod -Uri "http://127.0.0.1:$Port/v1/models" -Method Get -TimeoutSec 10 -ErrorAction Stop
    $ready = $true
    break
  } catch { Start-Sleep -Seconds 10 }
}
if (-not $ready) {
  "LOAD TIMEOUT after ${LoadTimeoutSec}s" | Tee-Object $ResultFile -Append
  Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue
  exit 2
}
"ready: $(Get-Date -Format o)" | Tee-Object $ManifestFile -Append

$ok = $false
$text = ''
try {
  $body = @{ model = $ModelName; messages = @(@{ role = 'user'; content = 'Reply with one word: what is 2+2?' }); max_tokens = 8; temperature = 0; top_p = 1; seed = 0 } | ConvertTo-Json -Depth 6
  $resp = Invoke-RestMethod -Uri "http://127.0.0.1:$Port/v1/chat/completions" -Method Post -Body $body -ContentType 'application/json' -TimeoutSec 180
  $text = $resp.choices[0].message.content
  $ok = [bool]$text
} catch {
  "completion_error: $($_.Exception.Message)" | Tee-Object $ResultFile -Append
}
"completion_ok=$ok" | Tee-Object $ResultFile -Append
"text=$text" | Tee-Object $ResultFile -Append

Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue
"end: $(Get-Date -Format o)" | Tee-Object $ManifestFile -Append
Copy-Item $Src -Destination (Join-Path $Evidence 'profile.json') -Force
$profJson = Get-Content $Src -Raw | ConvertFrom-Json
$engLog = $profJson.log
if ($engLog -and (Test-Path $engLog)) { Copy-Item $engLog -Destination (Join-Path $Evidence 'engine-profile.log') -Force }
if (Test-Path $LogFile) { Copy-Item $LogFile -Destination (Join-Path $Evidence 'server.raw.log') -Force }
$summary = [pscustomobject]@{ mode=$Mode; port=$Port; profile=$Src; engine_pid=$p.Id; ready=$ready; completion_ok=$ok; load_timeout_s=$LoadTimeoutSec }
$summary | ConvertTo-Json | Set-Content $ResultFile -Encoding utf8
exit $(if ($ok) { 0 } else { 3 })