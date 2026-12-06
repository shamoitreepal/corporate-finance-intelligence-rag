$ErrorActionPreference = "Stop"

Write-Host "`n[1/4] Checking local runtime and restored assets..." -ForegroundColor Cyan
python -m src.diagnostics.check_runtime
if ($LASTEXITCODE -ne 0) { throw "Runtime diagnostic failed." }

Write-Host "`n[2/4] Auditing PDFs, extracted pages, chunks and indexes..." -ForegroundColor Cyan
python -m src.diagnostics.audit_restored_assets
if ($LASTEXITCODE -ne 0) { throw "Restored asset audit failed." }

Write-Host "`n[3/4] Running automated tests..." -ForegroundColor Cyan
python -m pytest -q
if ($LASTEXITCODE -ne 0) { throw "Automated tests failed." }

Write-Host "`n[4/4] Running document retrieval smoke test (BM25; no Gemini API call)..." -ForegroundColor Cyan
python scripts/rag_retrieval_smoke_test.py --mode bm25 --company HCLT --year FY2024 --top-k 5
if ($LASTEXITCODE -ne 0) { throw "BM25 retrieval smoke test failed." }

Write-Host "`nAll local checks completed. This does not yet validate financial facts or Gemini API generation." -ForegroundColor Green
