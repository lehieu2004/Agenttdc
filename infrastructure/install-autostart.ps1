# Cai dat (hoac go bo) tu dong chay start-all.ps1 moi lan dang nhap Windows.
#   Cai dat : powershell -ExecutionPolicy Bypass -File infrastructure\install-autostart.ps1
#   Go bo   : powershell -ExecutionPolicy Bypass -File infrastructure\install-autostart.ps1 -Remove
# Tao loi tat "TDC AI Enterprise - Khoi dong" trong thu muc Startup cua nguoi dung.
param([switch]$Remove)

$startup  = [Environment]::GetFolderPath('Startup')
$shortcut = Join-Path $startup 'TDC AI Enterprise - Khoi dong.lnk'

if ($Remove) {
    if (Test-Path $shortcut) { Remove-Item $shortcut; Write-Host "Da go bo: $shortcut" }
    else { Write-Host 'Chua cai dat, khong co gi de go.' }
    return
}

$script = Join-Path $PSScriptRoot 'start-all.ps1'
$ws = New-Object -ComObject WScript.Shell
$lnk = $ws.CreateShortcut($shortcut)
$lnk.TargetPath       = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
$lnk.Arguments        = "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$script`""
$lnk.WorkingDirectory = Split-Path -Parent $PSScriptRoot
$lnk.WindowStyle      = 7
$lnk.Description      = 'Bat Docker, Backend 8000, Frontend 3000 cho TDC AI Enterprise'
$lnk.Save()
Write-Host "Da cai dat tu chay khi dang nhap: $shortcut"
