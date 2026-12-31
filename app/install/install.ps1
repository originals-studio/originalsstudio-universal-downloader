# Installs Universal Downloader for the current user on Windows. No admin rights, nothing system-wide.
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'   # the progress bar makes downloads many times slower
[Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
try { [Console]::OutputEncoding = [Text.Encoding]::UTF8 } catch {}

$Src = Split-Path -Parent $PSScriptRoot
$Dest = if ($env:OL_HOME) { $env:OL_HOME } else { Join-Path $env:LOCALAPPDATA 'UniversalDownloader' }
$Py = Join-Path $Dest 'venv\Scripts\python.exe'
$PyW = Join-Path $Dest 'venv\Scripts\pythonw.exe'
$Uv = Join-Path $Dest 'bin\uv.exe'
$UvUrl = 'https://github.com/astral-sh/uv/releases/latest/download/uv-x86_64-pc-windows-msvc.zip'

function Say($t) { Write-Host ''; Write-Host $t -ForegroundColor White }
function Get-File($url, $out) {
  for ($i = 1; $i -le 4; $i++) {
    try { Invoke-WebRequest -Uri $url -OutFile $out -UseBasicParsing; return }
    catch { if ($i -eq 4) { throw }; Start-Sleep -Seconds (2 * $i) }
  }
}
function Run($exe, [string[]]$list) {
  # native tools write progress to stderr; that is not an error
  $old = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
  & $exe @list 2>&1 | ForEach-Object { Write-Host "  $_" }
  $code = $LASTEXITCODE; $ErrorActionPreference = $old
  if ($code -ne 0) { throw "$(Split-Path -Leaf $exe) ($code)" }
}

try {
  Say 'UNIVERSAL DOWNLOADER'
  Write-Host 'ใช้เวลาราว 2-5 นาที ขึ้นกับความเร็วเน็ต'
  if (-not [Environment]::Is64BitOperatingSystem) { throw 'ต้องใช้ Windows 10 หรือ 11 แบบ 64-bit' }
  $env:OL_HOME = $Dest
  $env:UV_PYTHON_INSTALL_DIR = Join-Path $Dest 'python'
  $env:UV_CACHE_DIR = Join-Path $Dest 'data\uv-cache'
  $env:UV_PYTHON_PREFERENCE = 'only-managed'
  $env:UV_NO_CONFIG = '1'
  $env:UV_LINK_MODE = 'copy'
  $env:PYTHONUTF8 = '1'
  New-Item -ItemType Directory -Force -Path (Join-Path $Dest 'bin'), (Join-Path $Dest 'data') | Out-Null

  Say '1/5  ปิดโปรแกรมเดิม (ถ้าเปิดอยู่)'
  Get-Process -ErrorAction SilentlyContinue | Where-Object { $_.Path -and $_.Path.StartsWith($Dest + '\', 'OrdinalIgnoreCase') } | Stop-Process -Force -ErrorAction SilentlyContinue
  Start-Sleep -Milliseconds 800

  Say '2/5  เตรียม Python ส่วนตัวของโปรแกรม'
  $T = Join-Path $Dest 'data\setup'
  New-Item -ItemType Directory -Force -Path $T | Out-Null
  Get-File $UvUrl "$T\uv.zip"
  Get-File "$UvUrl.sha256" "$T\uv.sha"
  $want = ((Get-Content "$T\uv.sha" -Raw).Trim() -split '\s+')[0]
  if ((Get-FileHash "$T\uv.zip" -Algorithm SHA256).Hash -ne $want) { throw 'ไฟล์ที่โหลดมาไม่สมบูรณ์' }
  Expand-Archive -Path "$T\uv.zip" -DestinationPath "$T\uv" -Force
  Copy-Item "$T\uv\uv.exe" $Uv -Force
  Run $Uv @('python', 'install', '3.12')
  Run $Uv @('venv', '--clear', '--python', '3.12', (Join-Path $Dest 'venv'))

  Say '3/5  ติดตั้ง Engine (yt-dlp)'
  Run $Uv @('pip', 'install', '--python', $Py, '-r', (Join-Path $Src 'requirements.txt'))
  $App = Join-Path $Dest 'app'
  if (Test-Path $App) { Remove-Item $App -Recurse -Force }
  foreach ($x in 'app.old', 'update') { Remove-Item (Join-Path $Dest $x) -Recurse -Force -ErrorAction SilentlyContinue }
  Copy-Item $Src $App -Recurse -Force
  Get-ChildItem $App -Recurse -File | Unblock-File -ErrorAction SilentlyContinue

  Say '4/5  ติดตั้ง FFmpeg (ไฟล์ใหญ่สุด รอสักครู่)'
  Push-Location $App
  try { Run $Py @('-m', 'loader.ffmpeg_setup') } finally { Pop-Location }
  $env:PYTHONPATH = $App; Push-Location $App
  try { & $Py -m loader --newest } catch {} finally { Pop-Location; $env:PYTHONPATH = $null }   # the newest version, whatever the age of this folder

  Say '5/5  สร้างไอคอนโปรแกรม'
  $sh = New-Object -ComObject WScript.Shell
  foreach ($dir in [Environment]::GetFolderPath('Desktop'), [Environment]::GetFolderPath('Programs')) {
    if (-not $dir) { continue }
    $l = $sh.CreateShortcut((Join-Path $dir 'Universal Downloader.lnk'))
    $l.TargetPath = $PyW; $l.Arguments = '-m loader'; $l.WorkingDirectory = $App
    $l.IconLocation = (Join-Path $App 'assets\icon.ico'); $l.Description = 'Universal Downloader'
    $l.Save()
  }
  Remove-Item $T -Recurse -Force -ErrorAction SilentlyContinue
  Say 'เสร็จแล้ว  เปิด Universal Downloader ได้จากไอคอนบน Desktop หรือ Start'
  if (-not $env:OL_NO_LAUNCH) { Start-Process $PyW -ArgumentList '-m loader' -WorkingDirectory $App }
  exit 0
} catch {
  Write-Host ''
  Write-Host "ติดตั้งไม่สำเร็จ: $($_.Exception.Message)" -ForegroundColor Red
  Write-Host 'เช็กอินเทอร์เน็ต แล้วเปิดตัวติดตั้งนี้อีกครั้ง'
  exit 1
}
