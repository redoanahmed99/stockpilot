<#
.SYNOPSIS
    Build and export the StockPilot lab report.

.DESCRIPTION
    Two-pass build:
      1. Build the DOCX with placeholder TOC page numbers and export a PDF.
      2. Read the real page of every heading from that PDF, rebuild the TOC,
         and export the final DOCX + PDF into docs/submission/.

    The TOC is static, so Word is only used as a renderer (read-only); no field
    updates are performed, which avoids Word's hidden update-field dialogs.
    Word runs on copies in the temp directory because OneDrive can lock files
    in the output folder.

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File scripts/export_lab_report.ps1
#>
$ErrorActionPreference = "Stop"

function Export-Pdf {
    param([string]$Docx, [string]$Pdf)

    if (Test-Path $Pdf) { Remove-Item $Pdf -Force }
    $word = $null
    $doc = $null
    try {
        $word = New-Object -ComObject Word.Application
        $word.Visible = $false
        $word.DisplayAlerts = 0
        $word.AutomationSecurity = 3
        # Open read-only: the DOCX is produced by python-docx and never edited here.
        $doc = $word.Documents.Open($Docx, $false, $true, $false)
        # 17 = wdExportFormatPDF
        $doc.ExportAsFixedFormat($Pdf, 17)
    }
    finally {
        if ($doc) { $doc.Close(0) | Out-Null }
        if ($word) { $word.Quit() | Out-Null }
        [System.Runtime.InteropServices.Marshal]::ReleaseComObject($word) | Out-Null
    }
}

$root = Split-Path -Parent $PSScriptRoot
Push-Location $root
try {
    $python = Join-Path $root ".venv\Scripts\python.exe"
    if (-not (Test-Path $python)) { $python = "python" }

    $submission = Join-Path $root "docs\submission"
    $src = Join-Path $submission "StockPilot_Lab_Report.docx"
    $finalPdf = Join-Path $submission "StockPilot_Lab_Report.pdf"
    $tocPages = Join-Path $submission "toc_pages.json"
    $work = Join-Path $env:TEMP "stockpilot_report_export.docx"
    $pass1Pdf = Join-Path $env:TEMP "stockpilot_report_pass1.pdf"

    Write-Host "[1/5] Building DOCX (pass 1) ..."
    & $python "scripts\build_lab_report.py"
    if ($LASTEXITCODE -ne 0) { throw "build_lab_report.py failed ($LASTEXITCODE)" }
    Copy-Item $src $work -Force

    Write-Host "[2/5] Exporting PDF (pass 1) ..."
    Export-Pdf -Docx $work -Pdf $pass1Pdf

    Write-Host "[3/5] Measuring heading pages ..."
    & $python "scripts\extract_toc_pages.py" $pass1Pdf $tocPages
    if ($LASTEXITCODE -ne 0) { throw "extract_toc_pages.py failed ($LASTEXITCODE)" }

    Write-Host "[4/5] Building DOCX (pass 2, real page numbers) ..."
    & $python "scripts\build_lab_report.py"
    if ($LASTEXITCODE -ne 0) { throw "build_lab_report.py failed ($LASTEXITCODE)" }

    Write-Host "[5/5] Exporting final PDF ..."
    Export-Pdf -Docx $src -Pdf $finalPdf

    & $python "scripts\finalize_report_pdf.py" $finalPdf
    if ($LASTEXITCODE -ne 0) { throw "finalize_report_pdf.py failed ($LASTEXITCODE)" }

    Get-ChildItem $submission |
        Select-Object Name, Length, LastWriteTime |
        Format-Table -AutoSize
}
finally {
    Pop-Location
}
