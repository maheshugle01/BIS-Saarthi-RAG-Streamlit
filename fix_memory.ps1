# =============================================================
# BIS Saarthi — Windows Virtual Memory (Pagefile) Fix
# =============================================================
# Run this script ONCE as Administrator to permanently increase
# the Windows pagefile so BIS Saarthi can load its AI models.
#
# Usage (run PowerShell as Administrator):
#   Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
#   .\fix_memory.ps1
# =============================================================

$ErrorActionPreference = "Stop"

Write-Host ""
Write-Host "============================================================" -ForegroundColor Cyan
Write-Host " BIS Saarthi — Virtual Memory Fix" -ForegroundColor Cyan
Write-Host "============================================================" -ForegroundColor Cyan

# ── Current state ─────────────────────────────────────────────
$os = Get-CimInstance Win32_OperatingSystem
$totalRAM   = [math]::Round($os.TotalVisibleMemorySize / 1KB, 0)
$freeRAM    = [math]::Round($os.FreePhysicalMemory    / 1KB, 0)
$freeVirt   = [math]::Round($os.FreeVirtualMemory     / 1KB, 0)

Write-Host ""
Write-Host "Current state:" -ForegroundColor Yellow
Write-Host "  Total RAM     : $totalRAM MB"
Write-Host "  Free RAM      : $freeRAM MB"
Write-Host "  Free Virtual  : $freeVirt MB"

$pf = Get-CimInstance Win32_PageFileUsage -ErrorAction SilentlyContinue
if ($pf) {
    Write-Host "  Pagefile used : $($pf.CurrentUsage) MB / $($pf.AllocatedBaseSize) MB"
    Write-Host "  Pagefile peak : $($pf.PeakUsage) MB"
}

Write-Host ""
Write-Host "BIS Saarthi needs approximately:" -ForegroundColor Yellow
Write-Host "  ~90  MB  bge-small embedding model"
Write-Host "  ~80  MB  BM25 index + dataset"
Write-Host "  ~100 MB  Python + Streamlit overhead"
Write-Host "  ~50  MB  Cohere client + Qdrant client"
Write-Host "  ---------------------------------"
Write-Host "  ~320 MB  TOTAL minimum free RAM required"
Write-Host ""

# ── Set pagefile ───────────────────────────────────────────────
# Target: 4096 MB minimum, 8192 MB maximum on C:
# This gives the OS room to page out other apps when BIS Saarthi loads.

$targetMin = 4096
$targetMax = 8192

try {
    # Disable automatic pagefile management
    $cs = Get-CimInstance Win32_ComputerSystem
    if ($cs.AutomaticManagedPagefile) {
        Set-CimInstance -InputObject $cs -Property @{ AutomaticManagedPagefile = $false }
        Write-Host "Disabled automatic pagefile management." -ForegroundColor Green
    }

    # Set pagefile size on C:
    $existing = Get-CimInstance Win32_PageFileSetting -Filter "Name='C:\\pagefile.sys'" -ErrorAction SilentlyContinue
    if ($existing) {
        Set-CimInstance -InputObject $existing -Property @{
            InitialSize = $targetMin
            MaximumSize = $targetMax
        }
        Write-Host "Updated pagefile: C:\pagefile.sys  $targetMin MB – $targetMax MB" -ForegroundColor Green
    } else {
        New-CimInstance -ClassName Win32_PageFileSetting -Property @{
            Name        = "C:\pagefile.sys"
            InitialSize = $targetMin
            MaximumSize = $targetMax
        } | Out-Null
        Write-Host "Created pagefile: C:\pagefile.sys  $targetMin MB – $targetMax MB" -ForegroundColor Green
    }

    Write-Host ""
    Write-Host "============================================================" -ForegroundColor Green
    Write-Host " DONE. Restart your PC for the new pagefile to take effect." -ForegroundColor Green
    Write-Host " Then run:  .venv\Scripts\python.exe scripts\ingest_qdrant.py --recreate" -ForegroundColor Green
    Write-Host " Then run:  .venv\Scripts\streamlit.exe run interface.py" -ForegroundColor Green
    Write-Host "============================================================" -ForegroundColor Green

} catch {
    Write-Host ""
    Write-Host "ERROR: $($_.Exception.Message)" -ForegroundColor Red
    Write-Host ""
    Write-Host "To fix manually:" -ForegroundColor Yellow
    Write-Host "  1. Right-click 'This PC' → Properties → Advanced system settings"
    Write-Host "  2. Performance → Settings → Advanced → Virtual memory → Change"
    Write-Host "  3. Uncheck 'Automatically manage'"
    Write-Host "  4. Select C: → Custom size → Initial: 4096 MB, Maximum: 8192 MB"
    Write-Host "  5. Click Set → OK → Restart PC"
}
