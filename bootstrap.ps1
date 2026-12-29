# Install and configure Pi on native Windows. Safe to run again.
# macOS, WSL and Linux use bootstrap.sh. Works with Windows PowerShell 5.1 and PowerShell 7.
[CmdletBinding()]
param(
    [switch]$DryRun,
    [switch]$PinnedPi,
    [string]$Package,
    [string]$Config,
    [switch]$Help,
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$Rest
)

$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"

$PiVersion = "1.12.0"
$RewindSource = "npm:pi-rewind@0.5.1"
$AskSource = "npm:@juicesharp/rpiv-ask-user-question@2.16.0"
$PlanSource = "npm:@narumitw/pi-plan-mode@0.68.0"
$NodeMin = "22.19.0"
$ChezmoiVersion = "2.75.0"
$ChezmoiSha256 = "ff4a64907b5070cc1015e1cd6f038e2b1241a44de9077ec6bf9524504e310870"
$Marker = "managed by pi-code-harness"

$Usage = @"
Usage: .\bootstrap.ps1 [-DryRun] [-PinnedPi] [-Package SOURCE] [-Config FILE]

  -DryRun          show what would be done; change nothing
  -PinnedPi        use Pi $PiVersion even if a newer Pi is already installed
  -Package SOURCE  Pi package to install (default: this clone). A git, URL or
                   npm source must be pinned, e.g. git:github.com/owner/repo@v1.0.0
  -Config FILE     read settings from FILE, one KEY=VALUE per line; nothing in it is
                   run, and a variable already in the environment wins

Environment:
  PI_HARNESS_DATA_DIR  where Pi and tools are kept (default: %LOCALAPPDATA%\pi-code-harness)
  PI_HARNESS_BIN_DIR   where the pi command is written (default: ~\.local\bin)
  PI_HARNESS_RTK       1: shorten command output with rtk (install rtk first); 0: stop

Keys accepted in -Config FILE:
  PI_LMSTUDIO_MODEL, PI_LMSTUDIO_CONTEXT, PI_LMSTUDIO_BASE_URL,
  PI_LMSTUDIO_REMOTE_MODEL, PI_LMSTUDIO_REMOTE_CONTEXT, PI_LMSTUDIO_REMOTE_BASE_URL,
  PI_OPENROUTER_DATA_COLLECTION, PI_HARNESS_RTK
"@

function Write-Info([string]$Message) { [Console]::Out.WriteLine($Message) }
function Write-Note([string]$Message) { [Console]::Error.WriteLine("warning: $Message") }
function Exit-Bootstrap([string]$Message, [int]$Code = 1) {
    [Console]::Error.WriteLine("error: $Message")
    exit $Code
}

function Find-Tool([string]$Name) {
    $found = Get-Command -Name $Name -CommandType Application -ErrorAction SilentlyContinue |
        Select-Object -First 1
    if ($found) { return $found.Source }
    return $null
}

# First line printed by "<program> --version". Errors are not fatal here.
function Get-VersionText([string]$Program) {
    $ErrorActionPreference = "Continue"
    $env:PI_OFFLINE, $previous = "1", $env:PI_OFFLINE
    try { $line = $null | & $Program --version 2>&1 | Select-Object -First 1 }
    finally { $env:PI_OFFLINE = $previous }
    return "$line".Trim()
}

function Test-VersionAtLeast([string]$Version, [string]$Minimum) {
    $parsed = $null
    $number = ($Version.TrimStart("v") -split "-")[0]
    if (-not [version]::TryParse($number, [ref]$parsed)) { return $false }
    return $parsed -ge [version]$Minimum
}

function Test-PinnedSource([string]$Source) {
    if ($Source -match "^(git:|git://|ssh://|https?://)") { return $Source -match "/[^/@]+@[^/]+$" }
    if ($Source -match "^npm:") { return $Source -match "[^:/]@[0-9]" }
    return $true
}

