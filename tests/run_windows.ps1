# Usage: tests/run_windows.ps1 ZIP [light|dark]     Runs the smoke test in the installed QGIS for Windows, started the way people start it.
param([string]$Zip, [string]$Theme = "light")
$root = Split-Path $PSScriptRoot
$qgis = Get-ChildItem "C:\Program Files\QGIS*\bin\qgis*.bat" | Where-Object { $_.Name -in "qgis-ltr.bat", "qgis.bat" } | Select-Object -First 1
if (-not $qgis) { throw "QGIS is not installed" }
# a folder name with a space and letters that are not English, like the ones people have
$out = Join-Path $root ("out\Pe" + [char]0xF1 + "a Files " + $Theme)
New-Item -ItemType Directory -Force $out | Out-Null
$env:T_OUT = $out; $env:T_ZIP = (Resolve-Path $Zip).Path
$env:T_PREV = Join-Path $root "releases\interference_toolkit-1.1.0.zip"
$env:T_TEST = Join-Path $root "tests\qgis_smoke_test.py"
$env:T_DARK = if ($Theme -eq "dark") { "1" } else { "0" }
Write-Host "$($qgis.FullName) -> $out"
& $qgis.FullName --nologo --noversioncheck --profiles-path "$out\profile" --code $env:T_TEST   # returns at once
$log = "$out\log.txt"; $end = (Get-Date).AddMinutes(12)
while ((Get-Date) -lt $end) {
    Start-Sleep 3
    if ((Test-Path $log) -and (Select-String -Path $log -Pattern "^END" -Quiet)) { break }
}
if (Test-Path $log) { Get-Content $log -Encoding UTF8 }
$ended = (Test-Path $log) -and (Select-String -Path $log -Pattern "^END" -Quiet)
if (-not $ended) {
    Write-Host "QGIS did not finish the test"
    Get-Process qgis* | Format-Table Id, ProcessName, CPU, Responding, MainWindowTitle
    Add-Type -AssemblyName System.Windows.Forms, System.Drawing
    $b = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds; $p = New-Object System.Drawing.Bitmap $b.Width, $b.Height
    [System.Drawing.Graphics]::FromImage($p).CopyFromScreen(0, 0, 0, 0, $p.Size); $p.Save("$out\screen.png")
    exit 1
}
if (Select-String -Path $log -Pattern "^FAIL" -Quiet) { exit 1 }
