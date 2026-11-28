$ErrorActionPreference = 'Stop'
$pptxPath = 'D:\My Drive\Scriptify\docs\report\ppt\Scriptify_Capstone_Phase1_Final.pptx'
$pdfPath  = 'D:\My Drive\Scriptify\docs\report\ppt\Scriptify_Capstone_Phase1_Final.pdf'

try {
    $pp = New-Object -ComObject PowerPoint.Application
    $pres = $pp.Presentations.Open($pptxPath, $true, $false, $false)
    $pres.SaveAs($pdfPath, 32)   # 32 = ppSaveAsPDF
    Write-Output "PPTX_PDF_PAGES=$($pres.Slides.Count)"
    $pres.Close()
    $pp.Quit()
    [System.Runtime.Interopservices.Marshal]::ReleaseComObject($pp) | Out-Null
    Write-Output 'PDF_EXPORT_SUCCESS'
} catch {
    Write-Output "ERROR: $($_.Exception.Message)"
    try { $pp.Quit() } catch {}
}
