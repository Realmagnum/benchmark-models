param(
    [Parameter(Mandatory)][string]$BuildDir,
    [string]$Targets = "strata",
    [string]$BuildTests = "ON",
    [string]$Preset = ""
)
$ErrorActionPreference = "Stop"
$env:TEMP = "F:\tundra-work\tmp"
$env:TMP = "F:\tundra-work\tmp"
$env:CUDAToolkit_ROOT = "C:/Program Files/NVIDIA GPU Computing Toolkit/CUDA/v12.8"
$vcvars = "C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat"
$cmdLine = "`"$vcvars`" >nul && set"
$envLines = cmd /c $cmdLine
foreach ($line in $envLines) {
    if ($line -match "^([^=]+)=(.*)$") {
        [System.Environment]::SetEnvironmentVariable($matches[1], $matches[2], "Process")
    }
}
$env:TEMP = "F:\tundra-work\tmp"
$env:TMP = "F:\tundra-work\tmp"
$env:CUDAToolkit_ROOT = "C:/Program Files/NVIDIA GPU Computing Toolkit/CUDA/v12.8"

Push-Location "D:\!Projects\Tundra"
try {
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
