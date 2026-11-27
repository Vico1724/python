#Requires -Version 7.2
<#
.SYNOPSIS
  Retour à une version précédente de la montée (route, décor et table ensemble), ou liste des versions gardées.
  Depuis le 27/11/2026 (mode ajout), les versions sont rangées par pc\scripts\5_installer.ps1 dans <atelier>\versions\
  (ceyreste_v1, ceyreste_v2, …) : ce script n'est plus qu'un raccourci vers 5_installer.ps1 -Version. JAMAIS EXÉCUTÉ.
  (L'ancienne version de ce script, reprise du Grand Caunet, listait les versions du décor du Grand Caunet : sans objet ici.)

.EXAMPLE
  pwsh -ExecutionPolicy Bypass -File pc\etape2_unreal\scripts_pc\choisir_decor.ps1                 (liste)
  pwsh -ExecutionPolicy Bypass -File pc\etape2_unreal\scripts_pc\choisir_decor.ps1 -Decor ceyreste_v1 -Oui
#>
param([string]$Decor, [string]$Jeu, [string]$Travail, [switch]$Oui)
. "$PSScriptRoot\..\..\scripts\commun.ps1"
if (-not $Travail) { $Travail = $script:TravailParDefaut }
$versions = Join-Path $Travail 'versions'
if (-not $Decor) {
    Get-ChildItem $versions -Directory -ErrorAction SilentlyContinue | Sort-Object Name | ForEach-Object {
        $v = Join-Path $_.FullName 'version.json'
        $i = if (Test-Path $v) { Get-Content $v -Raw | ConvertFrom-Json } else { $null }
        "{0,-16} {1,-20} table {2,-9} {3}" -f $_.Name, $i.date, $i.table, $(if ($i.installee) { 'installée une fois au moins' } else { 'jamais installée' })
    }
    exit 0
}
$a = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', (Join-Path $PSScriptRoot '..\..\scripts\5_installer.ps1'), '-Version', $Decor)
if ($Jeu) { $a += @('-Jeu', $Jeu) }
if ($Travail) { $a += @('-Travail', $Travail) }
if ($Oui) { $a += '-Oui' }
pwsh @a
exit $LASTEXITCODE
