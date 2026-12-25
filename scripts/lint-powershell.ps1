# Lint every PowerShell file with a pinned PSScriptAnalyzer, kept in .tools/ (not installed system-wide).
$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"
$Version = "1.25.0"

$root = Split-Path -Parent $PSScriptRoot
$modules = Join-Path $root ".tools/psmodules"
$manifest = Join-Path $modules "PSScriptAnalyzer/$Version/PSScriptAnalyzer.psd1"
if (-not (Test-Path -LiteralPath $manifest)) {
    $null = New-Item -ItemType Directory -Force -Path $modules
    Save-Module -Name PSScriptAnalyzer -RequiredVersion $Version -Path $modules -Repository PSGallery
}
Import-Module $manifest

$files = git -C $root ls-files --cached --others --exclude-standard -- "*.ps1"
$findings = @(foreach ($file in $files) { Invoke-ScriptAnalyzer -Path (Join-Path $root $file) })
if ($findings.Count) {
    $findings | Format-Table -AutoSize -Wrap ScriptName, Line, Severity, RuleName, Message | Out-String -Width 160
    exit 1
}
[Console]::Out.WriteLine("PSScriptAnalyzer $Version`: $(@($files).Count) file(s) clean")
