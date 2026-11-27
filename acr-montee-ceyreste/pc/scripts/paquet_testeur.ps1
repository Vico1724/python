#Requires -Version 7.2
<#
.SYNOPSIS
  Assemble le paquet du testeur : <atelier>\testeur\MonteeCeyreste_<date>_jeu<build>\ et son .zip.
  ÉCRIT LE 27/11/2026 SANS WINDOWS NI LE JEU : JAMAIS EXÉCUTÉ.

  Contenu (rien de ce dossier ne va dans le dépôt : ce sont des fichiers cuits, produits sur le PC) :
    paks\        les 9 fichiers : route physique zz_acrxs_ceyreste_P, décor zz_cey_cey_P, table autonome
                 zz_acrxs_ceyreste_table_9_P (tables DU JEU + la montée au lieu Alsace ; jamais la table commune du
                 directeur, qui cite le Grand Caunet et La Sainte Baume, absents chez le testeur) ;
    INSTALLER.cmd, DESINSTALLER.cmd et les scripts installer_testeur.ps1 / desinstaller_testeur.ps1 (Windows PowerShell
                 5.1 suffit : rien à installer chez le testeur) ;
    NOTICE_TESTEUR.md (copie de docs\NOTICE_TESTEUR.md), paquet.json (version du jeu, empreintes SHA-256, date).
  Refuse si un des 9 fichiers manque, si la table n'a pas été relue conforme (journal de 6_table_asphalte.ps1), ou, avec
  -Depuis, si un fichier est antérieur au début de la construction.

.PARAMETER Depuis   début de la construction (les 9 fichiers doivent être plus récents)
.PARAMETER SansZip  le dossier seulement
#>
param([string]$Travail, [datetime]$Depuis, [switch]$SansZip)
$ErrorActionPreference = 'Stop'
. "$PSScriptRoot\commun.ps1"
if (-not $Travail) { $Travail = $script:TravailParDefaut }
$distRoute = Join-Path (Get-DossierRoute $Travail) 'dist'
$distDecor = Join-Path $Travail 'unreal\dist'
$lots = [ordered]@{ route = @(Get-ChildItem $distRoute "$(Get-NomRoute).*" -File -ErrorAction SilentlyContinue)
                    decor = @(Get-ChildItem $distDecor "$(Get-NomDecor).*" -File -ErrorAction SilentlyContinue)
                    table = @(Get-ChildItem $distRoute "$($script:NomTable).*" -File -ErrorAction SilentlyContinue) }
foreach ($k in $lots.Keys) {
    if ($lots[$k].Count -ne 3) { Write-Host "PAQUET NON FAIT : $k, $($lots[$k].Count) fichier(s) au lieu de 3" -ForegroundColor Red; exit 1 }
    if ($Depuis -and @($lots[$k] | Where-Object { $_.LastWriteTime -lt $Depuis })) { Write-Host "PAQUET NON FAIT : $k antérieur à $Depuis" -ForegroundColor Red; exit 1 }
}
$jt = @(Get-ChildItem (Join-Path $Travail 'journal') -Filter '6_table_asphalte_*.log' -File -ErrorAction SilentlyContinue | Sort-Object LastWriteTime -Descending)
if (-not $jt -or -not (Select-String -Path $jt[0].FullName -Pattern 'TABLE AUTONOME CONFORME' -Quiet) -or (Select-String -Path $jt[0].FullName -Pattern '-DepuisMods' -SimpleMatch -Quiet)) {
    Write-Host "PAQUET NON FAIT : dernière table autonome non relue conforme, ou faite avec -DepuisMods ($(if ($jt) { $jt[0].FullName }))" -ForegroundColor Red; exit 1
}
$nom = "MonteeCeyreste_{0}_jeu{1}" -f (Get-Date -Format 'yyyyMMdd_HHmm'), $script:BuildJeu
$racineT = Join-Path $Travail 'testeur'
$d = Join-Path $racineT $nom
New-Item -ItemType Directory -Force (Join-Path $d 'paks') | Out-Null
$empreintes = [ordered]@{}
foreach ($k in $lots.Keys) {
    foreach ($f in $lots[$k]) {
        Copy-Item $f.FullName (Join-Path $d "paks\$($f.Name)")
        $empreintes[$f.Name] = (Get-FileHash $f.FullName -Algorithm SHA256).Hash
    }
}
$modeles = Join-Path $script:Projet 'pc\testeur'
foreach ($f in 'INSTALLER.cmd', 'DESINSTALLER.cmd', 'installer_testeur.ps1', 'desinstaller_testeur.ps1') { Copy-Item (Join-Path $modeles $f) $d }
Copy-Item (Join-Path $script:Projet 'docs\NOTICE_TESTEUR.md') $d
$commit = try { (& git -C $script:Projet rev-parse --short HEAD 2>$null) } catch { '' }
[ordered]@{ nom = $script:NomMenu; build_jeu = $script:BuildJeu; version_jeu = $(if ($script:BuildJeu -eq '25170642') { '0.6' } else { 'voir build_jeu' })
            menu = "Essai libre > $($script:TableAutonome.lieu) > $($script:NomMenu)"; cree_le = (Get-Date).ToString('s'); commit = "$commit"
            fichiers = $empreintes } | ConvertTo-Json -Depth 4 | Set-Content (Join-Path $d 'paquet.json') -Encoding utf8
$taille = (Get-ChildItem $d -Recurse -File | Measure-Object Length -Sum).Sum / 1MB
Write-Host ("dossier du testeur : {0} ({1:N0} Mo)" -f $d, $taille)
if (-not $SansZip) {
    $zip = "$d.zip"
    Remove-Item $zip -ErrorAction SilentlyContinue
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    [IO.Compression.ZipFile]::CreateFromDirectory($d, $zip, [IO.Compression.CompressionLevel]::Optimal, $true)
    Write-Host ("archive : {0} ({1:N0} Mo)" -f $zip, ((Get-Item $zip).Length / 1MB))
}
Write-Host "PAQUET DU TESTEUR PRÊT" -ForegroundColor Green
