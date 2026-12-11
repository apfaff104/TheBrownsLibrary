$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $PSScriptRoot
$python = Join-Path $repoRoot ".venv\Scripts\python.exe"
$source = Join-Path $PSScriptRoot "library_manager.py"
$icon = Join-Path $repoRoot "Assets\brown_family_ex_libris.ico"
$work = Join-Path $PSScriptRoot "build"

if (-not (Test-Path $python)) {
    throw "Project virtual environment not found at $python. Create it and install requirements-build.txt first."
}

& $python -m PyInstaller --noconfirm --clean --onefile --windowed `
    --collect-submodules reportlab.graphics.barcode `
    --icon $icon `
    --name library_manager `
    --distpath $PSScriptRoot `
    --workpath $work `
    --specpath $PSScriptRoot `
    $source
if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller failed with exit code $LASTEXITCODE."
}

Write-Output "Built $PSScriptRoot\library_manager.exe"
