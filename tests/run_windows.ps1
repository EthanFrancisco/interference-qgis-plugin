# Usage: tests/run_windows.ps1 ZIP [light|dark] [-First] [-Test every_button]     Runs a test in the installed QGIS for Windows, started the way people start it.
#        -First: no older version is there, as on the computer of a new colleague.
#        tests/run_windows.ps1 -Speed               Times every action on a network of real size, see speed_check.py.
param([string]$Zip, [string]$Theme = "light", [switch]$Speed, [switch]$First, [string]$Test = "qgis_smoke_test")
$root = Split-Path $PSScriptRoot
$qgis = Get-ChildItem "C:\Program Files\QGIS*\bin\qgis*.bat" | Where-Object { $_.Name -in "qgis-ltr.bat", "qgis.bat", "qgis-qt6.bat" } | Select-Object -First 1
if (-not $qgis) { throw "QGIS is not installed" }
# a folder name with a space and letters that are not English, like the ones people have
$out = Join-Path $root ("out\Pe" + [char]0xF1 + "a Files " + $Theme + $Test.Substring(0, 2) + $env:T_SEED + $env:T_TRY)
New-Item -ItemType Directory -Force $out | Out-Null
$env:T_OUT = $out; $env:T_HOME = $out
if ($env:T_SHARE) { $env:T_OUT = "\\localhost\" + $out.Substring(0, 1) + "$" + $out.Substring(2) }      # the same folder, as a shared one of the network
if ($Speed) {
    $script = "speed_check.py"; $log = "$out\speed.txt"; $minutes = $(if ($env:T_MINUTES) { [int]$env:T_MINUTES } else { 25 }); $more = @("--noplugins")
    if (-not $env:T_PKG) { $env:T_PKG = $root }; $env:T_DATA = Join-Path $root "out\data"
    New-Item -ItemType Directory -Force $env:T_DATA | Out-Null
} else {
    $script = "$Test.py"; $log = "$out\log.txt"; $minutes = $(if ($env:T_MINUTES) { [int]$env:T_MINUTES } else { 15 }); $more = @()
    $env:T_ZIP = (Resolve-Path $Zip).Path
}
$env:T_PREV = if ($First) { "" } elseif ($env:T_OLDER) { $env:T_OLDER } else { Join-Path $root "releases\interference_toolkit-1.1.0.zip" }
if ($env:T_LANG) { $more += @("--lang", $env:T_LANG) }
$env:T_TEST = Join-Path $root "tests\$script"
$env:T_DARK = if ($Theme -eq "dark") { "1" } else { "0" }
if ($env:T_HEAP) {             # Windows checks each piece of memory, so a mistake is caught where it is made. Much slower
    foreach ($exe in "qgis-bin.exe", "qgis-ltr-bin.exe", "qgis-qt6-bin.exe") {
        $key = "HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Image File Execution Options\$exe"
        New-Item $key -Force | Out-Null; Set-ItemProperty $key GlobalFlag 0x02000000 -Type DWord; Set-ItemProperty $key PageHeapFlags 3 -Type DWord
    }
}
Set-Location $out        # from the repository QGIS would load the plugin of the repository, not the installed ZIP
Write-Host "$($qgis.FullName) -> $out"
& $qgis.FullName --nologo --noversioncheck @more --profiles-path "$out\profile" --code $env:T_TEST   # returns at once
if ($env:T_DEBUG) {            # the debugger of Windows waits beside QGIS, and prints every thread when it crashes
    $cdb = Get-Item "C:\Program Files (x86)\Windows Kits\10\Debuggers\x64\cdb.exe" -ErrorAction SilentlyContinue
    $bin = $null
    foreach ($i in 1..60) { $bin = Get-Process qgis*bin* -ErrorAction SilentlyContinue | Sort-Object StartTime | Select-Object -Last 1; if ($bin) { break }; Start-Sleep -Milliseconds 500 }
    Write-Host "debugger: $cdb, program: $($bin.ProcessName)"
    $do = '.echo CRASHED; .ecxr; kn 50; .echo ALL THREADS; ~*kn 12; q'
    $skip = "eh", "ch", "hc", "ii", "dz", "iov", "asrt", "wos", "wob", "lsq", "svh", "dm", "ip", "vcpp", "rto", "rtt", "ssec" | ForEach-Object { "sxd $_" }
    Set-Content "$out\cdb.txt" (@($skip) + "sxd -c2 `"$do`" av" + "sxd -c2 `"$do`" sov" + "sxe -c `"$do`" -c2 `"$do`" bpe" + "sxe -c `"$do`" -c2 `"$do`" c0000374" + "sxe -c `"$do`" -c2 `"$do`" c0000409" + "g")
    if ($cdb -and $bin) { Start-Process $cdb.FullName -ArgumentList "-G -p $($bin.Id) -cf `"$out\cdb.txt`" -logo `"$out\debugger.txt`"" -WindowStyle Hidden }
}
$end = (Get-Date).AddMinutes($minutes)
while ((Get-Date) -lt $end) {
    Start-Sleep 3
    if ((Test-Path $log) -and (Select-String -Path $log -Pattern "^END" -CaseSensitive -Quiet)) { break }
    if ((Test-Path "$out\debugger.txt") -and (Select-String -Path "$out\debugger.txt" -Pattern "^ALL THREADS" -Quiet)) { Start-Sleep 8; break }
    if (Get-Process qgiscrashhandler -ErrorAction SilentlyContinue) { Start-Sleep 8; break }       # no need to wait for the rest
}
if (Test-Path $log) { Get-Content $log -Encoding UTF8 }
$ended = (Test-Path $log) -and (Select-String -Path $log -Pattern "^END" -CaseSensitive -Quiet)
if (-not $ended) {
    Write-Host "QGIS did not finish the test"
    foreach ($f in @("$out\steps.txt", "$out\crash.txt", "$out\debugger.txt") + @(Get-ChildItem "$env:TEMP\qgis-crash-info-*", "$env:TEMP\qgis-python-crash-info-*" -ErrorAction SilentlyContinue | ForEach-Object FullName)) {
        if (Test-Path $f) { Write-Host "-- $f"; Get-Content $f -Encoding UTF8 -Tail $(if ($f -like "*debugger*") { 500 } else { 90 }) }
    }
    Get-Process qgis* | Format-Table Id, ProcessName, CPU, Responding, MainWindowTitle
    Add-Type -AssemblyName System.Windows.Forms, System.Drawing
    $b = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds; $p = New-Object System.Drawing.Bitmap $b.Width, $b.Height
    [System.Drawing.Graphics]::FromImage($p).CopyFromScreen(0, 0, 0, 0, $p.Size); $p.Save("$out\screen.png")
    Get-Process qgis* | Stop-Process -Force -ErrorAction SilentlyContinue      # the next test starts its own
    exit 1
}
if (Select-String -Path $log -Pattern "^FAIL" -CaseSensitive -Quiet) { exit 1 }
exit 0
