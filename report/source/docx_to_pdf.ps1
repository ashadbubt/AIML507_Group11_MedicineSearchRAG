# Convert the report .docx to PDF with Microsoft Word (Windows only).
#   powershell -ExecutionPolicy Bypass -File report/source/docx_to_pdf.ps1
$src = Get-ChildItem "$PSScriptRoot\Group*_Report.docx" | Select-Object -First 1
$out = Join-Path (Split-Path $PSScriptRoot -Parent) ($src.BaseName + ".pdf")
$word = New-Object -ComObject Word.Application
$word.Visible = $false
$doc = $word.Documents.Open($src.FullName)
$doc.ExportAsFixedFormat([string]$out, 17)   # 17 = wdExportFormatPDF
Write-Output ("Pages: " + $doc.ComputeStatistics(2))
$doc.Close([ref]$false)
$word.Quit()
Write-Output "Saved $out"
