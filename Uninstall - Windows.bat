@echo off
title Universal Downloader - uninstall
echo This removes Universal Downloader and its download history. Your downloaded files stay.
choice /c YN /m "Remove"
if errorlevel 2 exit /b 0
powershell -NoProfile -Command "$d=Join-Path $env:LOCALAPPDATA 'UniversalDownloader'; Get-Process | Where-Object { $_.Path -and $_.Path.StartsWith($d+'\','OrdinalIgnoreCase') } | Stop-Process -Force; Start-Sleep 1; Remove-Item $d -Recurse -Force; foreach($p in 'Desktop','Programs'){ Remove-Item (Join-Path ([Environment]::GetFolderPath($p)) 'Universal Downloader.lnk') -Force -ErrorAction SilentlyContinue }"
echo Done.
pause
