$root = [System.IO.Path]::GetFullPath($PSScriptRoot)
$found = Get-CimInstance Win32_Process | Where-Object {
    $_.Name -eq 'python.exe' -and $_.ExecutablePath -and
    $_.ExecutablePath.StartsWith($root, [System.StringComparison]::OrdinalIgnoreCase)
}
if (-not $found) {
    Write-Host 'ChatRoom is not running.'
    exit 0
}
$found | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
Write-Host 'ChatRoom stopped.'
