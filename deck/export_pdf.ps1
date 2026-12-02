# Export the deck to PDF with PowerPoint itself (so fonts and charts render exactly as in PowerPoint).
# Usage (from the project folder):  powershell -ExecutionPolicy Bypass -File deck\export_pdf.ps1
$deck = Join-Path $PSScriptRoot "epharmacy_market_study.pptx"
$pdf  = Join-Path $PSScriptRoot "epharmacy_market_study.pdf"
$pp = New-Object -ComObject PowerPoint.Application
try {
    # ReadOnly, Untitled = false, WithWindow = false
    $pres = $pp.Presentations.Open($deck, $true, $false, $false)
    $pres.SaveAs($pdf, 32)   # 32 = ppSaveAsPDF
    $pres.Close()
    Write-Output "wrote $pdf"
} finally {
    $pp.Quit()
    [System.Runtime.InteropServices.Marshal]::ReleaseComObject($pp) | Out-Null
}
