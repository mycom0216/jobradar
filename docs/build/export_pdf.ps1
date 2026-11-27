# ============================================================================
#  docs/build/export_pdf.ps1
#  docs/pptx/*.pptx  →  docs/pdf/*.pdf  (Microsoft PowerPoint COM 자동화)
#
#  사용법:  powershell -ExecutionPolicy Bypass -File docs/build/export_pdf.ps1
#  요구사항: Windows + Microsoft PowerPoint 설치
# ============================================================================
$ErrorActionPreference = "Stop"
$root   = Resolve-Path (Join-Path $PSScriptRoot "..\..")
$srcDir = Join-Path $root "docs\pptx"
$dstDir = Join-Path $root "docs\pdf"
New-Item -ItemType Directory -Force -Path $dstDir | Out-Null

$app = New-Object -ComObject PowerPoint.Application   # PowerPoint 프로세스 시작
try {
    foreach ($f in Get-ChildItem $srcDir -Filter *.pptx) {
        $pdf = Join-Path $dstDir ($f.BaseName + ".pdf")
        # 열기 옵션: ReadOnly=true, Untitled=false, WithWindow=false (창 없이 백그라운드)
        $pres = $app.Presentations.Open($f.FullName, $true, $false, $false)
        $pres.SaveAs($pdf, 32)   # 32 = ppSaveAsPDF
        $pres.Close()
        Write-Host "PDF  $($f.BaseName).pdf"
    }
} finally {
    $app.Quit()                                             # 반드시 종료해 프로세스 누수 방지
    [System.Runtime.InteropServices.Marshal]::ReleaseComObject($app) | Out-Null
}
