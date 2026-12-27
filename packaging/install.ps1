# DOVIA user-level installer for Windows (PowerShell, no admin required).
# Data pengguna (%USERPROFILE%\.dovia) tidak dihapus saat uninstall kecuali -PurgeData.
# Folder launcher ditambahkan ke PATH pengguna secara idempotent agar `dovia`
# dapat langsung dijalankan dari cmd/PowerShell baru.
param(
  [string]$Wheel = "",
  [string]$Prefix = "$env:LOCALAPPDATA\DOVIA",
  [switch]$Uninstall,
  [switch]$PurgeData
)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$LauncherMark = "# DOVIA_LAUNCHER"
$DataDir = if ($env:DOVIA_DATA_DIR) { $env:DOVIA_DATA_DIR } else { Join-Path $env:USERPROFILE ".dovia" }
$BinDir = Join-Path $Prefix "bin"
$Launcher = Join-Path $BinDir "dovia.cmd"

function Broadcast-EnvironmentChange {
  try {
    if (-not ("Win32.NativeMethods" -as [type])) {
      Add-Type -Namespace Win32 -Name NativeMethods -MemberDefinition @'
[DllImport("user32.dll", SetLastError = true, CharSet = CharSet.Auto)]
public static extern IntPtr SendMessageTimeout(IntPtr hWnd, uint Msg, UIntPtr wParam, string lParam, uint fuFlags, uint uTimeout, out UIntPtr lpdwResult);
'@
    }
    $result = [UIntPtr]::Zero
    [Win32.NativeMethods]::SendMessageTimeout([IntPtr]0xffff, 0x001A, [UIntPtr]::Zero, "Environment", 2, 5000, [ref]$result) | Out-Null
  } catch {}
}

function Add-UserPath {
  param([string]$Dir)
  $normalized = $Dir.TrimEnd('\')
  $current = [Environment]::GetEnvironmentVariable("Path", "User")
  $entries = New-Object System.Collections.Generic.List[string]
  if ($current) {
    foreach ($part in ($current -split ';')) {
      if ($part.Trim() -ne '') { $entries.Add($part.Trim()) }
    }
  }
  foreach ($entry in $entries) {
    if ($entry.TrimEnd('\') -ieq $normalized) { return $false }
  }
  $entries.Add($Dir)
  [Environment]::SetEnvironmentVariable("Path", ($entries -join ';'), "User")
  return $true
}

function Remove-UserPath {
  param([string]$Dir)
  $normalized = $Dir.TrimEnd('\')
  $current = [Environment]::GetEnvironmentVariable("Path", "User")
  if (-not $current) { return $false }
  $entries = New-Object System.Collections.Generic.List[string]
  $removed = $false
  foreach ($part in ($current -split ';')) {
    $trimmed = $part.Trim()
    if ($trimmed -eq '') { continue }
    if ($trimmed.TrimEnd('\') -ieq $normalized) {
      $removed = $true
    } else {
      $entries.Add($trimmed)
    }
  }
  if ($removed) {
    [Environment]::SetEnvironmentVariable("Path", ($entries -join ';'), "User")
  }
  return $removed
}

if ($Uninstall) {
  if (Test-Path $Launcher) {
    if ((Get-Content $Launcher -Raw) -match [regex]::Escape($LauncherMark)) {
      Remove-Item $Launcher -Force
      Write-Host "Launcher dihapus: $Launcher"
    } else {
      Write-Host "Melewati $Launcher (bukan launcher DOVIA)."
    }
  }
  if (Remove-UserPath $BinDir) {
    Broadcast-EnvironmentChange
    Write-Host "PATH pengguna diperbarui: $BinDir dihapus"
  }
  if (Test-Path $Prefix) { Remove-Item $Prefix -Recurse -Force; Write-Host "Aplikasi dihapus: $Prefix" }
  if ($PurgeData) {
    $answer = Read-Host "Hapus permanen data pengguna di $DataDir? [y/N]"
    if ($answer -match '^[Yy]$') { Remove-Item $DataDir -Recurse -Force; Write-Host "Data dihapus: $DataDir" }
    else { Write-Host "Data pengguna dipertahankan." }
  } else {
    Write-Host "Data pengguna dipertahankan: $DataDir (gunakan -PurgeData untuk menghapus)."
  }
  exit 0
}

if (-not (Get-Command python -ErrorAction SilentlyContinue)) { throw "Python 3.11+ diperlukan." }
if (-not $Wheel) {
  $candidates = Get-ChildItem (Join-Path $Root "dist") -Filter "dovia-*.whl" -ErrorAction SilentlyContinue | Sort-Object Name -Descending
  if ($candidates) { $Target = $candidates[0].FullName } else { $Target = $Root }
} else { $Target = (Resolve-Path $Wheel).Path }

New-Item -ItemType Directory -Force -Path $Prefix, $BinDir | Out-Null
$Venv = Join-Path $Prefix "venv"
if (-not (Test-Path (Join-Path $Venv "Scripts\python.exe"))) {
  & python -m venv $Venv
  if ($LASTEXITCODE -ne 0) { throw "Gagal membuat virtual environment di $Venv." }
}
$VenvPy = Join-Path $Venv "Scripts\python.exe"
& $VenvPy -m pip install --quiet --upgrade pip | Out-Null
if ($LASTEXITCODE -ne 0) { throw "Gagal memperbarui pip." }
& $VenvPy -m pip install --quiet --upgrade $Target
if ($LASTEXITCODE -ne 0) { throw "Gagal memasang $Target." }
# Reinstall payload even when version is unchanged (refresh bundled frontend/migrations).
& $VenvPy -m pip install --quiet --force-reinstall --no-deps $Target
if ($LASTEXITCODE -ne 0) { throw "Gagal memasang ulang payload DOVIA." }

if ((Test-Path $Launcher) -and ((Get-Content $Launcher -Raw) -notmatch [regex]::Escape($LauncherMark))) {
  throw "Menolak menimpa launcher non-DOVIA: $Launcher"
}
$Exe = Join-Path $Venv "Scripts\dovia.exe"
Set-Content -Path $Launcher -Encoding ascii -Value @(
  "@echo off",
  "rem $LauncherMark",
  "`"$Exe`" %*"
)
$PathChanged = Add-UserPath $BinDir
if ($PathChanged) { Broadcast-EnvironmentChange }
Write-Host "DOVIA terpasang."
Write-Host "  App      : $Prefix"
Write-Host "  Launcher : $Launcher"
Write-Host "  Data     : $DataDir (tidak diubah oleh installer)"
if ($PathChanged) {
  Write-Host "  PATH     : $BinDir ditambahkan ke PATH pengguna"
  Write-Host "Langkah  : buka Command Prompt/PowerShell baru, lalu jalankan: dovia doctor; dovia start"
} else {
  Write-Host "  PATH     : $BinDir sudah ada di PATH pengguna"
  Write-Host "Jalankan : dovia doctor; dovia start (buka terminal baru bila PATH belum aktif)"
}
