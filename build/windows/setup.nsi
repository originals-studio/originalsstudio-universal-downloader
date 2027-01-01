; One file, no internet, no administrator: installs Universal Downloader for the person who runs it.
Unicode true
Target amd64-unicode
!include LogicLib.nsh
!include nsDialogs.nsh
!include WinMessages.nsh
!include WinVer.nsh
!include FileFunc.nsh
!define NAME "Universal Downloader"
!define EXE "$INSTDIR\python\${NAME}.exe"
!define UNKEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\UniversalDownloader"
!define APPID "Software\Classes\AppUserModelId\OriginalsStudio.UniversalDownloader"
Name "${NAME}"
OutFile "${OUT}"
InstallDir "$LOCALAPPDATA\UniversalDownloader"
RequestExecutionLevel user
ManifestDPIAware true
ManifestSupportedOS all
!ifdef FAST
  SetCompressor zlib   ; for trying it out
!else
  SetCompressor /SOLID lzma
  SetCompressorDictSize 64
!endif
Icon "${ROOT}/app/assets/icon.ico"
UninstallIcon "${ROOT}/app/assets/icon.ico"
BrandingText " "
Caption "${NAME}"
XPStyle on
AutoCloseWindow true
ShowInstDetails nevershow
LoadLanguageFile "${NSISDIR}\Contrib\Language files\Thai.nlf"
VIProductVersion "${VERSION}.0"
VIAddVersionKey /LANG=1054 "ProductName" "${NAME}"
VIAddVersionKey /LANG=1054 "CompanyName" "Originals Studio"
VIAddVersionKey /LANG=1054 "FileDescription" "${NAME} Setup"
VIAddVersionKey /LANG=1054 "FileVersion" "${VERSION}"
VIAddVersionKey /LANG=1054 "ProductVersion" "${VERSION}"
VIAddVersionKey /LANG=1054 "LegalCopyright" "Originals Studio"

Var Scale
Var W
Var H
Var Dialog
Var Pic
Var Img
Var ImgOn
Var Over
Var Image

!macro PX out px
  IntOp ${out} ${px} * $Scale
  IntOp ${out} ${out} / 100
!macroend
!define PX "!insertmacro PX"

Page custom StartPage StartGo
Page instfiles "" WorkPage
Page custom DonePage DoneGo

Function .onInit
  ${IfNot} ${AtLeastWin10}
    MessageBox MB_OK|MB_ICONSTOP "ต้องใช้ Windows 10 หรือ 11 แบบ 64-bit" /SD IDOK
    Abort
  ${EndIf}
  InitPluginsDir
  SetOutPath $PLUGINSDIR
  System::Call 'user32::GetDpiForSystem() i .r0'
  ${If} $0 < 96
    StrCpy $0 96
  ${EndIf}
  IntOp $0 $0 * 100
  IntOp $0 $0 / 96
  ${If} $0 < 125
    StrCpy $Scale 100
    File /oname=start.bmp "${ART}/start-100.bmp"
    File /oname=start-on.bmp "${ART}/start-on-100.bmp"
    File /oname=work.bmp "${ART}/work-100.bmp"
    File /oname=done.bmp "${ART}/done-100.bmp"
    File /oname=done-on.bmp "${ART}/done-on-100.bmp"
  ${ElseIf} $0 < 150
    StrCpy $Scale 125
    File /oname=start.bmp "${ART}/start-125.bmp"
    File /oname=start-on.bmp "${ART}/start-on-125.bmp"
    File /oname=work.bmp "${ART}/work-125.bmp"
    File /oname=done.bmp "${ART}/done-125.bmp"
    File /oname=done-on.bmp "${ART}/done-on-125.bmp"
  ${ElseIf} $0 < 175
    StrCpy $Scale 150
    File /oname=start.bmp "${ART}/start-150.bmp"
    File /oname=start-on.bmp "${ART}/start-on-150.bmp"
    File /oname=work.bmp "${ART}/work-150.bmp"
    File /oname=done.bmp "${ART}/done-150.bmp"
    File /oname=done-on.bmp "${ART}/done-on-150.bmp"
  ${ElseIf} $0 < 200
    StrCpy $Scale 175
    File /oname=start.bmp "${ART}/start-175.bmp"
    File /oname=start-on.bmp "${ART}/start-on-175.bmp"
    File /oname=work.bmp "${ART}/work-175.bmp"
    File /oname=done.bmp "${ART}/done-175.bmp"
    File /oname=done-on.bmp "${ART}/done-on-175.bmp"
  ${Else}
    StrCpy $Scale 200
    File /oname=start.bmp "${ART}/start-200.bmp"
    File /oname=start-on.bmp "${ART}/start-on-200.bmp"
    File /oname=work.bmp "${ART}/work-200.bmp"
    File /oname=done.bmp "${ART}/done-200.bmp"
    File /oname=done-on.bmp "${ART}/done-on-200.bmp"
  ${EndIf}
  ${PX} $W 720
  ${PX} $H 440
