# =============================================================
# BIS Saarthi — Safe Launch Script
# =============================================================
# Closes stale Python/Streamlit processes, sets memory env vars,
# then starts the Streamlit UI.
#
# Usage:
#   .\start_saarthi.ps1
# =============================================================

Write-Host ""
Write-Host "============================================================" -ForegroundColor Cyan
Write-Host " Starting BIS Saarthi" -ForegroundColor Cyan
Write-Host "============================================================" -ForegroundColor Cyan

# ── Kill stale python processes from previous runs ─────────────
$stale = Get-Process python -ErrorAction SilentlyContinue |
         Where-Object { $_.WorkingSet64 -gt 100MB }
if ($stale) {
    Write-Host "Stopping $($stale.Count) stale Python process(es)..." -ForegroundColor Yellow
    $stale | Stop-Process -Force
    Start-Sleep -Seconds 2
}

# ── Check available memory ─────────────────────────────────────
$os       = Get-CimInstance Win32_OperatingSystem
$freeRAM  = [math]::Round($os.FreePhysicalMemory / 1KB, 0)
$freeVirt = [math]::Round($os.FreeVirtualMemory  / 1KB, 0)

Write-Host ""
Write-Host "Memory available:" -ForegroundColor Yellow
Write-Host "  Free RAM     : $freeRAM MB"
Write-Host "  Free Virtual : $freeVirt MB"

if ($freeVirt -lt 500) {
    Write-Host ""
    Write-Host "WARNING: Less than 500 MB virtual memory free." -ForegroundColor Red
    Write-Host "BIS Saarthi may fail with 'paging file too small' error." -ForegroundColor Red
    Write-Host ""
    Write-Host "RECOMMENDED FIX:" -ForegroundColor Yellow
    Write-Host "  Run as Administrator:  .\fix_memory.ps1" -ForegroundColor Yellow
    Write-Host "  Then restart your PC and run this script again." -ForegroundColor Yellow
    Write-Host ""
    $continue = Read-Host "Continue anyway? [y/N]"
    if ($continue -ne "y" -and $continue -ne "Y") {
        exit 1
    }
}

# ── Set environment variables ──────────────────────────────────
$env:TRANSFORMERS_OFFLINE = "1"
$env:HF_DATASETS_OFFLINE  = "1"
# Prevent PyTorch from allocating large memory arenas upfront
$env:PYTORCH_NO_CUDA_MEMORY_CACHING = "1"
# Limit OpenMP threads (reduces memory overhead on CPU)
$env:OMP_NUM_THREADS = "2"
$env:MKL_NUM_THREADS = "2"

Write-Host ""
Write-Host "Environment configured." -ForegroundColor Green
Write-Host "  TRANSFORMERS_OFFLINE = 1  (no HF network calls)"
Write-Host "  OMP_NUM_THREADS      = 2  (reduced CPU memory overhead)"
Write-Host ""

# ── Verify Docker containers are running ──────────────────────
Write-Host "Checking Docker containers..." -ForegroundColor Yellow
$qdrant = docker ps --filter "name=bis-qdrant" --format "{{.Status}}" 2>$null
$neo4j  = docker ps --filter "name=bis-neo4j"  --format "{{.Status}}" 2>$null

if (-not $qdrant) {
    Write-Host "  bis-qdrant not running — starting..." -ForegroundColor Yellow
    docker start bis-qdrant 2>$null | Out-Null
    Start-Sleep -Seconds 3
} else {
    Write-Host "  bis-qdrant : $qdrant" -ForegroundColor Green
}

if (-not $neo4j) {
    Write-Host "  bis-neo4j not running — starting..." -ForegroundColor Yellow
    docker start bis-neo4j 2>$null | Out-Null
    Start-Sleep -Seconds 3
} else {
    Write-Host "  bis-neo4j  : $neo4j" -ForegroundColor Green
}

Write-Host ""
Write-Host "Launching BIS Saarthi Streamlit UI..." -ForegroundColor Cyan
Write-Host "(First load takes ~30s to load the embedding model)" -ForegroundColor Gray
Write-Host ""

.venv\Scripts\streamlit.exe run interface.py `
    --server.port 8501 `
    --server.headless false `
    --browser.gatherUsageStats false