# Settings from a file, read as text: nothing in it is run. The environment wins.
# Returns the variables it set, so that they can be removed from the caller's session.
function Import-Config([string]$Path) {
    if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) { Exit-Bootstrap "cannot read the config file: $Path" 64 }
    $allowed = @(
        "PI_LMSTUDIO_MODEL", "PI_LMSTUDIO_CONTEXT", "PI_LMSTUDIO_BASE_URL",
        "PI_LMSTUDIO_REMOTE_MODEL", "PI_LMSTUDIO_REMOTE_CONTEXT", "PI_LMSTUDIO_REMOTE_BASE_URL",
        "PI_OPENROUTER_DATA_COLLECTION", "PI_HARNESS_RTK")
    $values = @{}
    $number = 0
    foreach ($line in (Get-Content -LiteralPath $Path -Encoding UTF8)) {
        $number++
        if ($line -match '^\s*(#.*)?$') { continue }
        if ($line -cnotmatch '^\s*([A-Z_]+)=(.*)$') { Exit-Bootstrap "$Path line ${number}: expected KEY=VALUE" 64 }
        $key, $value = $Matches[1], $Matches[2]
        if ($allowed -cnotcontains $key) { Exit-Bootstrap "$Path line ${number}: unknown key: $key" 64 }
        if ($values.ContainsKey($key)) { Exit-Bootstrap "$Path line ${number}: $key is set twice" 64 }
        if ($value -match '^"([^"]*)"(\s+#.*)?$' -or $value -match "^'([^']*)'(\s+#.*)?$") { $value = $Matches[1] }
        else { $value = ($value -replace '\s#.*$', '').TrimEnd() }
        $values[$key] = $value
    }
    foreach ($key in $values.Keys) {
        if (Test-Path -LiteralPath "Env:$key") { continue }
        Set-Item -LiteralPath "Env:$key" -Value $values[$key]
        $key
    }
}

# PI_HARNESS_RTK: the marker is what the harness's rtk extension looks for.
function Set-RtkRewrite {
    $agent = Join-Path $HomeDir ".pi/agent"
    $marker = Join-Path $agent "rtk-rewrite"
    if ($env:PI_HARNESS_RTK -eq "1") {
        if ($DryRun) { Write-Info "would turn rtk rewriting on" }
        else {
            $null = New-Item -ItemType Directory -Force -Path $agent
            $null = New-Item -ItemType File -Force -Path $marker
            Write-Info "rtk rewriting is on"
        }
        if (Test-Path -LiteralPath (Join-Path $agent "extensions/rtk.ts")) {
            Write-Note "remove ~/.pi/agent/extensions/rtk.ts (written by rtk init): it rewrites commands before the guard sees them"
        }
    }
    elseif ($env:PI_HARNESS_RTK -eq "0") {
        if ($DryRun) { Write-Info "would turn rtk rewriting off" }
        else {
            if (Test-Path -LiteralPath $marker) { Remove-Item -Force -LiteralPath $marker }
            Write-Info "rtk rewriting is off"
        }
    }
}

function Assert-Prerequisite {
    $missing = @()
    if (-not (Find-Tool "git")) { $missing += "git: https://git-scm.com/download/win" }
    $nodeVersion = ""
    if (Find-Tool "node") { $nodeVersion = (Get-VersionText (Find-Tool "node")).TrimStart("v") }
    if (-not (Test-VersionAtLeast $nodeVersion $NodeMin) -or -not (Find-Tool $NpmName)) {
        $found = if ($nodeVersion) { $nodeVersion } else { "none" }
        $missing += "Node.js $NodeMin or later with npm (found: $found): https://nodejs.org/en/download"
    }
    if (-not (Find-Tool "uv")) { $missing += "uv: https://docs.astral.sh/uv/getting-started/installation/" }
    if ($env:PI_HARNESS_RTK -eq "1" -and -not (Find-Tool "rtk")) {
        $missing += "rtk (PI_HARNESS_RTK=1): https://github.com/rtk-ai/rtk"
    }
    if ($missing.Count) {
        Exit-Bootstrap ("install these first, then run this script again:`n  - " + ($missing -join "`n  - "))
    }
}

function Test-OurFile([string]$Path) {
    return [bool](Select-String -LiteralPath $Path -SimpleMatch $Marker -Quiet -ErrorAction SilentlyContinue)
}

