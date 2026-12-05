; Synthetic Inno Setup fixture. It is parsed as text and never compiled or run.
[Setup]
AppName=Installer Overwrite
AppVersion=1.0.0
DefaultDirName={autopf}\InstallerOverwrite
DefaultGroupName=Installer Overwrite
PrivilegesRequired=admin
OutputBaseFilename=InstallerOverwriteSetup

[Files]
Source: "dist\InstallerOverwrite.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "config\settings.json"; DestDir: "{app}"; Flags: ignoreversion

[Dirs]
Name: "{app}\data"

[UninstallDelete]
Type: filesandordirs; Name: "{app}\data"
