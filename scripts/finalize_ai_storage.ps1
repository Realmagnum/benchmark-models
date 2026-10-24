param([switch]$Apply)
$ErrorActionPreference = 'Stop'
$ai = 'D:\AI'
$inventoryPath = 'D:\AI\manifests\storage-migration-inventory.json'
$inventory = Get-Content -LiteralPath $inventoryPath -Raw | ConvertFrom-Json
$sourceSet = [System.Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
foreach ($item in $inventory) { [void]$sourceSet.Add([IO.Path]::GetFullPath($item.source)) }
$mappings = @(
    @('D:\LMStudio\models', 'D:\AI\models\hf'),
    @('D:\!Projects\models', 'D:\AI\models\project-models'),
    @('D:\!Projects\llama-swap\models', 'D:\AI\models\llama-swap'),
    @('D:\AI\projects\mirai-s-ada\models', 'D:\AI\models\mirai-s'),
    @('D:\AI\runtimes\saluki-runtime\models', 'D:\AI\models\saluki'),
    @('D:\AI\projects\Strata-data\models', 'D:\AI\models\strata'),
    @('D:\AI\projects\Strata-data\packs', 'D:\AI\models\strata-packs'),
    @('D:\AI\projects\Strata-data\mtp', 'D:\AI\models\strata-mtp'),
    @('D:\!Projects\Strata-QNS-data', 'D:\AI\models\strata-qns'),
    @('D:\AI\projects\VibeASR.cpp\models', 'D:\AI\models\vibeasr'),
    @('D:\AI\projects\GPT-SoVITS-v3lora-20250228\GPT_SoVITS\pretrained_models', 'D:\AI\models\audio\gpt-sovits\pretrained_models'),
    @('D:\AI\projects\GPT-SoVITS-v3lora-20250228\SoVITS_weights_v3', 'D:\AI\models\audio\gpt-sovits\finetuned\SoVITS_weights_v3'),
    @('D:\AI\projects\GPT-SoVITS-v3lora-20250228\tools\asr\models', 'D:\AI\models\audio\gpt-sovits\asr'),
    @('D:\AI\projects\GPT-SoVITS-v3lora-20250228\tools\uvr5\uvr5_weights', 'D:\AI\models\audio\gpt-sovits\uvr5'),
    @('D:\AI\projects\GPT-SoVITS-v3lora-20250228\logs\geminiv3\SoVITS_weights_v3', 'D:\AI\models\audio\gpt-sovits\finetuned\geminiv3-checkpoints'),
    @('D:\AI\projects\CosyVoice\pretrained_models', 'D:\AI\models\audio\cosyvoice\pretrained_models'),
    @('D:\AI\runtimes\ComfyUI_windows_portable\ComfyUI\models', 'D:\AI\models\image\comfyui'),
    @('D:\AI\runtimes\VoxCPM2_portable\models', 'D:\AI\models\audio\voxcpm2'),
    @('D:\AI\runtimes\chatterbox-venv\ruaccent_model', 'D:\AI\models\audio\chatterbox\ruaccent_model'),
    @('D:\AI\projects\VibeVoice\demo\voices\streaming_model', 'D:\AI\models\audio\vibevoice-demo-voices'),
    @('D:\hf-cache', 'D:\AI\models\hf-cache'),
    @('D:\!Projects\llama-swap\runtimes\llama-b11815-cuda12.4', 'D:\AI\runtimes\llama-swap\llama-b11815-cuda12.4'),
    @('D:\AI\projects\mirai-s-ada\bin', 'D:\AI\runtimes\mirai-s'),
    @('D:\!Projects\benchmark-models\runtime-prism-b10709-cuda', 'D:\AI\runtimes\benchmark-models\runtime-prism-b10709-cuda'),
    @('D:\!Projects\benchmark-models\runtime-mainline\build-cu12\bin\Release', 'D:\AI\runtimes\benchmark-models\runtime-mainline\build-cu12\bin\Release'),
    @('D:\!Projects\benchmark-models\runtime-mainline\build-cu128-dflash2-v2\bin\Release', 'D:\AI\runtimes\benchmark-models\runtime-mainline\build-cu128-dflash2-v2\bin\Release'),
    @('D:\!Projects\benchmark-models\runtime-mirai\build-cu12\bin\Release', 'D:\AI\runtimes\benchmark-models\runtime-mirai\build-cu12\bin\Release'),
    @('D:\!Projects\benchmark-models\runtime-ik\build-cu12\bin\Release', 'D:\AI\runtimes\benchmark-models\runtime-ik\build-cu12\bin\Release'),
    @('D:\!Projects\benchmark-models\runtime-ik-fresh\build-cu12\bin\Release', 'D:\AI\runtimes\benchmark-models\runtime-ik-fresh\build-cu12\bin\Release'),
    @('D:\!Projects\benchmark-models\runtime-tq3\build-cu12\bin\Release', 'D:\AI\runtimes\benchmark-models\runtime-tq3\build-cu12\bin\Release'),
    @('D:\!Projects\benchmark-models\runtime-tq3\atomic-prebuilt-windows-cuda-hf-402c91005e37', 'D:\AI\runtimes\benchmark-models\runtime-tq3\atomic-prebuilt-windows-cuda-hf-402c91005e37'),
    @('D:\!Projects\benchmark-models\src-llama\llama.cpp\build-cu12\bin', 'D:\AI\runtimes\benchmark-models\src-llama\build-cu12\bin'),
    @('D:\!Projects\benchmark-models\src-llama\llama.cpp\build-cu12-e1\bin', 'D:\AI\runtimes\benchmark-models\src-llama\build-cu12-e1\bin'),
    @('D:\!Projects\benchmark-models\downloads\dflash2-convert-venv', 'D:\AI\runtimes\benchmark-models\dflash2-convert-venv'),
    @('D:\!Projects\llama-swap\experiments\bonsai2-20261020\runtime\bin', 'D:\AI\runtimes\llama-swap-experiments\bonsai2-20261020\bin'),
    @('D:\!Projects\llama-swap\experiments\bonsai2-dual-20261020\runtime\bin', 'D:\AI\runtimes\llama-swap-experiments\bonsai2-dual-20261020\bin'),
    @('D:\AI\projects\Strata\build', 'D:\AI\runtimes\strata\build'),
    @('D:\AI\projects\Strata\engine', 'D:\AI\runtimes\strata\engine'),
    @('D:\AI\projects\Strata-QNS\build-win-pinned', 'D:\AI\runtimes\strata-qns\build-win-pinned'),
    @('D:\AI\runtimes\saluki-runtime\ninfer', 'D:\AI\runtimes\saluki\ninfer'),
    @('D:\llama.cpp', 'D:\AI\runtimes\legacy-llama'),
    @('D:\llama.cpp.new', 'D:\AI\runtimes\legacy-llama-new')
)
$report = [System.Collections.Generic.List[object]]::new()
foreach ($pair in $mappings) {
    $source = [IO.Path]::GetFullPath($pair[0])
    $target = [IO.Path]::GetFullPath($pair[1])
    if (-not $source.StartsWith('D:\', [StringComparison]::OrdinalIgnoreCase) -or
        -not $target.StartsWith('D:\AI\', [StringComparison]::OrdinalIgnoreCase)) { throw "Unsafe mapping: $source -> $target" }
    if (-not (Test-Path -LiteralPath $source)) { continue }
    $sourceItem = Get-Item -LiteralPath $source -Force
    if ($sourceItem.LinkType -eq 'Junction' -or $sourceItem.LinkType -eq 'SymbolicLink') {
        $report.Add([pscustomobject]@{source=$source;target=$target;status='already-linked';files=0;untracked=0})
        continue
    }
    if (-not (Test-Path -LiteralPath $target -PathType Container)) { throw "Canonical target missing: $target" }
    $files = @(Get-ChildItem -LiteralPath $source -Recurse -File -Force -ErrorAction Stop)
    $untracked = @($files | Where-Object { -not $sourceSet.Contains([IO.Path]::GetFullPath($_.FullName)) })
    $unexpected = @($untracked | Where-Object { $_.FullName -notmatch '\\.cache\\' -and $_.Name -notlike '*.incomplete' -and $_.Extension -ne '.lock' })
    if ($unexpected.Count -gt 0) {
        $report.Add([pscustomobject]@{source=$source;target=$target;status='preserved-unclassified-files';files=$files.Count;untracked=$untracked.Count;blocking=$unexpected.Count})
        continue
    }
    if ($files.Count -eq 0) { continue }
    if (-not $Apply) {
        $report.Add([pscustomobject]@{source=$source;target=$target;status='ready';files=$files.Count;untracked=0})
        continue
    }
    $backupRoot = 'D:\AI\staging\legacy-paths'
    [IO.Directory]::CreateDirectory($backupRoot) | Out-Null
    $tag = [BitConverter]::ToString([Security.Cryptography.SHA256]::Create().ComputeHash([Text.Encoding]::UTF8.GetBytes($source))).Replace('-','').Substring(0,12).ToLower()
    $backup = Join-Path $backupRoot $tag
    if (Test-Path -LiteralPath $backup) { throw "Backup path already exists: $backup" }
    Move-Item -LiteralPath $source -Destination $backup
    try {
        New-Item -ItemType Junction -Path $source -Target $target | Out-Null
        $resolved = (Get-Item -LiteralPath $source -Force).Target
        if (-not (Test-Path -LiteralPath $target)) { throw "Junction target missing: $source" }
        $postFiles = @(Get-ChildItem -LiteralPath $source -Recurse -File -Force -ErrorAction Stop)
        if ($untracked.Count -gt 0) {
            foreach ($extra in $untracked) {
                $relative = $extra.FullName.Substring($source.Length + 1)
                $preserved = Join-Path $target $relative
                [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($preserved)) | Out-Null
                $backupFile = Join-Path $backup $relative
                if (Test-Path -LiteralPath $preserved) {
                    $sourceId = @(& fsutil file queryfileid $backupFile 2>&1) -join ''
                    $targetId = @(& fsutil file queryfileid $preserved 2>&1) -join ''
                    if ($sourceId -notmatch '0x[0-9a-fA-F]+') { throw "No transient source file ID: $backupFile" }
                    $sourceHex = $Matches[0]
                    if ($targetId -notmatch '0x[0-9a-fA-F]+') { throw "No transient target file ID: $preserved" }
                    $targetHex = $Matches[0]
                    if ($targetHex -ne $sourceHex) { throw "Transient target collision: $preserved" }
                    Remove-Item -LiteralPath $backupFile -Force
                } else {
                    Move-Item -LiteralPath $backupFile -Destination $preserved
                }
            }
        }
        $postFiles = @(Get-ChildItem -LiteralPath $source -Recurse -File -Force -ErrorAction Stop)
        if ($postFiles.Count -ne $files.Count) { throw "Junction file count mismatch: $source" }
        Remove-Item -LiteralPath $backup -Recurse -Force
        $report.Add([pscustomobject]@{source=$source;target=$target;status='junction-created-source-links-removed';files=$files.Count;untracked=$untracked.Count;resolved=$resolved})
    } catch {
        if (Test-Path -LiteralPath $source) { Remove-Item -LiteralPath $source -Force }
        Move-Item -LiteralPath $backup -Destination $source
        throw
    }
}
$reportPath = 'D:\AI\manifests\storage-finalization-report.json'
$report | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $reportPath -Encoding utf8
$report | Select-Object source,target,status,files,untracked | Format-Table -AutoSize
Write-Output "report=$reportPath"