# First pi on PATH that is not one of our launchers.
function Find-OtherPi {
    $names = if ($OnWindows) { @("pi.cmd", "pi.exe", "pi.ps1") } else { @("pi") }
    foreach ($dir in ($env:PATH -split [IO.Path]::PathSeparator)) {
        if (-not $dir) { continue }
        foreach ($name in $names) {
            $candidate = Join-Path $dir $name
            if (-not (Test-Path -LiteralPath $candidate -PathType Leaf)) { continue }
            if ($Launchers -contains $candidate -and (Test-OurFile $candidate)) { continue }
            return $candidate
        }
    }
    return $null
}

# Launcher path and content pairs. Windows gets pi.cmd plus a shim for Git Bash.
function Get-LauncherContent {
    if (-not $OnWindows) {
        $target = Join-Path $ReleaseDir "node_modules/.bin/pi"
        return @{ $Launchers[0] = "#!/bin/sh`n# $Marker`nexec `"$target`" `"`$@`"`n" }
    }
    $target = Join-Path $ReleaseDir "node_modules\.bin\pi.cmd"
    # Keep the variable instead of the profile path: cmd.exe would garble accented user names.
    if ($env:LOCALAPPDATA -and $target.StartsWith($env:LOCALAPPDATA, [StringComparison]::OrdinalIgnoreCase)) {
        $target = "%LOCALAPPDATA%" + $target.Substring($env:LOCALAPPDATA.Length)
    }
    return @{
        $Launchers[0] = "@echo off`r`nrem $Marker`r`n`"$target`" %*`r`n"
        $Launchers[1] = "#!/bin/sh`n# $Marker`nexec `"`$(dirname `"`$0`")/pi.cmd`" `"`$@`"`n"
    }
}

function Save-Launcher {
    $content = Get-LauncherContent
    foreach ($path in $content.Keys) {
        if ((Test-Path -LiteralPath $path) -and [IO.File]::ReadAllText($path) -ceq $content[$path]) { continue }
        if ($DryRun) {
            Write-Info "would write the pi command to $path"
            continue
        }
        $null = New-Item -ItemType Directory -Force -Path $BinDir
        [IO.File]::WriteAllText($path, $content[$path])
        if (-not $OnWindows) { & chmod 755 $path }
    }
}

function Add-PinnedPi {
    $exe = Join-Path $ReleaseDir "node_modules/.bin/$PiName"
    if (Test-Path -LiteralPath $exe) {
        Write-Info "Pi $PiVersion already installed in $ReleaseDir"
        return
    }
    if ($DryRun) {
        Write-Info "would install Pi $PiVersion from the locked dependency list into $ReleaseDir"
        return
    }
    Write-Info "installing Pi $PiVersion into $ReleaseDir"
    $staging = Join-Path $DataDir "pi/staging-$PID"
    try {
        $null = New-Item -ItemType Directory -Force -Path $staging
        Copy-Item -Path (Join-Path $PSScriptRoot "vendor/pi/package*.json") -Destination $staging
        Push-Location $staging
        try {
            # --min-release-age=0: the versions are fixed by the lockfile.
            $null | & $NpmName ci --ignore-scripts --omit=dev --include=optional --min-release-age=0 --no-audit --no-fund
            if ($LASTEXITCODE) { Exit-Bootstrap "npm ci failed (exit $LASTEXITCODE)" }
        }
        finally { Pop-Location }
        $version = Get-VersionText (Join-Path $staging "node_modules/.bin/$PiName")
        if ($version -ne $PiVersion) { Exit-Bootstrap "installed Pi reports '$version', expected $PiVersion" }
        if (Test-Path -LiteralPath $ReleaseDir) { Remove-Item -Recurse -Force -LiteralPath $ReleaseDir }
        Move-Item -LiteralPath $staging -Destination $ReleaseDir
    }
    finally {
        if (Test-Path -LiteralPath $staging) { Remove-Item -Recurse -Force -LiteralPath $staging }
    }
}

# Keeps a recent enough Pi, otherwise installs the pinned one. Returns the pi to use.
function Resolve-Pi([bool]$UsePinned) {
    $other = Find-OtherPi
    $version = ""
    if ($other) { $version = Get-VersionText $other }
    if (-not $UsePinned -and (Test-VersionAtLeast $version $PiVersion)) {
        Write-Info "Pi $version found at ${other}: kept"
        if ($version -ne $PiVersion) {
            Write-Note "Pi $version is newer than the tested $PiVersion; use -PinnedPi to stay on the tested version"
        }
        $script:PiBin = $other
        return
    }
    foreach ($path in $Launchers) {
        if ((Test-Path -LiteralPath $path) -and -not (Test-OurFile $path)) {
            Exit-Bootstrap "$path exists and was not written by this script. Update or remove that Pi, or set PI_HARNESS_BIN_DIR to another folder."
        }
    }
    if ($other) {
        $shown = if ($version) { $version } else { "unknown version" }
        Write-Note "another Pi ($shown) stays at $other; put $BinDir before it on PATH to use Pi $PiVersion"
    }
    Add-PinnedPi
    Save-Launcher
    $script:PiBin = $Launchers[0]
}

# An installed chezmoi, or the pinned release after a checksum check.
function Resolve-Chezmoi {
    $installed = Find-Tool "chezmoi"
    if ($installed) { return $installed }
    if (-not $OnWindows) { Exit-Bootstrap "chezmoi not found; on macOS and Linux use bootstrap.sh" }
    $dest = Join-Path $DataDir "tools/chezmoi-$ChezmoiVersion"
    $exe = Join-Path $dest "chezmoi.exe"
    if (Test-Path -LiteralPath $exe) { return $exe }
    if ($DryRun) {
        [Console]::Out.WriteLine("would download chezmoi $ChezmoiVersion (checksum verified) into $dest")
        return $exe
    }
    $asset = "chezmoi_${ChezmoiVersion}_windows_amd64.zip"
    $staging = Join-Path $DataDir "tools/staging-$PID"
    try {
        $null = New-Item -ItemType Directory -Force -Path $staging, $dest
        $zip = Join-Path $staging $asset
        [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
        Invoke-WebRequest -UseBasicParsing -OutFile $zip -Uri "https://github.com/twpayne/chezmoi/releases/download/v$ChezmoiVersion/$asset"
        if ((Get-FileHash -Algorithm SHA256 -LiteralPath $zip).Hash -ne $ChezmoiSha256) {
            Exit-Bootstrap "checksum mismatch for $asset"
        }
        Expand-Archive -LiteralPath $zip -DestinationPath $staging
        Move-Item -LiteralPath (Join-Path $staging "chezmoi.exe") -Destination $exe
    }
    finally {
        if (Test-Path -LiteralPath $staging) { Remove-Item -Recurse -Force -LiteralPath $staging }
    }
    return $exe
}

# create_ files are only written when absent; modify_ ones (models.json, mcp.json) add what is missing.
function Publish-Configuration([string]$Chezmoi) {
    foreach ($file in (Get-ChildItem -Path (Join-Path $PSScriptRoot "home/private_dot_pi/private_agent/*"))) {
        $name = $file.Name -replace "^.*_private_", ""
        if (-not (Test-Path -LiteralPath (Join-Path $HomeDir ".pi/agent/$name"))) {
            Write-Info "create ~/.pi/agent/$name"
        }
        elseif ($file.Name.StartsWith("modify_")) {
            Write-Info "merge  ~/.pi/agent/$name (adds missing settings only)"
        }
        else { Write-Info "keep   ~/.pi/agent/$name (already exists)" }
    }
    if ($DryRun) { return }
    # Throwaway config and state: an existing chezmoi setup of yours is not touched.
    $scratch = Join-Path ([IO.Path]::GetTempPath()) "pi-code-harness-$PID"
    try {
        $null = New-Item -ItemType Directory -Force -Path $scratch
        $config = Join-Path $scratch "chezmoi.toml"
        $null = New-Item -ItemType File -Force -Path $config
        $null | & $Chezmoi apply --source $PSScriptRoot --destination $HomeDir --config $config `
            --persistent-state (Join-Path $scratch "state.boltdb") --cache (Join-Path $scratch "cache") --no-tty
        if ($LASTEXITCODE) { Exit-Bootstrap "chezmoi apply failed (exit $LASTEXITCODE)" }
    }
    finally {
        if (Test-Path -LiteralPath $scratch) { Remove-Item -Recurse -Force -LiteralPath $scratch }
    }
}

