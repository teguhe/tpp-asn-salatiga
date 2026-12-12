# ============================================================
# Helper PostgreSQL portable untuk pengembangan lokal
# (tanpa installer / tanpa hak Administrator Windows).
#
# Prasyarat:
#   1. Binari PostgreSQL embedded (folder `pgsql\bin`), contoh
#      D:\Project\tools\pgsql16\pgsql
#   2. Venv backend berisi `pg8000` (dipakai untuk bootstrap DB,
#      karena binari embedded tidak menyertakan psql).
#
# Contoh:
#   pwsh -File scripts/local-postgres.ps1 -Action init
#   pwsh -File scripts/local-postgres.ps1 -Action start
#   pwsh -File scripts/local-postgres.ps1 -Action status
#   pwsh -File scripts/local-postgres.ps1 -Action stop
# ============================================================
param(
    [ValidateSet('init', 'start', 'stop', 'status', 'reset')]
    [string]$Action = 'status',

    [string]$Root = 'D:\Project\tools\pgsql16',
    [int]$Port = 5432,
    [string]$DbName = 'tpp_asn_salatiga',
    [string]$DbUser = 'tpp_app',
    [string]$DbPassword = 'tpp_dev_password',
    [string]$SuperPassword = 'postgres_dev_password'
)

$ErrorActionPreference = 'Stop'

$PgBin = Join-Path $Root 'pgsql\bin'
$DataDir = Join-Path $Root 'data'
$LogFile = Join-Path $Root 'postgres.log'
$PgCtl = Join-Path $PgBin 'pg_ctl.exe'
$InitDb = Join-Path $PgBin 'initdb.exe'

$RepoRoot = Split-Path -Parent $PSScriptRoot
$BootstrapPy = Join-Path $PSScriptRoot 'bootstrap_local_db.py'
$Python = Join-Path $RepoRoot 'backend\.venv\Scripts\python.exe'

function Assert-Binaries {
    if (-not (Test-Path -LiteralPath $PgCtl)) {
        throw "Binari PostgreSQL tidak ditemukan di '$PgBin'. Ekstrak binari embedded terlebih dahulu."
    }
}

function Assert-Python {
    if (-not (Test-Path -LiteralPath $Python)) {
        throw "Python venv backend tidak ditemukan: $Python. Buat dulu: cd backend; python -m venv .venv; .\.venv\Scripts\pip install pg8000"
    }
}

function Test-ServerRunning {
    & $PgCtl -D $DataDir status *> $null
    return $LASTEXITCODE -eq 0
}

function Invoke-Init {
    Assert-Binaries

    if (Test-Path -LiteralPath (Join-Path $DataDir 'PG_VERSION')) {
        Write-Host "Data directory sudah ada: $DataDir (lewati initdb)."
        return
    }

    $pwFile = New-TemporaryFile
    try {
        Set-Content -LiteralPath $pwFile -Value $SuperPassword -NoNewline -Encoding ascii
        & $InitDb -D $DataDir -U postgres --auth-host=scram-sha-256 --auth-local=trust `
            -E UTF8 --locale=C --pwfile=$pwFile
        if ($LASTEXITCODE -ne 0) { throw "initdb gagal (exit $LASTEXITCODE)" }
    } finally {
        Remove-Item -LiteralPath $pwFile -Force -ErrorAction SilentlyContinue
    }

    Add-Content -LiteralPath (Join-Path $DataDir 'postgresql.conf') -Value @"

# === e-TPP ASN local development ===
port = $Port
listen_addresses = 'localhost'
logging_collector = off
"@

    Write-Host "initdb selesai: $DataDir (port $Port)."
}

function Invoke-Start {
    Assert-Binaries
    Assert-Python

    if (-not (Test-Path -LiteralPath (Join-Path $DataDir 'PG_VERSION'))) {
        throw "Data directory belum ada. Jalankan -Action init terlebih dahulu."
    }

    if (Test-ServerRunning) {
        Write-Host "PostgreSQL sudah berjalan."
    } else {
        & $PgCtl -D $DataDir -l $LogFile -w start
        if ($LASTEXITCODE -ne 0) { throw "Gagal start PostgreSQL (cek $LogFile)" }
    }

    & $Python $BootstrapPy --host 127.0.0.1 --port $Port `
        --superpassword $SuperPassword `
        --dbname $DbName --dbuser $DbUser --dbpassword $DbPassword

    if ($LASTEXITCODE -ne 0) { throw "Bootstrap role/database gagal (exit $LASTEXITCODE)" }

    Write-Host "PostgreSQL siap: postgresql+asyncpg://${DbUser}:***@127.0.0.1:${Port}/${DbName}"
}

function Invoke-Stop {
    Assert-Binaries

    if (Test-ServerRunning) {
        & $PgCtl -D $DataDir -m fast -w stop
        Write-Host "PostgreSQL dihentikan."
    } else {
        Write-Host "PostgreSQL tidak berjalan."
    }
}

function Invoke-Status {
    Assert-Binaries

    if (Test-ServerRunning) {
        & $PgCtl -D $DataDir status

        if (Test-Path -LiteralPath $Python) {
            $code = @"
import pg8000.native as n
c = n.Connection(user='postgres', password='$SuperPassword', host='127.0.0.1', port=$Port, database='postgres', timeout=5)
print(c.run('SELECT version()')[0][0])
c.close()
"@
            & $Python -c $code
        }
    } else {
        Write-Host "PostgreSQL TIDAK berjalan."
    }
}

function Invoke-Reset {
    Assert-Binaries

    if (Test-ServerRunning) { Invoke-Stop }
    if (Test-Path -LiteralPath $DataDir) {
        Remove-Item -LiteralPath $DataDir -Recurse -Force
        Write-Host "Data directory dihapus: $DataDir"
    }
    Invoke-Init
}

switch ($Action) {
    'init' { Invoke-Init }
    'start' { Invoke-Start }
    'stop' { Invoke-Stop }
    'status' { Invoke-Status }
    'reset' { Invoke-Reset }
}
