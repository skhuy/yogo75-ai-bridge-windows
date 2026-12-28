# YOGO 75 PRO AI Bridge - Windows installer
# 用法: powershell -ExecutionPolicy Bypass -File windows\scripts\install.ps1
param(
    [switch]$NoAutostart,
    [switch]$NoStart,
    [switch]$NoBridge
)

$ErrorActionPreference = 'Stop'
$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$windowsDir = Split-Path -Parent $scriptDir
$repoDir = Split-Path -Parent $windowsDir

function Write-Step([string]$msg) { Write-Host "==> $msg" -ForegroundColor Cyan }

# --- locate Python 3.10+ ----------------------------------------------------
# Make native Python stdout (UTF-8) decode correctly even when the Windows
# user name contains characters outside the legacy ANSI code page.
try { [Console]::OutputEncoding = [System.Text.Encoding]::UTF8 } catch { }
$env:PYTHONUTF8 = '1'
$env:PYTHONIOENCODING = 'utf-8'
$python = $null
$pythonw = $null
try {
    $pyCmd = Get-Command py -ErrorAction SilentlyContinue
    if ($pyCmd) {
        $candidate = & py -3 -c "import sys; print(sys.executable)" 2>$null
        if ($LASTEXITCODE -eq 0 -and $candidate) {
            $path = ($candidate | Select-Object -First 1).Trim()
            if ($path -and (Test-Path -LiteralPath $path)) { $python = $path }
        }
    }
} catch { }
if (-not $python) {
    $cmd = Get-Command python -ErrorAction SilentlyContinue
    if ($cmd -and $cmd.Source -notlike '*WindowsApps*') { $python = $cmd.Source }
}
if (-not $python -or -not (Test-Path -LiteralPath $python)) {
    throw "未找到 Python 3。请先从 https://www.python.org/downloads/windows/ 安装 Python 3.10 或更高版本（勾选 Add python.exe to PATH），然后重新运行本脚本。"
}
$ver = & $python -c "import sys; print('%d.%d' % sys.version_info[:2])"
$verNum = [double]$ver
if ($verNum -lt 3.10) { throw "需要 Python 3.10+，当前为 $ver" }
$pywCandidate = Join-Path (Split-Path -Parent $python) 'pythonw.exe'
if (Test-Path $pywCandidate) { $pythonw = $pywCandidate } else { $pythonw = $python }
Write-Step "Python $ver : $python"

# --- copy application files --------------------------------------------------
$installRoot = Join-Path $env:LOCALAPPDATA 'Programs\Yogo75AIBridge'
$app = Join-Path $installRoot 'app'
$dataDir = Join-Path $env:LOCALAPPDATA 'YogoAIBridge'
$logsDir = Join-Path $dataDir 'logs'

Write-Step "安装到 $app"
New-Item -ItemType Directory -Force -Path $app, $dataDir, $logsDir | Out-Null

# Stop a previously installed hub/bridge before replacing files.
function Stop-OldProcess([string]$pidFile, [string]$match) {
    if (Test-Path $pidFile) {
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
            }
        } catch { }
    }
}
Stop-OldProcess (Join-Path $logsDir 'YogoAIHub.pid') 'yogo_win\hub.py'
Stop-OldProcess (Join-Path $dataDir 'bridge-status.json') 'yogo_win\bridge.py'
Stop-OldProcess (Join-Path $logsDir 'YogoLED.pid') 'yogo_win\led.py'

foreach ($name in @('yogo_win', 'hooks', 'config', 'browser-extension')) {
    $target = Join-Path $app $name
    if (Test-Path $target) { Remove-Item -Recurse -Force $target }
}
Copy-Item -Recurse -Force (Join-Path $windowsDir 'yogo_win') (Join-Path $app 'yogo_win')
if (Test-Path (Join-Path $windowsDir 'hooks')) {
    Copy-Item -Recurse -Force (Join-Path $windowsDir 'hooks') (Join-Path $app 'hooks')
} else {
    New-Item -ItemType Directory -Force -Path (Join-Path $app 'hooks') | Out-Null
}
if (Test-Path (Join-Path $windowsDir 'config')) {
    Copy-Item -Recurse -Force (Join-Path $windowsDir 'config') (Join-Path $app 'config')
}
$extSource = Join-Path $repoDir 'browser-extension'
if (Test-Path $extSource) {
    Copy-Item -Recurse -Force $extSource (Join-Path $app 'browser-extension')
}
if (Test-Path (Join-Path $windowsDir 'README-Windows.md')) {
    Copy-Item -Force (Join-Path $windowsDir 'README-Windows.md') (Join-Path $app 'README-Windows.md')
}
# Drop caches copied from a source checkout.
Get-ChildItem -Path $app -Recurse -Directory -Filter '__pycache__' -ErrorAction SilentlyContinue | Remove-Item -Recurse -Force