FunctionEnd

Function .onGUIInit
  ; dark title bar (20 on current Windows, 19 on early Windows 10), then a window the size of the picture
  System::Call 'dwmapi::DwmSetWindowAttribute(p $HWNDPARENT, i 20, *i 1, i 4) i .r0'
  ${If} $0 <> 0
    System::Call 'dwmapi::DwmSetWindowAttribute(p $HWNDPARENT, i 19, *i 1, i 4)'
  ${EndIf}
  ; the name is in the picture, so the bar above it carries no icon and no text, and on Windows 11 has the picture's colour
  System::Call '*(i 3, i 3) p .r9'
  System::Call 'uxtheme::SetWindowThemeAttribute(p $HWNDPARENT, i 1, p r9, i 8)'
  System::Free $9
  System::Call 'dwmapi::DwmSetWindowAttribute(p $HWNDPARENT, i 35, *i 0x0C0A0A, i 4)'
  System::Call '*(i, i, i, i) p .r9'
  System::Call 'user32::GetWindowRect(p $HWNDPARENT, p r9)'
  System::Call '*$9(i .r1, i .r2, i .r3, i .r4)'
  IntOp $5 $3 - $1
  IntOp $6 $4 - $2
  System::Call 'user32::GetClientRect(p $HWNDPARENT, p r9)'
  System::Call '*$9(i, i, i .r3, i .r4)'
  IntOp $5 $5 - $3
  IntOp $5 $5 + $W
  IntOp $6 $6 - $4
  IntOp $6 $6 + $H
  System::Call 'user32::SystemParametersInfoW(i 48, i 0, p r9, i 0)'
  System::Call '*$9(i .r1, i .r2, i .r3, i .r4)'
  System::Free $9
  IntOp $7 $1 + $3
  IntOp $7 $7 - $5
  IntOp $7 $7 / 2
  IntOp $8 $2 + $4
  IntOp $8 $8 - $6
  IntOp $8 $8 / 2
  System::Call 'user32::SetWindowPos(p $HWNDPARENT, p 0, i r7, i r8, i r5, i r6, i 0x14)'
  GetDlgItem $0 $HWNDPARENT 1018
  System::Call 'user32::MoveWindow(p r0, i 0, i 0, i $W, i $H, i 0)'
  ShowWindow $0 ${SW_HIDE}
  ; the real buttons stay, out of sight: Enter, Esc and screen readers use them
  !macro AWAY id
    GetDlgItem $0 $HWNDPARENT ${id}
    ${If} $0 P<> 0
      System::Call 'user32::SetWindowPos(p r0, p 0, i -3000, i 0, i 0, i 0, i 0x15)'
    ${EndIf}
  !macroend
  !insertmacro AWAY 1
  !insertmacro AWAY 2
  !insertmacro AWAY 3
  !insertmacro AWAY 1028
  !insertmacro AWAY 1256
  !insertmacro AWAY 1034
  !insertmacro AWAY 1035
  !insertmacro AWAY 1036
  !insertmacro AWAY 1037
  !insertmacro AWAY 1038
  !insertmacro AWAY 1039
  !insertmacro AWAY 1045
FunctionEnd

; is the pointer on the drawn button? -> $R0
Function OnButton
  System::Call '*(i, i) p .r9'
  System::Call 'user32::GetCursorPos(p r9)'
  System::Call 'user32::ScreenToClient(p $HWNDPARENT, p r9)'
  System::Call '*$9(i .r1, i .r2)'
  System::Free $9
  IntOp $1 $1 * 100
  IntOp $1 $1 / $Scale
  IntOp $2 $2 * 100
  IntOp $2 $2 / $Scale
  StrCpy $R0 0
  ${If} $1 >= 270
  ${AndIf} $1 < 450
  ${AndIf} $2 >= 332
  ${AndIf} $2 < 378
    StrCpy $R0 1
  ${EndIf}
FunctionEnd

Function Hover
  Call OnButton
  ${If} $R0 != $Over
    StrCpy $Over $R0
    ${If} $Over = 1
      SendMessage $Pic ${STM_SETIMAGE} ${IMAGE_BITMAP} $ImgOn
    ${Else}
      SendMessage $Pic ${STM_SETIMAGE} ${IMAGE_BITMAP} $Img
    ${EndIf}
  ${EndIf}
FunctionEnd

Function Click
  Pop $0
  Call OnButton
  ${If} $R0 = 1
    GetDlgItem $0 $HWNDPARENT 1
    SendMessage $0 ${BM_CLICK} 0 0
  ${EndIf}
FunctionEnd

