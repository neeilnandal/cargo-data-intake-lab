<#
.SYNOPSIS
Builds the IAM inventory snapshot that the iam_lifecycle rule pack reads.

.DESCRIPTION
Reads a component register and raw sign-in events (both CSV), counts usage
per component, and writes one inventory row per component:

  active_users_90d       distinct users with a sign-in in the last 90 days
                         (0 to 89 days before AsOf)
  active_users_prev_90d  distinct users 90 to 179 days before AsOf
  dependent_apps         distinct apps with a sign-in in the last 90 days
  as_of                  AsOf as yyyy-MM-dd

Every column of the register is kept as it is. Components with no sign-ins get 0.
The Python reference is aggregate_signins() in integritygate/samples_iam.py;
the Pester tests check that both produce the same snapshot.

Synthetic data only. Read-only: it never connects to a live system.

.EXAMPLE
./collector/Export-IamInventory.ps1 -ComponentsPath ./data/iam/components_wk2.csv `
    -SigninsPath ./data/iam/signins_wk2.csv -AsOf 2026-11-27 -OutPath ./inventory.csv
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory)]
    [string]$ComponentsPath,

    [Parameter(Mandatory)]
    [string]$SigninsPath,

    [Parameter(Mandatory)]
    [datetime]$AsOf,

    [string]$OutPath
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

foreach ($path in $ComponentsPath, $SigninsPath) {
    if (-not (Test-Path -Path $path)) {
        throw "Input not found: $path"
    }
}

$components = @(Import-Csv -Path $ComponentsPath)
$signins    = @(Import-Csv -Path $SigninsPath)

# Sort each sign-in into a 90-day window by its age in days.
# now = 0..89 days before AsOf; before = 90..179. The windows touch but never overlap.
$now    = @($signins | Where-Object { ($AsOf.Date - [datetime]$_.signin_date).Days -ge 0  -and ($AsOf.Date - [datetime]$_.signin_date).Days -le 89 })
$before = @($signins | Where-Object { ($AsOf.Date - [datetime]$_.signin_date).Days -ge 90 -and ($AsOf.Date - [datetime]$_.signin_date).Days -le 179 })

# Walk the register in order, so every component gets a row (0 when it has no sign-ins).
$inventory = @(foreach ($component in $components) {
    $id          = $component.component_id
    $nowSlips    = @($now    | Where-Object component_id -eq $id)
    $beforeSlips = @($before | Where-Object component_id -eq $id)

    $row = [ordered]@{}
    foreach ($column in $component.PSObject.Properties) { $row[$column.Name] = $column.Value }

    $row['active_users_90d']      = @($nowSlips    | Select-Object -ExpandProperty user_id -Unique).Count
    $row['active_users_prev_90d'] = @($beforeSlips | Select-Object -ExpandProperty user_id -Unique).Count
    $row['dependent_apps']        = @($nowSlips    | Select-Object -ExpandProperty app_id  -Unique).Count
    $row['as_of']                 = $AsOf.ToString('yyyy-MM-dd')

    [pscustomobject]$row
})

if ($OutPath) {
    $inventory | Export-Csv -Path $OutPath -NoTypeInformation -UseQuotes AsNeeded
}

$inventory
