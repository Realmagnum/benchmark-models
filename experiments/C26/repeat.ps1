$ErrorActionPreference='Stop'
$python='C:\Users\realmagnum\AppData\Local\Programs\Python\Python312\python.exe'
$probe=Join-Path $PSScriptRoot 'probe.py'
for ($i=0;$i -lt 3;$i++) {
    $modes=if ($i % 2 -eq 0) {@('nospec','mtp2')} else {@('mtp2','nospec')}
    foreach ($mode in $modes) {
        foreach ($depth in @('short','long')) {
            $lines=if ($depth -eq 'long') {3500} else {50}
            & $python $probe "sage-a1.5-llama.cpp*$mode-1slot-apex-miniplus*32k" "repeat-$mode-$depth-$i" --lines $lines --tokens 512
            if ($LASTEXITCODE -ne 0) {throw 'Probe process failed'}
        }
    }
}
