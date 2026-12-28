# YOGO 75 PRO AI Bridge - Windows uninstaller
# 用法: powershell -ExecutionPolicy Bypass -File windows\scripts\uninstall.ps1 [-Purge]
param([switch]$Purge)

$ErrorActionPreference = 'Continue'
$installRoot = Join-Path $env:LOCALAPPDATA 'Programs\Yogo75AIBridge'
$app = Join-Path $installRoot 'app'
$dataDir = Join-Path $env:LOCALAPPDATA 'YogoAIBridge'
$logsDir = Join-Path $dataDir 'logs'

function Stop-YogoProcess([string]$pidFile, [string]$match) {
    if (-not (Test-Path $pidFile)) { return }
    try {
        $raw = (Get-Content $pidFile -Raw -ErrorAction Stop).Trim()
        if ($raw.StartsWith('{')) {
            $procId = [int]((ConvertFrom-Json $raw).pid)
        } else {
            $procId = [int]$raw
        }
        $proc = Get-CimInstance Win32_Process -Filter "ProcessId=$procId" -ErrorAction SilentlyContinue
        if ($proc -and $proc.CommandLine -and $proc.CommandLine -like "*$match*") {
            Stop-Process -Id $procId -Force -ErrorAction SilentlyContinue
            Write-Host "已停止进程 PID=$procId"
        }
    } catch { }
}

Stop-YogoProcess (Join-Path $logsDir 'YogoAIHub.pid') 'yogo_win\hub.py'
Stop-YogoProcess (Join-Path $dataDir 'bridge-status.json') 'yogo_win\bridge.py'
Stop-YogoProcess (Join-Path $logsDir 'YogoLED.pid') 'yogo_win\led.py'

$startup = [Environment]::GetFolderPath('Startup')
foreach ($name in @('Yogo75AIHub.vbs', 'Yogo75AIBridge.vbs')) {
    $f = Join-Path $startup $name
    if (Test-Path $f) { Remove-Item -Force $f; Write-Host "已移除自启: $name" }
}

if (Test-Path $installRoot) {
    Remove-Item -Recurse -Force $installRoot
    Write-Host "已删除程序目录: $installRoot"
}

if ($Purge) {
    if (Test-Path $dataDir) {
        Remove-Item -Recurse -Force $dataDir
        Write-Host "已删除配置与日志: $dataDir"
    }
} else {
    Write-Host "已保留配置与日志: $dataDir （加 -Purge 可一并删除）"
}

Write-Host '卸载完成。请在浏览器扩展管理页手动移除已加载的 YOGO 75 AI Bridge 扩展，并从 Claude / Antigravity 配置中删除对应的 Hook 条目。'
