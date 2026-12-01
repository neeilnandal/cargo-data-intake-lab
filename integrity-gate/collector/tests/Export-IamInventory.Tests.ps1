# Pester 5. Run from integrity-gate/:  Invoke-Pester ./collector/tests -Output Detailed

BeforeAll {
    $script:Root    = Resolve-Path "$PSScriptRoot/../.."
    $script:Script  = Join-Path $script:Root 'collector/Export-IamInventory.ps1'
    $script:DataDir = Join-Path $script:Root 'data/iam'
}

Describe 'Export-IamInventory' {
    It 'reproduces the Python reference snapshot for week <Week>' -ForEach @(
        @{ Week = 1; AsOf = '2026-11-20' }
        @{ Week = 2; AsOf = '2026-11-27' }
    ) {
        $out = Join-Path $TestDrive "inventory_wk$Week.csv"
        & $script:Script -ComponentsPath (Join-Path $script:DataDir "components_wk$Week.csv") `
                         -SigninsPath (Join-Path $script:DataDir "signins_wk$Week.csv") `
                         -AsOf ([datetime]$AsOf) -OutPath $out | Out-Null

        $expected = @(Import-Csv (Join-Path $script:DataDir "inventory_wk$Week.csv"))
        $actual   = @(Import-Csv $out)
        $actual.Count | Should -Be $expected.Count

        $columns = $expected[0].PSObject.Properties.Name
        for ($i = 0; $i -lt $expected.Count; $i++) {
            foreach ($c in $columns) {
                "$($expected[$i].component_id).$c = $($actual[$i].$c)" |
                    Should -Be "$($expected[$i].component_id).$c = $($expected[$i].$c)"
            }
        }
    }

    It 'gives 0, not empty, for a component with no sign-ins' {
        $rows = & $script:Script -ComponentsPath (Join-Path $script:DataDir 'components_wk2.csv') `
                                 -SigninsPath (Join-Path $script:DataDir 'signins_wk2.csv') `
                                 -AsOf ([datetime]'2026-11-27')
        $ldap = $rows | Where-Object component_id -eq 'LDAP-01'
        [int]$ldap.active_users_90d | Should -Be 0
        "$($ldap.active_users_90d)" | Should -Be '0'
    }

    It 'fails clearly when an input file is missing' {
        { & $script:Script -ComponentsPath 'missing.csv' -SigninsPath 'missing.csv' -AsOf ([datetime]'2026-11-27') } |
            Should -Throw '*Input not found*'
    }
}
