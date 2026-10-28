param([string]$EngineRoot = 'C:/Program Files/Epic Games/UE_5.8')
$ErrorActionPreference = 'Stop'
$mapProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$mapEvidence = Join-Path $mapProjectRoot 'Saved/MapImplementation_20261027'
$mapProject = Join-Path $mapProjectRoot 'Action_RogueLike.uproject'
$mapReceipt = @()
function Save-MapReceipt {
    $script:mapReceipt | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath (Join-Path $mapEvidence 'final-process-results.json') -Encoding utf8
}
function Run-MapEditorCheck([string]$Name,[string]$Script) {
    Get-Content -LiteralPath (Join-Path $mapProjectRoot 'Docs/History/작업_기록_검증.md') -TotalCount 7
    $mapExecutable = Join-Path $EngineRoot 'Engine/Binaries/Win64/UnrealEditor.exe'
    $mapArgs = '"{0}" /Engine/Maps/Entry -ExecutePythonScript="{1}" -unattended -nop4 -nosound -nosplash -NullRHI -abslog="{2}"' -f $mapProject,(Join-Path $PSScriptRoot $Script),(Join-Path $mapEvidence ($Name+'.log'))
    $mapProcess = Start-Process -FilePath $mapExecutable -ArgumentList $mapArgs -WindowStyle Hidden -Wait -PassThru
    $script:mapReceipt += [pscustomobject]@{stage=$Name;exitCode=$mapProcess.ExitCode}
    Save-MapReceipt
    if ($mapProcess.ExitCode -ne 0) { throw "$Name exited with $($mapProcess.ExitCode)" }
}
Push-Location $mapProjectRoot
try {
    foreach ($mapTarget in @('Action_RogueLikeEditor','Action_RogueLike')) {
        Get-Content -LiteralPath 'Docs/History/작업_기록_검증.md' -TotalCount 7
        $mapBuildLog = if ($mapTarget.EndsWith('Editor')) { 'build-editor-final.log' } else { 'build-game-final.log' }
        & (Join-Path $EngineRoot 'Engine/Build/BatchFiles/Build.bat') $mapTarget Win64 Development $mapProject -WaitMutex -NoHotReloadFromIDE | Tee-Object -FilePath (Join-Path $mapEvidence $mapBuildLog)
        $script:mapReceipt += [pscustomobject]@{stage=$mapTarget;exitCode=$LASTEXITCODE}
        Save-MapReceipt
        if ($LASTEXITCODE -ne 0) { throw "$mapTarget build failed" }
    }
    Run-MapEditorCheck 'contracts-pie' 'test_map_contracts_pie.py'
    Run-MapEditorCheck 'runtime-pie' 'test_room_runtime_pie.py'
    Run-MapEditorCheck 'movement-pie' 'test_map_movement_pie.py'
    Get-Content -LiteralPath 'Docs/History/작업_기록_검증.md' -TotalCount 7
    $mapAutomationArgs = '"{0}" /Engine/Maps/Entry -unattended -nop4 -NullRHI -nosound -nosplash "-ExecCmds=Automation RunTests AR." "-TestExit=Automation Test Queue Empty" "-ReportExportPath={1}" "-abslog={2}"' -f $mapProject,(Join-Path $mapEvidence 'AutomationFinal'),(Join-Path $mapEvidence 'automation-final.log')
    $mapProcess = Start-Process -FilePath (Join-Path $EngineRoot 'Engine/Binaries/Win64/UnrealEditor-Cmd.exe') -ArgumentList $mapAutomationArgs -WindowStyle Hidden -Wait -PassThru
    $script:mapReceipt += [pscustomobject]@{stage='AR.Automation';exitCode=$mapProcess.ExitCode}
    Save-MapReceipt
    if ($mapProcess.ExitCode -ne 0) { throw "Automation exited with $($mapProcess.ExitCode)" }
    $mapRuntimeResult = Get-Content (Join-Path $mapEvidence 'runtime_pie.json') -Raw | ConvertFrom-Json
    $mapContractResult = Get-Content (Join-Path $mapEvidence 'contracts_pie.json') -Raw | ConvertFrom-Json
    $mapAutomationResult = Get-Content (Join-Path $mapEvidence 'AutomationFinal/index.json') -Raw | ConvertFrom-Json
    $mapMovementResult = Get-Content (Join-Path $mapProjectRoot 'Saved/MapMovement_20261027/maps.json') -Raw | ConvertFrom-Json
    if (!$mapRuntimeResult.success -or !$mapContractResult.success -or !$mapMovementResult.success -or $mapAutomationResult.failed -ne 0) { throw 'A test assertion failed; see evidence JSON' }
    Write-Output ('MAP_FINAL_CHECKS_OK runtime={0} contracts={1} automation={2}' -f $mapRuntimeResult.checks.Count,$mapContractResult.checks.Count,$mapAutomationResult.succeeded)
} finally { Pop-Location }
