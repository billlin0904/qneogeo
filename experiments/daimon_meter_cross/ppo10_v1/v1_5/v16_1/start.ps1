$ErrorActionPreference='Stop'
$d='F:/Source/KOF98-Vision-Lab/training/daimon/neutral_nash'
$u='C:/Users/User/.codex/visualizations/2026/09/06/01a07860-680d-7903-8eb1-a74dfb1cd293/daimon_wake_cpu/mid_oki/clark_cross/aes_run'
$m=Split-Path (Split-Path (Split-Path $PSScriptRoot))
$prev=$env:PYTHONPATH
Push-Location $d
try {
    $env:PYTHONPATH="$PSScriptRoot;$PSScriptRoot/../../terminal_v1;$PSScriptRoot/../../explore;$u;$m;$d;$d/../neutral_ab;$d/../neutral_v2"
    & "$HOME/anaconda3/envs/KofAI/python.exe" -B "$PSScriptRoot/arcade.py"
} finally {
    $env:PYTHONPATH=$prev
    Pop-Location
}



