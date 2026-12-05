param(
    [string]$SourceDir = (Join-Path $env:USERPROFILE 'Downloads'),
    [switch]$StageOnly
)

$ErrorActionPreference = 'Stop'
$repoRoot = Split-Path -Parent $PSScriptRoot
$deployEnv = Join-Path $repoRoot 'deploy/.env'
$python = Join-Path $repoRoot 'venv/Scripts/python.exe'

if (-not (Test-Path -LiteralPath $deployEnv)) {
    throw 'deploy/.env is missing. Start the Realtor PostgreSQL and Qdrant stack first.'
}
if (-not (Test-Path -LiteralPath $python)) {
    throw 'The repository venv is missing. Install requirements.txt and requirements-embeddings.txt first.'
}

$passwordLine = Get-Content -LiteralPath $deployEnv | Where-Object { $_ -like 'POSTGRES_PASSWORD=*' } | Select-Object -First 1
if (-not $passwordLine -or $passwordLine.Length -le 'POSTGRES_PASSWORD='.Length) {
    throw 'POSTGRES_PASSWORD is missing from deploy/.env.'
}
$password = $passwordLine.Substring('POSTGRES_PASSWORD='.Length)

$env:DATABASE_URL = "postgresql+psycopg://realtor:$password@127.0.0.1:5433/realtor"
$env:QDRANT_URL = 'http://127.0.0.1:6335'
$env:QDRANT_FAQ_COLLECTION = 'realtor_faq_v1'
$env:EMBEDDING_MODEL = 'AITeamVN/Vietnamese_Embedding'
$env:EMBEDDING_MODEL_REVISION = 'dea33aa1ab339f38d66ae0a40e6c40e0a9249568'

$arguments = @('-m', 'app.interfaces.cli', 'faq-import', '--source-dir', $SourceDir)
if ($StageOnly) {
    $arguments += '--stage-only'
} else {
    $arguments += '--apply'
}

Push-Location $repoRoot
try {
    & $python @arguments
    if ($LASTEXITCODE -ne 0) {
        exit $LASTEXITCODE
    }
} finally {
    Pop-Location
}
