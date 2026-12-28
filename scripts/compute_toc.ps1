$ErrorActionPreference = "Stop"
$py = "C:\Users\Qsir\AppData\Local\Doubao\User Data\sandbox_runtime\bases\443d029cf52a32ab98529bf54f395ce1\python\python.exe"
$root = "D:\毕设-背诵助手"
$src = Join-Path $root "release\诗诵小检-结题材料-20261228\01-毕业大作业-诗诵小检.docx"
$pdf = Join-Path $root "runtime\pptcheck\bg.pdf"
$tocJson = Join-Path $root "runtime\toc_pages.json"

$items = @("摘　要", "1  绪论", "2  需求分析", "3  系统总体设计", "4  数据集建设", "5  核心算法设计",
           "6  系统实现", "7  测试与指标", "8  部署与运行", "9  总结与展望", "致　谢", "参考文献", "附录")

function Measure-Toc {
    if (Test-Path $pdf) { Remove-Item $pdf -Force }
    $w = New-Object -ComObject Word.Application
    $w.Visible = $false
    $d = $w.Documents.Open($src)
    $map = @{}
    foreach ($p in $d.Paragraphs) {
        $t = $p.Range.Text
        if ($null -eq $t) { continue }
        $t = $t.Trim()
        if ($t.Length -eq 0) { continue }
        if ($t -match "\t") { continue }
        foreach ($it in $items) {
            if ($t.StartsWith($it) -and -not $map.ContainsKey($it)) {
                $map[$it] = [int]$p.Range.Information(3)
            }
        }
    }
    $d.ExportAsFixedFormat($pdf, 17)
    try { $d.Close(0) } catch {}
    try { $w.Quit() } catch {}
    return $map
}

function Read-Toc($path) {
    if (-not (Test-Path $path)) { return @{} }
    $j = Get-Content -LiteralPath $path -Raw -Encoding UTF8 | ConvertFrom-Json
    $h = @{}
    foreach ($p in $j.PSObject.Properties) { $h[$p.Name] = [int]$p.Value }
    return $h
}

if (Test-Path $tocJson) { Remove-Item $tocJson -Force }
for ($round = 1; $round -le 4; $round++) {
    $used = Read-Toc $tocJson
    & $py (Join-Path $root "scripts\build_report.py") | Out-Null
    $m = Measure-Toc
    $same = $true
    foreach ($it in $items) { if ($used[$it] -ne $m[$it]) { $same = $false } }
    $line = ($items | ForEach-Object { "$_=$($m[$_])" }) -join ", "
    "round $round : $line"
    if ($same) { "stable"; break }
    $m | ConvertTo-Json | Set-Content -LiteralPath $tocJson -Encoding UTF8
}
