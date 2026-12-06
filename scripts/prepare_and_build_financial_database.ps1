param(
    [switch]$Rebuild
)

$ErrorActionPreference = "Stop"

Write-Host "[1/2] Preparing only explicitly approved financial facts..." -ForegroundColor Cyan
python -m src.financial_analysis.prepare_standardised_facts
if ($LASTEXITCODE -ne 0) {
    throw "Financial database build blocked: there are no eligible approved facts, or approved rows failed validation. Review reports/financial_fact_preparation_rejections.csv."
}

Write-Host "[2/2] Building the integrated document + financial database..." -ForegroundColor Cyan
if ($Rebuild) {
    python -m src.financial_analysis.build_database --rebuild
} else {
    python -m src.financial_analysis.build_database
}
if ($LASTEXITCODE -ne 0) {
    throw "Integrated database build failed. Read the source-provenance and validation error above."
}

Write-Host "Integrated database build completed." -ForegroundColor Green
