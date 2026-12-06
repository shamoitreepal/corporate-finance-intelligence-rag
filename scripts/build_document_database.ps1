param(
    [switch]$Rebuild
)

$ErrorActionPreference = "Stop"

Write-Host "Checking the restored source PDFs and chunk corpus..." -ForegroundColor Cyan
python -m src.diagnostics.audit_restored_assets
if ($LASTEXITCODE -ne 0) { throw "Asset audit failed. Database build stopped." }

Write-Host "Building the document-only DuckDB database..." -ForegroundColor Cyan
if ($Rebuild) {
    Write-Warning "Rebuild requested. The existing generated DuckDB file will be replaced."
    python -m src.financial_analysis.build_document_database --rebuild
} else {
    python -m src.financial_analysis.build_document_database
}
if ($LASTEXITCODE -ne 0) { throw "Document database build failed." }

Write-Host "Document database build completed. Financial facts remain separately gated." -ForegroundColor Green
