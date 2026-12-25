# One GitHub job of the Windows build; see mac/ci/stage.sh for why it is in turns.
#   stage.ps1 build | save | load
param([Parameter(Mandatory)][string]$Step)
$ErrorActionPreference = 'Stop'
$root = 'D:\wren'
$save = 'D:\save'
switch ($Step) {
  'build' {
    Set-Location $root
    $free = (Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory / 1MB
    $jobs = [Math]::Max(1, [Math]::Min([Environment]::ProcessorCount, [Math]::Floor($free / 2.5)))
    Write-Host "$jobs at a time, $([Math]::Round($free, 1)) GB of memory free"
    python build.py --ci $env:WREN_JOB_START -j $jobs
    $code = $LASTEXITCODE
    Get-PSDrive C, D | Format-Table Name, Used, Free | Out-Host
    if ($code -eq 0) { 'status=finished' >> $env:GITHUB_OUTPUT }
    elseif ($code -eq 42 -and [int]("0" + $env:WREN_TRY_MINUTES)) { Write-Host 'practice run done' }
    elseif ($code -eq 42) { 'status=running' >> $env:GITHUB_OUTPUT }
    else { exit $code }
    exit 0
  }
  'save' {
    Remove-Item -Recurse -Force "$root\build\download_cache" -ErrorAction SilentlyContinue
    7z a -tzip "$save\src.zip" "$root\build\src" -mx=2 -mtc=on -bso0 -bsp0
    if ($LASTEXITCODE -gt 1) { exit $LASTEXITCODE }
    Get-ChildItem $save; Get-PSDrive C, D | Format-Table Name, Used, Free; exit 0
  }
  'load' {
    7z x "$save\src.zip" "-o$root\build" -y -bso0 -bsp0
    if ($LASTEXITCODE) { exit $LASTEXITCODE }
    Remove-Item "$save\src.zip"
  }
}