function Add-Package {
    if ($DryRun) {
        Write-Info "would run: pi install $Package, pi install $RewindSource, pi install $AskSource, pi install $PlanSource, then pi list and pi mcp list"
        return
    }
    # Third-party packages, reviewed and pinned: see THIRD_PARTY.md.
    foreach ($arguments in @(@("install", $Package), @("install", $RewindSource), @("install", $AskSource), @("install", $PlanSource), @("list"))) {
        $null | & $PiBin @arguments
        if ($LASTEXITCODE) { Exit-Bootstrap "pi $($arguments -join ' ') failed (exit $LASTEXITCODE)" }
    }
    # A server that cannot be reached now (no network) must not stop the installation.
    $null | & $PiBin mcp list
    if ($LASTEXITCODE) { Write-Warning "an MCP server is not connected: see the list above" }
}

if ($Help) {
    Write-Info $Usage
    exit 0
}
if ($Rest) { Exit-Bootstrap "unknown option: $($Rest -join ' ')`n$Usage" 64 }
if (-not $Package) { $Package = $PSScriptRoot }
if (-not (Test-PinnedSource $Package)) {
    Exit-Bootstrap "package source is not pinned, add @<tag, commit or version>: $Package" 64
}

$OnWindows = $env:OS -eq "Windows_NT"
$HomeDir = if ($OnWindows) { $env:USERPROFILE } else { $env:HOME }
$NpmName = if ($OnWindows) { "npm.cmd" } else { "npm" }
$PiName = if ($OnWindows) { "pi.cmd" } else { "pi" }
$DataDir = if ($env:PI_HARNESS_DATA_DIR) { $env:PI_HARNESS_DATA_DIR }
elseif ($OnWindows) { Join-Path $env:LOCALAPPDATA "pi-code-harness" }
elseif ($env:XDG_DATA_HOME) { Join-Path $env:XDG_DATA_HOME "pi-code-harness" }
else { Join-Path $HomeDir ".local/share/pi-code-harness" }
$BinDir = if ($env:PI_HARNESS_BIN_DIR) { $env:PI_HARNESS_BIN_DIR } else { Join-Path $HomeDir ".local/bin" }
$Launchers = @(Join-Path $BinDir $PiName)
if ($OnWindows) { $Launchers += Join-Path $BinDir "pi" }
$ReleaseDir = Join-Path $DataDir "pi/$PiVersion"
$PiBin = $null

