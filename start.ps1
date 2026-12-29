# Launch the local research workstation from a clean checkout.
$ErrorActionPreference = "Stop"
Push-Location -LiteralPath $PSScriptRoot
try {
    uv sync --locked --group research
    if ($LASTEXITCODE -ne 0) { throw "Python dependency setup failed" }
    npm --prefix studio ci
    if ($LASTEXITCODE -ne 0) { throw "Studio dependency setup failed" }
    npm --prefix studio run build
    if ($LASTEXITCODE -ne 0) { throw "Studio build failed" }
    & ".\.venv\Scripts\python.exe" -m uvicorn hellix.api:app --host 127.0.0.1 --port 8731 --no-access-log
    if ($LASTEXITCODE -ne 0) { throw "Server failed to start" }
} finally {
    Pop-Location
}
