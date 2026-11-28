<#
.SYNOPSIS
  Extract and build the nine parked Arena layouts, one Unity build at a time.
.DESCRIPTION
  Skips maps whose build outputs already pass validate_port. Existing extraction packages are reused. An incomplete extraction
  directory is never overwritten. -Rebuild rebuilds bundles from complete existing packages.
  -Stage is reserved and refused: the release distribution contains only the released maps (Equator, Bay5, AirPit, Bowl and Iceberg).
  AirPit (arena_airpit) is not built here any more (PLAN-AIRPIT item 8): this runner derives the package as work/extract/<stem>,
  which for airpit is the superseded Arena 0.5.4 spike package. AirPit is built from work/extract/airpit-native-v9 (Arena 0.6.0; v9 = v8 + the crates under the tarp, v8 = v7 + the rest of the furnished hall)
  with an explicit -PackageDir through tools/build_all.ps1; see docs/progress/airpit-release.md.
  Bowl (arena_bowl) is not built here either (PLAN-BOWL item 8, 2026-10-18): work/extract/bowl is the superseded Arena 0.5.4
  spike package and work/build/bowl is the U1 output directory, which this runner would overwrite with the spike. Bowl is built
  from work/extract/bowl-native-v2 with an explicit -PackageDir through tools/build_all.ps1 -FullMap; see docs/progress/bowl-release.md.
  Iceberg (arena_iceberg) is not built here either (PLAN-ICEBERG item 4, 2026-10-30): work/extract/iceberg is the superseded Arena
  0.5.4 spike package (its build moved to work/build/iceberg-spike-20260915). Iceberg is built from work/extract/iceberg-native-v<N>
  with an explicit -PackageDir through tools/build_all.ps1 -FullMap; see docs/progress/iceberg-release.md.
  Autoservice (arena_autoservice) is not built here either (PLAN-AUTOSERVICE item 1, 2026-11-08): work/extract/autoservice is the superseded Arena 0.5.4
  spike package and work/build/autoservice is the U1 output directory (the spike build moved to work/build/autoservice-spike-20260915). Autoservice is built
  from work/extract/autoservice-native-v<N> with an explicit -PackageDir through tools/build_all.ps1 -FullMap; see docs/progress/autoservice-release.md.
  Yard (arena_yard) is not built here either (PLAN-YARD item 1, 2026-11-20): work/extract/yard is the superseded Arena 0.5.4 spike package and
  work/build/yard is the U1 output directory (the spike build moved to work/build/yard-spike-20260915). Yard is built from work/extract/yard-native-v<N>
  with an explicit -PackageDir through tools/build_all.ps1 -FullMap; see docs/PLAN-YARD.md and docs/progress/yard-release.md.
  Railway Station (arena_railwaystation) is not built here either (release 1.0.0 Phase A, 2026-11-28): work/extract/railwaystation is the superseded Arena 0.5.4 spike package
  and work/build/railwaystation is the U1 output directory (both spike folders moved to *-spike-20260915). Railway Station is built from work/extract/railwaystation-native-v<N>
  with an explicit -PackageDir through tools/build_all.ps1 -FullMap; see docs/progress/railwaystation-release.md.
  This script does not deploy to the live SPT installation.
.EXAMPLE
  .\tools\build_remaining.ps1
.EXAMPLE
  .\tools\build_remaining.ps1 -Maps airpit2,factory -Rebuild
.EXAMPLE
  .\tools\build_remaining.ps1 -Stage
