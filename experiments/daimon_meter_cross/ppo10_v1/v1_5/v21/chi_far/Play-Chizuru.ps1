# Re-run only the visible human-viewable matchup. Never re-train or rewrite the payoff table.
$ErrorActionPreference='Stop'
$root=Split-Path $PSScriptRoot -Parent
$show=Join-Path $root 'show'
$log=Join-Path $root ('logs/far-match-'+(Get-Date -Format 'yyyyMMdd-HHmmss-fff')+'.log')
$before=@(Get-ChildItem -LiteralPath $show -Directory -Filter 'far21-*' |Select-Object -ExpandProperty Name)
& (Join-Path $root 'run.ps1') chi_far/film.py *> $log
$after=@(Get-ChildItem -LiteralPath $show -Directory -Filter 'far21-*' |Where-Object { $_.Name -notin $before })
if ($after.Count -ne 1) {throw "Cannot isolate the new recording. See $log"}
$film=$after[0]
$record=Join-Path $film.FullName 'results.json'
if (-not (Test-Path -LiteralPath $record) -or @(Get-Content -LiteralPath $record -Raw |ConvertFrom-Json).Count -ne 10) {
    Write-Warning "Incomplete match retained at $($film.FullName). See $log"
    return
}
$runtime=Join-Path $HOME 'anaconda3/envs/KofAI/python.exe'
& $runtime -B (Join-Path $PSScriptRoot 'chapters.py') $film.Name
if ($LASTEXITCODE -ne 0) {throw "Video validation failed. See $log"}
& $runtime -B (Join-Path $PSScriptRoot 'review.py') $film.Name
if ($LASTEXITCODE -ne 0) {throw "Decision verification failed. See $log"}
Write-Output $film.FullName
