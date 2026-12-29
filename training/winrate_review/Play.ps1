$ErrorActionPreference = 'Stop'
& "$HOME/anaconda3/envs/KofAI/python.exe" -X utf8 -B -u "$PSScriptRoot/play.py" @args
if ($LASTEXITCODE -ne 0) { throw "Match review exited with code $LASTEXITCODE" }