# --- first-run config ---------------------------------------------------------
Write-Step '初始化配置（已存在的配置会保留）'
$initOutput = & $python (Join-Path $app 'yogo_win\hub.py') --init-config 2>&1
if ($LASTEXITCODE -ne 0) { throw "初始化配置失败: $initOutput" }
Write-Host $initOutput

# --- launcher scripts ---------------------------------------------------------
New-Item -ItemType Directory -Force -Path (Join-Path $app 'launchers') | Out-Null
$hubVbs = Join-Path $app 'launchers\start-hub.vbs'
$bridgeVbs = Join-Path $app 'launchers\start-bridge.vbs'
$hubScript = Join-Path $app 'yogo_win\hub.py'
$bridgeScript = Join-Path $app 'yogo_win\bridge.py'
@"
Set sh = CreateObject("WScript.Shell")
sh.Run """$pythonw"" ""$hubScript""", 0, False
"@ | Set-Content -Path $hubVbs -Encoding ASCII
@"
Set sh = CreateObject("WScript.Shell")
sh.CurrentDirectory = "$app"
sh.Run """$pythonw"" ""$bridgeScript"" run", 0, False
"@ | Set-Content -Path $bridgeVbs -Encoding ASCII

# CLI wrappers
$ledCmd = Join-Path $app 'yogo-led.cmd'
@"
@echo off
"$python" "$(Join-Path $app 'yogo_win\led.py')" %*
"@ | Set-Content -Path $ledCmd -Encoding ASCII
$hubCmd = Join-Path $app 'start-hub.cmd'
@"
@echo off
start "" "$pythonw" "$hubScript"
"@ | Set-Content -Path $hubCmd -Encoding ASCII
$stopCmd = Join-Path $app 'stop-all.cmd'
@"
@echo off
"$python" "$(Join-Path $app 'yogo_win\stop.py')" %*
"@ | Set-Content -Path $stopCmd -Encoding ASCII
$startBridgeCmd = Join-Path $app 'start-bridge.cmd'
@"
@echo off
start "" "$pythonw" "$bridgeScript" run
"@ | Set-Content -Path $startBridgeCmd -Encoding ASCII
$openCmd = Join-Path $app 'open-console.cmd'
@"
@echo off
start "" "http://127.0.0.1:17575/"
"@ | Set-Content -Path $openCmd -Encoding ASCII

# --- autostart (per-user Startup folder) --------------------------------------
$startup = [Environment]::GetFolderPath('Startup')
if (-not $NoAutostart) {
    Write-Step '注册开机自启（当前用户 Startup 文件夹）'
    Copy-Item -Force $hubVbs (Join-Path $startup 'Yogo75AIHub.vbs')
    if (-not $NoBridge) {
        Copy-Item -Force $bridgeVbs (Join-Path $startup 'Yogo75AIBridge.vbs')
    }
}

# --- start now ------------------------------------------------------------------
if (-not $NoStart) {
    Write-Step '启动本地服务'
    Start-Process -FilePath $pythonw -ArgumentList @($hubScript) -WindowStyle Hidden
    if (-not $NoBridge) {
        Start-Process -FilePath $pythonw -ArgumentList @($bridgeScript, 'run') -WorkingDirectory $app -WindowStyle Hidden
    }
    $ready = $false
    for ($i = 0; $i -lt 40; $i++) {
        try {
            $r = Invoke-RestMethod -Uri 'http://127.0.0.1:17575/health' -TimeoutSec 1
            if ($r.ok) { $ready = $true; break }
        } catch { Start-Sleep -Milliseconds 250 }
    }
    if ($ready) {
        Write-Step '本地总线已就绪'
        Start-Process 'http://127.0.0.1:17575/'
    } else {
        Write-Warning '服务还没就绪，请查看日志: ' + (Join-Path $logsDir 'YogoAIHub.log')
    }
}

Write-Host ''
Write-Host '安装完成！' -ForegroundColor Green
Write-Host "  控制台     : http://127.0.0.1:17575/"
Write-Host "  安装目录   : $app"
Write-Host "  配置与日志 : $dataDir"
Write-Host "  驱动命令   : $ledCmd"
Write-Host ''
Write-Host '接下来（详见控制台“使用与集成”页）：'
Write-Host "  1. 浏览器加载已解压扩展: $app\browser-extension"
Write-Host '  2. 在控制台复制 Claude Code / Antigravity 的 Hook 配置并合并'
Write-Host '  3. 键盘保持 USB 有线或 2.4G 接收器模式，点阵屏才支持实时联动'
Write-Host '  4. 在 ATK HUB 中设置: 上侧键=显示桌面, 下侧键=PRTSC, 旋钮保持默认'
