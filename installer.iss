; Bộ cài Shopee Plus Miễn Phí (Inno Setup 6)
; Cài cho người dùng hiện tại (không cần quyền Administrator),
; luôn tạo biểu tượng ngoài Desktop, có mục trong Start Menu và gỡ cài đặt.
; Biên dịch: ISCC.exe installer.iss  ->  Output\ShopeePlusFree-Setup.exe

#define MyAppName "Shopee Plus Miễn Phí"
#define MyAppVersion "1.0.0"
#define MyAppPublisher "Shopee Plus Miễn Phí"
#define MyAppExeName "ShopeePlusFree.exe"

[Setup]
; AppId cố định để cài bản mới chép đè bản cũ, không phát sinh nhiều app.
AppId={{8F4B2C6A-7D31-4E5B-9A20-5C1D2E3F4A5B}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={localappdata}\Programs\ShopeePlusFree
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=Output
OutputBaseFilename=ShopeePlusFree-Setup
SetupIconFile=app.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
; Đóng app đang chạy trước khi chép đè khi cập nhật
CloseApplications=yes
RestartApplications=no

[Languages]
; Inno Setup bản chuẩn không kèm tiếng Việt; dùng tiếng Anh cho trình cài.
; Giao diện phần mềm vẫn hoàn toàn tiếng Việt.
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
; Không có ô chọn: biểu tượng Desktop luôn được tạo (xem mục [Icons]).

[Files]
Source: "dist\{#MyAppExeName}"; DestDir: "{app}"; Flags: ignoreversion
Source: "README.md"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\{#MyAppExeName}"
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\{#MyAppExeName}"
Name: "{autoprograms}\Gỡ cài đặt {#MyAppName}"; Filename: "{uninstallexe}"

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Mở {#MyAppName} ngay"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; Chỉ xóa file chương trình; dữ liệu trong %APPDATA%\ShopeePlusFree được giữ lại
; để cài lại không mất dữ liệu. Người dùng tự xóa thư mục đó nếu muốn xóa hẳn.
Type: files; Name: "{app}\{#MyAppExeName}"