!macro PICTURE name button
  nsDialogs::Create 1018
  Pop $Dialog
  System::Call 'user32::SetWindowPos(p $Dialog, p 0, i 0, i 0, i $W, i $H, i 0x14)'
  nsDialogs::CreateControl STATIC ${WS_CHILD}|${WS_VISIBLE}|${SS_BITMAP}|${SS_NOTIFY} 0 0 0 $W $H "${button}"
  Pop $Pic
  System::Call 'user32::LoadImageW(p 0, w "$PLUGINSDIR\${name}.bmp", i 0, i 0, i 0, i 0x10) p .s'
  Pop $Img
  System::Call 'user32::LoadImageW(p 0, w "$PLUGINSDIR\${name}-on.bmp", i 0, i 0, i 0, i 0x10) p .s'
  Pop $ImgOn
  StrCpy $Over 0
  SendMessage $Pic ${STM_SETIMAGE} ${IMAGE_BITMAP} $Img
  ${NSD_OnClick} $Pic Click
  GetDlgItem $0 $HWNDPARENT 1
  SendMessage $0 ${WM_SETTEXT} 0 "STR:${button}"
  ${NSD_CreateTimer} Hover 40
  nsDialogs::Show
!macroend

Function StartPage
  !insertmacro PICTURE start "ติดตั้ง"
FunctionEnd
Function StartGo
  ${NSD_KillTimer} Hover
FunctionEnd

Function WorkPage
  FindWindow $Dialog "#32770" "" $HWNDPARENT
  System::Call 'user32::SetWindowPos(p $Dialog, p 0, i 0, i 0, i $W, i $H, i 0x14)'
  System::Call 'user32::GetWindow(p $Dialog, i 5) p .r0'   ; everything on this page but the bar goes
  ${While} $0 P<> 0
    ShowWindow $0 ${SW_HIDE}
    System::Call 'user32::GetWindow(p r0, i 2) p .r0'
  ${EndWhile}
  GetDlgItem $0 $Dialog 1004
  System::Call 'uxtheme::SetWindowTheme(p r0, w " ", w " ")'
  System::Call 'user32::GetWindowLongPtrW(p r0, i -20) p .r1'
  IntOp $1 $1 & 0xFFFDFFFF
  System::Call 'user32::SetWindowLongPtrW(p r0, i -20, p r1)'
  System::Call 'user32::GetWindowLongPtrW(p r0, i -16) p .r1'
  IntOp $1 $1 & 0xFF7FFFFF
  IntOp $1 $1 | 1
  System::Call 'user32::SetWindowLongPtrW(p r0, i -16, p r1)'
  SendMessage $0 0x409 0 0xFFFFFF
  SendMessage $0 0x2001 0 0x342C2C
  ${PX} $1 195
  ${PX} $2 350
  ${PX} $3 330
  ${PX} $4 6
  System::Call 'user32::SetWindowPos(p r0, p 0, i r1, i r2, i r3, i r4, i 0x60)'
  ; the picture lies under the bar
  System::Call 'user32::CreateWindowExW(i 0, w "STATIC", w "กำลังติดตั้ง", i 0x5400000E, i 0, i 0, i $W, i $H, p $Dialog, p 0, p 0, p 0) p .s'
  Pop $Pic
  System::Call 'user32::LoadImageW(p 0, w "$PLUGINSDIR\work.bmp", i 0, i 0, i 0, i 0x10) p .s'
  Pop $Image
  SendMessage $Pic ${STM_SETIMAGE} ${IMAGE_BITMAP} $Image
  System::Call 'user32::SetWindowPos(p $Pic, p 1, i 0, i 0, i 0, i 0, i 0x13)'
FunctionEnd

Function DonePage
  !insertmacro PICTURE done "เปิดโปรแกรม"
FunctionEnd
Function DoneGo
  ${NSD_KillTimer} Hover
  Exec '"${EXE}"'
FunctionEnd

!macro CLOSEAPP
  nsExec::Exec `"$SYSDIR\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -NonInteractive -Command "Get-Process | Where-Object { $$_.Path -and $$_.Path.StartsWith('$INSTDIR\', 'OrdinalIgnoreCase') -and $$_.Name -notlike '*Uninstall*' } | Stop-Process -Force"`
  Pop $0
  Sleep 600
!macroend

