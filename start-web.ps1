$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$env:PYTHONPATH = Join-Path $root 'src'
python -m uvicorn harness_ai.app.web:app --host 127.0.0.1 --port 8000
