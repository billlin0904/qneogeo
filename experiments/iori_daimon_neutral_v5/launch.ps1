$ErrorActionPreference='Stop'
$prev=$env:PYTHONPATH
$v=(Resolve-Path "$PSScriptRoot/../daimon_meter_cross/ppo10_v1/v1_5").Path
$d='F:/Source/KOF98-Vision-Lab/training/daimon/neutral_nash'
$u="$HOME/.codex/visualizations/2026/09/06/01a07860-680d-7903-8eb1-a74dfb1cd293/daimon_wake_cpu/mid_oki/clark_cross/aes_run"
try {
    $env:PYTHONPATH="$v/v21;$v/v20;$v/v19;$v/v18;$v/v17;$v/../terminal_v1;$v/../explore;$u;$v/../..;$d;$d/../neutral_ab;$d/../neutral_v2"
    $env:OMP_NUM_THREADS='1'
    $env:OPENBLAS_NUM_THREADS='1'
    $env:MKL_NUM_THREADS='1'
    & "$HOME/anaconda3/envs/KofAI/python.exe" -X utf8 -B -u "$PSScriptRoot/live5.py" @args
    if ($LASTEXITCODE) {throw "exit $LASTEXITCODE"}
} finally { $env:PYTHONPATH=$prev }
