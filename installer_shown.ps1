# The update as a friend sees it: version 1 is open, the new installer is
# clicked through page by page, then Wren is closed by its own X and reopened.
param($app)
Add-Type -AssemblyName System.Windows.Forms
$shell = New-Object -ComObject WScript.Shell
function Picture($name) { python -c "from PIL import ImageGrab; ImageGrab.grab().save(r'D:\shots\$name.png')" }
function Windows() { Get-Process | Where-Object MainWindowTitle | ForEach-Object { "window: $($_.ProcessName) :: $($_.MainWindowTitle)" } }
$p = Start-Process (Get-ChildItem D:\ready\*-setup.exe).FullName -PassThru
Start-Sleep 8
foreach ($page in 'i1-welcome', 'i2-licence', 'i3-who-for') {
  $shell.AppActivate($p.Id) | Out-Null; Start-Sleep 1
  Picture $page; [System.Windows.Forms.SendKeys]::SendWait('{ENTER}'); Start-Sleep 2
}
# The files take a while; the message comes when they are in place.
for ($n = 0; $n -lt 60 -and -not (Test-Path "$app\new_chrome.exe"); $n++) { Start-Sleep 2 }
Start-Sleep 8; Picture 'i4-message'; Windows
$shell.AppActivate($p.Id) | Out-Null; Start-Sleep 1
[System.Windows.Forms.SendKeys]::SendWait('{ENTER}'); Start-Sleep 3; Picture 'i5-finish'; Windows
if (-not $p.HasExited) { Stop-Process $p -Force }
"closing Wren by its X"
Get-Process chrome -ErrorAction SilentlyContinue | Where-Object MainWindowTitle | ForEach-Object { $_.CloseMainWindow() | Out-Null }
Start-Sleep 6
"Wren still running: $((Get-Process chrome -ErrorAction SilentlyContinue).Count)"