Section
  !insertmacro CLOSEAPP
  ; an older version goes, whichever way it was installed; settings and the list of files (data) stay
  RMDir /r "$INSTDIR\app.before"
  Rename "$INSTDIR\app" "$INSTDIR\app.before"   ; goes at the end, or stays if it is newer than this and there is no internet
  RMDir /r "$INSTDIR\app"
  RMDir /r "$INSTDIR\app.old"
  RMDir /r "$INSTDIR\update"
  RMDir /r "$INSTDIR\venv"
  RMDir /r "$INSTDIR\python"
  SetOutPath $INSTDIR
  File /r "${STAGE}/*.*"
  SetOutPath "$INSTDIR\app"
  CreateShortcut "$DESKTOP\${NAME}.lnk" "${EXE}" "" "${EXE}" 0
  CreateShortcut "$SMPROGRAMS\${NAME}.lnk" "${EXE}" "" "${EXE}" 0
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  WriteRegStr HKCU "${UNKEY}" "DisplayName" "${NAME}"
  WriteRegStr HKCU "${UNKEY}" "DisplayVersion" "${VERSION}"
  WriteRegStr HKCU "${UNKEY}" "Publisher" "Originals Studio"
  WriteRegStr HKCU "${UNKEY}" "DisplayIcon" "${EXE}"
  WriteRegStr HKCU "${UNKEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${UNKEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegStr HKCU "${UNKEY}" "QuietUninstallString" '"$INSTDIR\Uninstall.exe" /S'
  WriteRegDWORD HKCU "${UNKEY}" "NoModify" 1
  WriteRegDWORD HKCU "${UNKEY}" "NoRepair" 1
  WriteRegDWORD HKCU "${UNKEY}" "EstimatedSize" ${KB}
  WriteRegStr HKCU "${APPID}" "DisplayName" "${NAME}"
  WriteRegStr HKCU "${APPID}" "IconUri" "$INSTDIR\app\assets\icon.png"
  ; whatever the day this file was made, what ends up installed is the newest: program and engine
  ${IfNot} ${Silent}
    GetDlgItem $1 $Dialog 1004   ; how long is not known: the bar runs instead of standing still
    System::Call 'user32::GetWindowLongPtrW(p r1, i -16) p .r2'
    IntOp $2 $2 | 8
    System::Call 'user32::SetWindowLongPtrW(p r1, i -16, p r2)'
    SendMessage $1 0x40A 1 30
  ${EndIf}
  SetOutPath $INSTDIR
  nsExec::Exec /TIMEOUT=300000 '"${EXE}" -m loader --newest'
  Pop $0
  SetOutPath "$INSTDIR\app"
  ; the window needs WebView2: part of Windows 11 and of an updated Windows 10. Without it the app opens in the browser instead.
  ReadRegStr $0 HKLM "SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}" "pv"
  ReadRegStr $1 HKCU "Software\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}" "pv"
  ${If} "$0$1" == ""
  ${AndIfNot} ${Silent}
    nsExec::Exec /TIMEOUT=180000 `"$SYSDIR\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -NonInteractive -Command "[Net.ServicePointManager]::SecurityProtocol=3072; $$f='$PLUGINSDIR\wv2.exe'; (New-Object Net.WebClient).DownloadFile('https://go.microsoft.com/fwlink/p/?LinkId=2124703',$$f); if((Get-AuthenticodeSignature $$f).Status -eq 'Valid'){ Start-Process $$f '/silent /install' -Wait }"`
    Pop $0
  ${EndIf}
SectionEnd

Function un.onInit
  ${IfNot} ${Silent}
    MessageBox MB_YESNO|MB_ICONQUESTION "ลบ ${NAME} ออกจากเครื่องนี้?$\r$\n$\r$\nไฟล์ที่โหลดไว้แล้วจะยังอยู่ครบ การตั้งค่าและรายการในโปรแกรมจะถูกลบ" IDYES +2
    Abort
    StrCpy $Over ask
    SetSilent silent
  ${EndIf}
FunctionEnd

Section Uninstall
  !insertmacro CLOSEAPP
  SetOutPath $TEMP
  RMDir /r "$INSTDIR\app"
  RMDir /r "$INSTDIR\app.old"
  RMDir /r "$INSTDIR\app.before"
  RMDir /r "$INSTDIR\update"
  RMDir /r "$INSTDIR\venv"
  RMDir /r "$INSTDIR\python"
  RMDir /r "$INSTDIR\bin"
  ; the separator, if it was moved to another drive: only the folder the program made there
  ClearErrors
  FileOpen $0 "$INSTDIR\data\separator-place.txt" r
  ${IfNot} ${Errors}
    FileReadUTF16LE $0 $1
    FileClose $0
    StrCpy $2 $1 "" -33
    ${If} $2 == "\Universal Downloader - Separator"
      RMDir /r "$1"
    ${EndIf}
  ${EndIf}
  RMDir /r "$INSTDIR\data"
  Delete "$INSTDIR\Uninstall.exe"
  RMDir "$INSTDIR"
  Delete "$DESKTOP\${NAME}.lnk"
  Delete "$SMPROGRAMS\${NAME}.lnk"
  DeleteRegKey HKCU "${UNKEY}"
  DeleteRegKey HKCU "${APPID}"
  ${If} $Over == ask
    MessageBox MB_OK "ลบโปรแกรมเรียบร้อยแล้ว"
  ${EndIf}
SectionEnd
