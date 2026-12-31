param(
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]] $Prompt
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$envFile = Join-Path $root '.env'
$env:PYTHONPATH = Join-Path $root 'src'

if (-not (Test-Path -LiteralPath $envFile)) {
    Write-Error "缺少 .env。请先复制 .env.example 为 .env 并填写模型配置。"
}

$text = if ($Prompt.Count -gt 0) { $Prompt -join ' ' } else { '用一句话介绍 Agent harness' }
python -m harness_ai.app.cli --env-file $envFile --max-tokens 256 $text
exit $LASTEXITCODE
