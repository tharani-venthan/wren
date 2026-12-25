# Install Wren on this machine the way a friend would, open it once without a
# window to see that it starts, then check the uninstaller is registered.
param([Parameter(Mandatory)][string]$Folder)
$ErrorActionPreference = 'Stop'
$setup = Get-ChildItem "$Folder\Wren-*-setup.exe" | Select-Object -First 1
$p = Start-Process $setup.FullName '/S' -PassThru -Wait
Write-Host "installer finished with code $($p.ExitCode)"
$exe = "$env:LOCALAPPDATA\Wren\Wren\Application\chrome.exe"
if (-not (Test-Path $exe)) {
  Get-ChildItem $env:LOCALAPPDATA -Filter chrome.exe -Recurse -ErrorAction SilentlyContinue | ForEach-Object FullName
  throw "Wren was not installed at $exe"
}
$page = 'data:text/html,<p id=a></p><script>a.textContent="wren-"+(40+2)</script>'
$dom = "$env:RUNNER_TEMP\dom.txt"
$run = Start-Process $exe @('--headless', '--timeout=60000', "--user-data-dir=$env:RUNNER_TEMP\profile", '--dump-dom', "`"$($page.Replace('"','\"'))`"") `
  -PassThru -RedirectStandardOutput $dom -RedirectStandardError "$env:RUNNER_TEMP\err.txt"
if (-not $run.WaitForExit(120000)) { $run.Kill(); throw 'Wren did not finish loading a page' }
if (-not (Select-String -Path $dom -Pattern 'wren-42' -Quiet)) {
  Get-Content "$env:RUNNER_TEMP\err.txt" -Tail 20; throw 'Wren did not run the page'
}
Write-Host 'Wren installs, starts and runs a page'
$entry = Get-ItemProperty 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*' | Where-Object DisplayName -like 'Wren*'
if (-not $entry) { throw 'Wren is not in the list of installed apps' }
Write-Host "In the list of installed apps as $($entry.DisplayName) $($entry.DisplayVersion)"
