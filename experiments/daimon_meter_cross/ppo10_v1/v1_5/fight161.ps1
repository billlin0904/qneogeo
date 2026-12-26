$ErrorActionPreference='Stop'
$d='F:/Source/KOF98-Vision-Lab/training/daimon/neutral_nash'
$u='C:/Users/User/.codex/visualizations/2026/09/06/01a07860-680d-7903-8eb1-a74dfb1cd293/daimon_wake_cpu/mid_oki/clark_cross/aes_run'
$m=Split-Path (Split-Path $PSScriptRoot)
$env:PYTHONPATH="$PSScriptRoot/v16_1;$PSScriptRoot/../terminal_v1;$PSScriptRoot/../explore;$u;$m;$d;$d/../neutral_ab;$d/../neutral_v2"
$env:OMP_NUM_THREADS='1'
$env:OPENBLAS_NUM_THREADS='1'
$env:MKL_NUM_THREADS='1'
$script=$args[0]
$rest=@($args | Select-Object -Skip 1)
Push-Location $d
& "$HOME/anaconda3/envs/KofAI/python.exe" -B -u "$PSScriptRoot/v16_1/$script" @rest
$status=$LASTEXITCODE
Pop-Location
if ($status) {throw "exit $status"}
 





