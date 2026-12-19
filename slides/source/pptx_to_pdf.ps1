# Export the slides .pptx to PDF with Microsoft PowerPoint (Windows only).
#   powershell -ExecutionPolicy Bypass -File slides/source/pptx_to_pdf.ps1
$src = Get-ChildItem "$PSScriptRoot\..\Group*_Slides.pptx" | Select-Object -First 1
$out = [System.IO.Path]::ChangeExtension($src.FullName, ".pdf")
$pp = New-Object -ComObject PowerPoint.Application
$pres = $pp.Presentations.Open($src.FullName, $true, $false, $false)
$pres.SaveAs($out, 32)   # 32 = ppSaveAsPDF
$pres.Close()
$pp.Quit()
Write-Output "Saved $out"
