# Mirai-S 27B on :11200, 262K ctx, High-Performance Hybrid (MTP D4 + NGram M32).
# Benchmarked 2026-10-12: 530 t/s prefill on 102K, 70-80 t/s on code refactor, ~45 t/s on reasoning.
$Root = 'D:\AI\projects\mirai-s-ada'
$Bin  = Join-Path $Root 'bin'
$Log  = Join-Path $Root 'logs\mirai_11200.log'
$Err  = Join-Path $Root 'logs\mirai_11200.stderr'

$env:GGML_CUDA_BATCH_INVARIANT      = '1'
$env:GGML_CUDA_SHARED_POOL          = '1'
$env:LLAMA_MTP_DRAFT_UBATCH         = '256'
$env:GGML_MIRAI_PREFILL_PLANES      = 'ffn'
$env:GGML_MIRAI_LEVELS_MIB          = '128'
$env:LLAMA_ARG_CHAT_TEMPLATE_KWARGS = '{"reasoning_effort":"medium"}'

[string[]]$A = @(
  '-m', "$Root\models\Qwen3.8-27B-S-mirai.gguf",
  '--chat-template-file', "$Root\templates\bonsai-template.jinja", '--jinja',
  '-c', '262144', '-np', '1', '-ngl', '99', '-fa', 'on',
  '-ctk', 'q4_0', '-ctv', 'q4_0',
  '-b', '2048', '-ub', '1024', '--kq-mask-packed',
  '-ctkd', 'q4_0', '-ctvd', 'q4_0',
  '--spec-type', 'draft-mtp,ngram-simple',
  '--spec-draft-n-max', '4',
  '--spec-draft-n-max-tail', '2',
  '--spec-draft-window', '16384',
  '--spec-ngram-simple-size-n', '4',
  '--spec-ngram-simple-size-m', '32',
  '--backend-sampling',
  '--reasoning-budget', '20480', '--reasoning-budget-message', 'Now produce the complete answer.',
  '--reasoning-effort-allow', 'low,medium,high', '--reasoning-effort-fallback', 'medium',
  '--reasoning-max-tokens-floor', '24576',
  '-n', '24576',
  '--control-vector-scaled', "models/Qwen3.8-27B-S-mirai-refusal-direction.gguf:1.0", '--cvec-mode', 'project',
  '--temp', '1.0', '--top-p', '0.95', '--top-k', '20',
  '--prio', '2', '--poll', '100',
  '--host', '0.0.0.0', '--port', '11200', '--alias', 'Mirai-S-27B',
  '--metrics', '--slots',
  '--log-file', $Log
)

if ($env:MIRAI_EXTRA) { $A += ($env:MIRAI_EXTRA -split ' ' | ? { $_ }) }

$StopFlag = Join-Path $Root 'logs\product.stop'
Remove-Item $StopFlag -EA SilentlyContinue
$Restarts = 0

while ($true) {
  $t0 = Get-Date
  Add-Content $Err ("=== {0:yyyy-MM-dd HH:mm:ss} start" -f $t0)
  $Q = $A | % { if ($_ -match '[\s"]') { '"' + ($_ -replace '"','\"') + '"' } else { $_ } }
  $p = Start-Process -FilePath "$Bin\llama-server.exe" -ArgumentList ($Q -join ' ') -WorkingDirectory $Root -NoNewWindow -PassThru -RedirectStandardError "$Err.cur"
  $null = $p.Handle
  $p.WaitForExit()
  if (Test-Path "$Err.cur") { Get-Content "$Err.cur" -Tail 40 | Add-Content $Err }
  if (Test-Path $StopFlag) { Remove-Item $StopFlag -EA SilentlyContinue; break }
  if (((Get-Date) - $t0).TotalSeconds -gt 600) { $Restarts = 0 }
  $Restarts++
  Add-Content $Err ("exit {0} after {1:N0}s, restart {2}/3" -f $p.ExitCode, ((Get-Date)-$t0).TotalSeconds, $Restarts)
  if ($Restarts -gt 3) { break }
  Start-Sleep 5
}