$agentDir = Join-Path $HomeDir ".pi/agent"
if ($env:PI_CODING_AGENT_DIR -and
    [IO.Path]::GetFullPath($env:PI_CODING_AGENT_DIR).TrimEnd("\", "/") -ne [IO.Path]::GetFullPath($agentDir)) {
    Exit-Bootstrap "PI_CODING_AGENT_DIR points to $($env:PI_CODING_AGENT_DIR); this script only configures ~/.pi/agent. Unset it and run again."
}

$fromConfig = @()
try {
    if ($Config) { $fromConfig = @(Import-Config $Config) }
    if ($env:PI_HARNESS_RTK -and $env:PI_HARNESS_RTK -cnotmatch "^[01]$") { Exit-Bootstrap "PI_HARNESS_RTK must be 0 or 1" 64 }
    Assert-Prerequisite
    Resolve-Pi -UsePinned $PinnedPi
    $chezmoi = Resolve-Chezmoi
    Publish-Configuration $chezmoi
    Add-Package
    Set-RtkRewrite
}
finally {
    foreach ($key in $fromConfig) { Remove-Item -LiteralPath "Env:$key" -ErrorAction SilentlyContinue }
}

if ($DryRun) {
    Write-Info "dry run: nothing was changed"
    exit 0
}
Write-Info ""
Write-Info "Done. Models need a key or a local server; this script never asks for or stores a key."
Write-Info "  OpenRouter: run pi then /login, or set OPENROUTER_API_KEY in your environment."
Write-Info "  LM Studio: set PI_LMSTUDIO_MODEL and PI_LMSTUDIO_CONTEXT, then run this script again."
if ($PiBin -eq $Launchers[0] -and ($env:PATH -split [IO.Path]::PathSeparator) -notcontains $BinDir) {
    Write-Info "  Add $BinDir to your PATH to run: pi"
}
exit 0
