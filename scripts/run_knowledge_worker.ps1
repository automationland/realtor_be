param(
    [switch]$Once,
    [string]$PollInterval = '3'
)

$ErrorActionPreference = 'Stop'
$repoRoot = Split-Path -Parent $PSScriptRoot
$deployEnv = Join-Path $repoRoot 'deploy/.env'
$python = Join-Path $repoRoot 'venv/Scripts/python.exe'

if (-not (Test-Path -LiteralPath $deployEnv)) { throw 'deploy/.env is missing.' }
if (-not (Test-Path -LiteralPath $python)) { throw 'The repository venv is missing.' }
$passwordLine = Get-Content -LiteralPath $deployEnv | Where-Object { $_ -like 'POSTGRES_PASSWORD=*' } | Select-Object -First 1
if (-not $passwordLine -or $passwordLine.Length -le 'POSTGRES_PASSWORD='.Length) { throw 'POSTGRES_PASSWORD is missing.' }
$password = $passwordLine.Substring('POSTGRES_PASSWORD='.Length)

$env:DATABASE_URL = "postgresql+psycopg://realtor:$password@127.0.0.1:5433/realtor"
$env:QDRANT_URL = 'http://127.0.0.1:6335'
$env:QDRANT_FAQ_COLLECTION = 'realtor_faq_v1'
$env:EMBEDDING_MODEL = 'AITeamVN/Vietnamese_Embedding'
$env:EMBEDDING_MODEL_REVISION = 'dea33aa1ab339f38d66ae0a40e6c40e0a9249568'
$env:MEDIA_DIR = Join-Path $repoRoot 'data/media'

$arguments = @('-m', 'app.interfaces.cli', 'knowledge-worker', '--poll-interval', $PollInterval)
if ($Once) { $arguments += '--once' }
Push-Location $repoRoot
try {
    & $python @arguments
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
} finally {
    Pop-Location
}
