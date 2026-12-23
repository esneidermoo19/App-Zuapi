; Instalador de Zuapi para el usuario actual (no pide permisos de administrador).
Unicode true
!include "MUI2.nsh"

!define VERSION "1.0.0"
!define UNINSTALL_KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\Zuapi"

Name "Zuapi"
OutFile "build/Zuapi-Setup.exe"
InstallDir "$LOCALAPPDATA\Programs\Zuapi"
RequestExecutionLevel user
SetCompressor /SOLID lzma

VIProductVersion "${VERSION}.0"
VIAddVersionKey "ProductName" "Zuapi"
VIAddVersionKey "FileDescription" "Instalador de Zuapi"
VIAddVersionKey "FileVersion" "${VERSION}"
VIAddVersionKey "LegalCopyright" "Zuapi"

!define MUI_ICON "build/zuapi.ico"
!define MUI_UNICON "build/zuapi.ico"
!define MUI_FINISHPAGE_RUN "$INSTDIR\Zuapi.exe"
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "Spanish"

Section "Zuapi"
  SetOutPath "$INSTDIR"
  File "build/Zuapi.exe"
  WriteUninstaller "$INSTDIR\Desinstalar.exe"
  CreateShortcut "$SMPROGRAMS\Zuapi.lnk" "$INSTDIR\Zuapi.exe"
  CreateShortcut "$DESKTOP\Zuapi.lnk" "$INSTDIR\Zuapi.exe"
  WriteRegStr HKCU "${UNINSTALL_KEY}" "DisplayName" "Zuapi"
  WriteRegStr HKCU "${UNINSTALL_KEY}" "DisplayVersion" "${VERSION}"
  WriteRegStr HKCU "${UNINSTALL_KEY}" "Publisher" "Zuapi"
  WriteRegStr HKCU "${UNINSTALL_KEY}" "DisplayIcon" "$INSTDIR\Zuapi.exe"
  WriteRegStr HKCU "${UNINSTALL_KEY}" "UninstallString" '"$INSTDIR\Desinstalar.exe"'
  WriteRegStr HKCU "${UNINSTALL_KEY}" "QuietUninstallString" '"$INSTDIR\Desinstalar.exe" /S'
  WriteRegDWORD HKCU "${UNINSTALL_KEY}" "NoModify" 1
  WriteRegDWORD HKCU "${UNINSTALL_KEY}" "NoRepair" 1
SectionEnd

Section "Uninstall"
  Delete "$SMPROGRAMS\Zuapi.lnk"
  Delete "$DESKTOP\Zuapi.lnk"
  Delete "$INSTDIR\Zuapi.exe"
  Delete "$INSTDIR\Desinstalar.exe"
  RMDir "$INSTDIR"
  RMDir /r "$LOCALAPPDATA\Zuapi\WebView2"
  RMDir "$LOCALAPPDATA\Zuapi"
  DeleteRegKey HKCU "${UNINSTALL_KEY}"
SectionEnd
