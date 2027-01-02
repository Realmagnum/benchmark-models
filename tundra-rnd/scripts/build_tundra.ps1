param(
    [string]$BuildDir,
    [string]$Targets = "strata",
    [string]$BuildTests = "ON",
    [string]$Preset = "",
    [string]$SourceDir = "D:\!Projects\Tundra",
    [switch]$TestWindows,
    [switch]$TestDispatch
)
$ErrorActionPreference = "Stop"
if (-not $TestWindows -and -not $TestDispatch -and -not $BuildDir) { throw 'Specify -BuildDir or a test mode' }
if ($TestWindows -and $TestDispatch) { throw 'Choose one test mode' }
$scratch = if ($BuildDir -like 'C:\tundra-work\*') { 'C:\tundra-work\tmp' } else { 'F:\tundra-work\tmp' }
New-Item -ItemType Directory -Force -Path $scratch | Out-Null
$env:TEMP = $env:TMP = $scratch
$env:CUDAToolkit_ROOT = "C:/Program Files/NVIDIA GPU Computing Toolkit/CUDA/v12.8"
$vcvars = "C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat"
$cmdLine = "`"$vcvars`" >nul && set"
$envLines = cmd /c $cmdLine
foreach ($line in $envLines) {
    if ($line -match "^([^=]+)=(.*)$") {
        [System.Environment]::SetEnvironmentVariable($matches[1], $matches[2], "Process")
    }
}
$env:TEMP = $env:TMP = $scratch
$env:CUDAToolkit_ROOT = "C:/Program Files/NVIDIA GPU Computing Toolkit/CUDA/v12.8"

Push-Location -LiteralPath $SourceDir
try {
    if ($TestDispatch) {
        python -B "$PSScriptRoot/dispatch.py" $SourceDir
        if ($LASTEXITCODE -ne 0) { throw 'Host dispatch validation failed' }
        return
    }
    if ($TestWindows) {
        # F: is exFAT on the lab machine. FROST fixtures need NTFS hard links.
        $env:TEMP = $env:TMP = 'D:\AI\evidence\benchmark-models\tundra-rnd\tmp'
        New-Item -ItemType Directory -Force -Path $env:TEMP | Out-Null
        $env:CUDA_PATH = $env:CUDAToolkit_ROOT
        $env:CUDACXX = "$env:CUDA_PATH/bin/nvcc.exe"
        $env:PATH = "C:\Program Files\Git\bin;$env:CUDA_PATH/bin;$env:PATH"
        $env:PYTHONDONTWRITEBYTECODE = '1'
        $env:GIT_CONFIG_COUNT = '1'
        $env:GIT_CONFIG_KEY_0 = 'safe.directory'
        $env:GIT_CONFIG_VALUE_0 = (Get-Location).Path.Replace('\', '/')
        python -B -m pytest -q -p no:cacheprovider tools/ampere_gate downstream
        if ($LASTEXITCODE -ne 0) { throw 'Windows validation failed' }
        return
    }
    if ($Preset) {
        cmake --preset $Preset -S engine -B $BuildDir -DCMAKE_CUDA_COMPILER="C:/Program Files/NVIDIA GPU Computing Toolkit/CUDA/v12.8/bin/nvcc.exe"
        if ($LASTEXITCODE -ne 0) { throw "cmake preset configure failed" }
    } else {
        cmake -S engine -B $BuildDir -G Ninja `
            -DCMAKE_BUILD_TYPE=Release `
            -DSTRATA_ENABLE_CUDA=ON `
            -DSTRATA_NATIVE_EXPERTS=ON `
            -DSTRATA_GEOMETRY=q4_lite `
            -DCMAKE_CUDA_ARCHITECTURES="89-real" `
            -DSTRATA_WINDOW_MAX_T=16 `
            -DSTRATA_PORTABLE=OFF `
            -DSTRATA_Q6K_EXPERTS=ON `
            -DSTRATA_BUILD_TESTS=$BuildTests `
            -DCMAKE_CUDA_COMPILER="C:/Program Files/NVIDIA GPU Computing Toolkit/CUDA/v12.8/bin/nvcc.exe"
        if ($LASTEXITCODE -ne 0) { throw "cmake configure failed" }
    }
    $tList = $Targets -split ","
    cmake --build $BuildDir --target @tList -j 6
    if ($LASTEXITCODE -ne 0) { throw "cmake build $Targets failed" }
} finally {
    Pop-Location
}