#>
[CmdletBinding()]
param(
    [string[]]$Maps = @('airpit2','factory','custom','shoreline','woods'),
    [ValidateRange(1,86400)][int]$ReproTimeoutSeconds = 1800,
    [switch]$Rebuild,
    [switch]$Stage
)
$ErrorActionPreference = 'Stop'
if ($Stage) { throw 'Additional maps are parked. -Stage cannot write them into the release (Equator, Bay5, AirPit, Bowl, Iceberg); omit -Stage to retain development builds in work/.' }
$repo = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$allMaps = @('airpit2','factory','custom','shoreline','woods')
if (-not $Maps.Count -or (@($Maps | Sort-Object -Unique).Count -ne $Maps.Count)) { throw 'Specify a nonempty unique map list.' }
if ($Maps -ccontains 'airpit') { throw 'airpit is no longer built by this runner: it would use the superseded Arena 0.5.4 package work/extract/airpit. Build it from work/extract/airpit-native-v8 with an explicit -PackageDir through tools/build_all.ps1 (docs/progress/airpit-release.md).' }
if ($Maps -ccontains 'bowl') { throw 'bowl is no longer built by this runner: it would use the superseded Arena 0.5.4 package work/extract/bowl and overwrite work/build/bowl. Build it from work/extract/bowl-native-v2 with an explicit -PackageDir and -FullMap through tools/build_all.ps1 (docs/progress/bowl-release.md).' }
if ($Maps -ccontains 'iceberg') { throw 'iceberg is no longer built by this runner: it would use the superseded Arena 0.5.4 package work/extract/iceberg. Build it from work/extract/iceberg-native-v2 with an explicit -PackageDir and -FullMap through tools/build_all.ps1 (docs/progress/iceberg-release.md).' }
if ($Maps -ccontains 'autoservice') { throw 'autoservice is no longer built by this runner: it would use the superseded Arena 0.5.4 spike package work/extract/autoservice and overwrite work/build/autoservice. Build it from work/extract/autoservice-native-v<N> with an explicit -PackageDir and -FullMap through tools/build_all.ps1 (docs/PLAN-AUTOSERVICE.md, docs/progress/autoservice-release.md).' }
if ($Maps -ccontains 'yard') { throw 'yard is no longer built by this runner: it would use the superseded Arena 0.5.4 spike package work/extract/yard and overwrite work/build/yard. Build it from work/extract/yard-native-v<N> with an explicit -PackageDir and -FullMap through tools/build_all.ps1 (docs/PLAN-YARD.md, docs/progress/yard-release.md).' }
if ($Maps -ccontains 'prison') { throw 'prison is no longer built by this runner: it would use the superseded Arena 0.5.4 spike package work/extract/prison and overwrite work/build/prison. Build it from work/extract/prison-native-v<N> with an explicit -PackageDir and -FullMap through tools/build_all.ps1 (docs/progress/prison-release.md).' }
if ($Maps -ccontains 'railwaystation') { throw 'railwaystation is no longer built by this runner: it would use the superseded Arena 0.5.4 spike package work/extract/railwaystation and overwrite work/build/railwaystation. Build it from work/extract/railwaystation-native-v<N> with an explicit -PackageDir and -FullMap through tools/build_all.ps1 (docs/progress/railwaystation-release.md).' }
foreach ($stem in $Maps) { if ($stem -cnotin $allMaps) { throw "Unknown additional map: $stem" } }

Push-Location -LiteralPath $repo
try {
    New-Item -ItemType Directory -Force -Path 'work/logs/remaining-maps' | Out-Null
    foreach ($stem in $Maps) {
        $log = "work/logs/remaining-maps/$stem-pipeline.log"
        if (-not $Rebuild -and (Test-Path -LiteralPath "work/build/$stem/unity-run.json")) {
            & python -u tools/validate/validate_port.py --map $stem *>> $log
            if ($LASTEXITCODE -eq 0) { Write-Output "PORT_RESUMED $stem"; continue }
        }
        Write-Output "PORT_START $stem $(Get-Date -Format o)"
        $package = "work/extract/$stem"
        if (-not (Test-Path -LiteralPath "$package/manifest.json")) {
            if ((Test-Path -LiteralPath $package) -and (Get-ChildItem -LiteralPath $package -Force | Select-Object -First 1)) {
                throw "Incomplete extraction at $package. Inspect and archive that exact directory before retrying."
            }
            & python -u -B tools/extract/extract_map.py --plan "tools/extract/plans/$stem.json" --output $package *> $log
            if ($LASTEXITCODE -ne 0) { throw "Extraction failed for $stem; see $log" }
        }
        & pwsh -NoProfile -File tools/build_all.ps1 -MapKey "arena_$stem" -PackageDir "$repo/$package" `
            -OutputDir "$repo/work/build/$stem" -FullMap -ReproTimeoutSeconds $ReproTimeoutSeconds *>> $log
        if ($LASTEXITCODE -ne 0) { throw "Build/validation failed for $stem; see $log" }
        & python -u tools/validate/validate_port.py --map $stem *>> $log
        if ($LASTEXITCODE -ne 0) { throw "Build output validation failed for $stem; see $log" }
        Write-Output "PORT_COMPLETE $stem $(Get-Date -Format o)"
    }
} finally {
    Pop-Location
}
