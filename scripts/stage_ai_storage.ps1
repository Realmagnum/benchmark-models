param([switch]$Apply)
$ErrorActionPreference = 'Stop'
$ai = 'D:\AI'
$mappings = @(
    @('D:\LMStudio\models', 'models\hf'),
    @('D:\!Projects\models', 'models\project-models'),
    @('D:\!Projects\llama-swap\models', 'models\llama-swap'),
    @('D:\AI\projects\mirai-s-ada\models', 'models\mirai-s'),
    @('D:\AI\runtimes\saluki-runtime\models', 'models\saluki'),
    @('D:\AI\projects\Strata-data\models', 'models\strata'),
    @('D:\AI\projects\Strata-data\packs', 'models\strata-packs'),
    @('D:\!Projects\Strata-QNS-data', 'models\strata-qns'),
    @('D:\AI\projects\Strata-data\mtp', 'models\strata-mtp'),
    @('D:\AI\projects\Strata\engine', 'runtimes\strata\engine'),
    @('D:\AI\projects\VibeASR.cpp\models', 'models\vibeasr'),
    @('D:\!Projects\llama-swap\experiments\bonsai2-20261020', 'models\bonsai-experimental'),
    @('D:\AI\projects\GPT-SoVITS-v3lora-20250228\GPT_SoVITS\pretrained_models', 'models\audio\gpt-sovits\pretrained_models'),
    @('D:\AI\projects\GPT-SoVITS-v3lora-20250228\SoVITS_weights_v3', 'models\audio\gpt-sovits\finetuned\SoVITS_weights_v3'),
    @('D:\AI\projects\GPT-SoVITS-v3lora-20250228\tools\asr\models', 'models\audio\gpt-sovits\asr'),
    @('D:\AI\projects\GPT-SoVITS-v3lora-20250228\tools\uvr5\uvr5_weights', 'models\audio\gpt-sovits\uvr5'),
    @('D:\AI\projects\GPT-SoVITS-v3lora-20250228\logs\geminiv3\SoVITS_weights_v3', 'models\audio\gpt-sovits\finetuned\geminiv3-checkpoints'),
    @('D:\AI\projects\CosyVoice\pretrained_models', 'models\audio\cosyvoice\pretrained_models'),
    @('D:\AI\runtimes\ComfyUI_windows_portable\ComfyUI\models', 'models\image\comfyui'),
    @('D:\AI\runtimes\VoxCPM2_portable\models', 'models\audio\voxcpm2'),
    @('D:\AI\runtimes\chatterbox-venv\ruaccent_model', 'models\audio\chatterbox\ruaccent_model'),
    @('D:\AI\projects\VibeVoice\demo\voices\streaming_model', 'models\audio\vibevoice-demo-voices'),
    @('D:\hf-cache', 'models\hf-cache'),
    @('D:\!Projects\llama-swap\runtimes\llama-b11815-cuda12.4', 'runtimes\llama-swap\llama-b11815-cuda12.4'),
    @('D:\AI\projects\mirai-s-ada\bin', 'runtimes\mirai-s'),
    @('D:\!Projects\benchmark-models\runtime-mainline\build-cu12\bin\Release', 'runtimes\benchmark-models\runtime-mainline\build-cu12\bin\Release'),
    @('D:\!Projects\benchmark-models\runtime-mainline\build-cu12-dflash2\bin\Release', 'runtimes\benchmark-models\runtime-mainline\build-cu12-dflash2\bin\Release'),
    @('D:\!Projects\benchmark-models\runtime-mainline\build-cu128-dflash2\bin\Release', 'runtimes\benchmark-models\runtime-mainline\build-cu128-dflash2\bin\Release'),
    @('D:\!Projects\benchmark-models\runtime-mainline\build-cu128-dflash2-v2\bin\Release', 'runtimes\benchmark-models\runtime-mainline\build-cu128-dflash2-v2\bin\Release'),
    @('D:\!Projects\benchmark-models\runtime-mirai\build-cu12\bin\Release', 'runtimes\benchmark-models\runtime-mirai\build-cu12\bin\Release'),
    @('D:\!Projects\benchmark-models\runtime-ik\build-cu12\bin\Release', 'runtimes\benchmark-models\runtime-ik\build-cu12\bin\Release'),
    @('D:\!Projects\benchmark-models\runtime-ik-fresh\build-cu12\bin\Release', 'runtimes\benchmark-models\runtime-ik-fresh\build-cu12\bin\Release'),
    @('D:\!Projects\benchmark-models\runtime-tq3\build-cu12\bin\Release', 'runtimes\benchmark-models\runtime-tq3\build-cu12\bin\Release'),
    @('D:\!Projects\benchmark-models\runtime-tq3\atomic-prebuilt-windows-cuda-hf-402c91005e37', 'runtimes\benchmark-models\runtime-tq3\atomic-prebuilt-windows-cuda-hf-402c91005e37'),
    @('D:\!Projects\benchmark-models\runtime-prism-b10709-cuda', 'runtimes\benchmark-models\runtime-prism-b10709-cuda'),
    @('D:\!Projects\benchmark-models\src-llama\llama.cpp\build-cu12\bin', 'runtimes\benchmark-models\src-llama\build-cu12\bin'),
    @('D:\!Projects\benchmark-models\src-llama\llama.cpp\build-cu12-e1\bin', 'runtimes\benchmark-models\src-llama\build-cu12-e1\bin'),
    @('D:\!Projects\benchmark-models\downloads\dflash2-convert-venv', 'runtimes\benchmark-models\dflash2-convert-venv'),
    @('D:\!Projects\llama-swap\experiments\bonsai2-20261020\runtime\bin', 'runtimes\llama-swap-experiments\bonsai2-20261020\bin'),
    @('D:\!Projects\llama-swap\experiments\bonsai2-dual-20261020\runtime\bin', 'runtimes\llama-swap-experiments\bonsai2-dual-20261020\bin'),
    @('D:\AI\projects\Strata\build', 'runtimes\strata\build'),
    @('D:\AI\projects\Strata-QNS\build-win-pinned', 'runtimes\strata-qns\build-win-pinned'),
    @('D:\AI\runtimes\saluki-runtime\ninfer', 'runtimes\saluki\ninfer'),
    @('D:\llama.cpp', 'runtimes\legacy-llama'),
    @('D:\llama.cpp.new', 'runtimes\legacy-llama-new')
)
$records = [System.Collections.Generic.List[object]]::new()
foreach ($mapping in $mappings) {
    $source = $mapping[0]
    if (-not (Test-Path -LiteralPath $source)) { continue }
    $destination = [IO.Path]::GetFullPath((Join-Path $ai $mapping[1]))
    if (-not $destination.StartsWith('D:\AI\', [StringComparison]::OrdinalIgnoreCase)) { throw 'Destination outside AI root' }
    foreach ($file in Get-ChildItem -LiteralPath $source -Recurse -File -Force) {
        if ($source -eq 'D:\!Projects\llama-swap\experiments\bonsai2-20261020' -and ($file.DirectoryName -ne $source -or ($file.Extension -ne '.gguf' -and $file.Name -notlike '*.gguf.source.json'))) { continue }
        if ($file.FullName -match '\\\.cache\\|\.incomplete$|\.lock$') { continue }
        $stream = [System.IO.File]::OpenRead($file.FullName)
        try { $fileBytes = $stream.Length } finally { $stream.Dispose() }
        $target = Join-Path $destination $file.FullName.Substring($source.Length + 1)
        if ($Apply) {
            [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($target)) | Out-Null
            if (-not (Test-Path -LiteralPath $target)) { New-Item -ItemType HardLink -Path $target -Target $file.FullName | Out-Null }
            if (-not [IO.File]::Exists($target)) { throw "Target missing: $target" }
            $identity = @(& fsutil file queryfileid $file.FullName 2>&1) -join ''
            $targetIdentity = @(& fsutil file queryfileid $target 2>&1) -join ''
            if ($identity -notmatch '0x[0-9a-fA-F]+' ) { throw "No file ID: $($file.FullName)" }
            $sourceID = $Matches[0]
            if ($targetIdentity -notmatch '0x[0-9a-fA-F]+' -or $Matches[0] -ne $sourceID) { throw "File identity mismatch: $target" }
        } else { $sourceID = 'pending' }
        $records.Add([pscustomobject][ordered]@{ source=$file.FullName; path=$target; bytes=$fileBytes; file_id=$sourceID; integrity= $(if($Apply){'same-ntfs-file-id'}else{'pending'}); sha256='pending'; status='staged-not-activated' })
    }
}
if ($Apply) {
    [IO.Directory]::CreateDirectory('D:\AI\manifests') | Out-Null
    # Machine-generated inventory is intentionally stored outside the repository.
    $records | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath 'D:\AI\manifests\storage-migration-inventory.json' -Encoding utf8
    $catalog = [ordered]@{ schema=1; roots=@{ai='D:\AI'; models='D:\AI\models'; runtimes='D:\AI\runtimes'; evidence='D:\AI\evidence'}; migration_status='staged-not-activated'; artifacts=@($records | ForEach-Object {
        $kind = if($_.path -like 'D:\AI\runtimes\*'){ 'runtime' } elseif($_.path -match 'mmproj'){ 'projector' } elseif($_.path -match 'refusal|control.vector'){ 'control-vector' } elseif($_.path -match 'DFlash|DSpark'){ 'draft' } elseif($_.path -match '\.(gguf|ninfer|safetensors|bin)$'){ 'model' } else { 'companion' }
        [ordered]@{id=([BitConverter]::ToString([Security.Cryptography.SHA256]::Create().ComputeHash([Text.Encoding]::UTF8.GetBytes($_.path))).Replace('-','').Substring(0,16).ToLower()); kind=$kind; path=$_.path.Substring(6); source_path=$_.source; bytes=$_.bytes; file_id=$_.file_id; sha256=$_.sha256; integrity=$_.integrity; status=$_.status; source=@{repository='pending';revision='pending'}; consumers=@(); dependencies=@(); evidence=@()}
    }) }
    # JSON is a YAML 1.2 subset; avoids a new runtime dependency for the registry.
    $catalogPath = Join-Path $PSScriptRoot '..\catalog_models.yaml'
    if (-not (Test-Path -LiteralPath $catalogPath)) {
        $catalog | ConvertTo-Json -Depth 12 | Set-Content -LiteralPath $catalogPath -Encoding utf8
    } else {
        $catalog | ConvertTo-Json -Depth 12 | Set-Content -LiteralPath 'D:\AI\manifests\catalog-staging-candidate.json' -Encoding utf8
    }
}
[pscustomobject]@{ apply=[bool]$Apply; files=$records.Count; logical_gib=[math]::Round((($records | Measure-Object bytes -Sum).Sum / 1GB),2); inventory='D:\AI\manifests\storage-migration-inventory.json' } | ConvertTo-Json
