; Synthetic NSIS script for detection-only behavior. It is never compiled or run.
Name "NsisProject"
OutFile "NsisProjectSetup.exe"
InstallDir "$PROGRAMFILES\NsisProject"
Section
  SetOutPath "$INSTDIR"
  File "dist\NsisProject.exe"
SectionEnd
