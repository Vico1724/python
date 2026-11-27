#Requires -Version 7.2
<#
.SYNOPSIS
  Table AUTONOME du menu de la montée : <construction>\dist\zz_acrxs_ceyreste_table_9_P.{pak,ucas,utoc}.
  N'écrit RIEN dans le jeu : installer.ps1 (ou 5_installer.ps1) copie ensuite les fichiers dans ~mods, jeu fermé.
  ÉCRIT LE 27/11/2026 SANS WINDOWS NI LE JEU : JAMAIS EXÉCUTÉ.

  Pourquoi une table. Le jeu range les spéciales dans quatre tables (DT_Levels, DT_Tracks, DT_TracksVariants,
  DT_TracksLocations ; acr-grand-caunet docs/19_rallye_propre.md). En mode ajout, la montée a son propre niveau (copie de
  Hafren South sous /Game/AcrXs/Stages/Ceyreste/Ceyreste) : il faut une ligne de niveau, une spéciale et une variante. Un
  conteneur qui livre une table la livre EN ENTIER, et le dernier qui la livre gagne (le « _9_ » du nom fait passer
  devant les mods « registre » : voir 6_table_asphalte.ps1 du Grand Caunet). Deux tables de spéciales installées ensemble
  se masquent donc : une seule table de menu à la fois dans ~mods.

  Deux cas, choisis par installer.ps1 :
    1. PC qui a le Grand Caunet (sa table zz_acrxs_grandcaunet_table_9_P est installée) : la montée s'AJOUTE au rallye
       commun « Sainte Baume Rallye », comme La Sainte Baume. Ce script ne sert pas : installer.ps1 dépose la spécification
       ceyreste.json (écrite par ajout_copie.ps1) dans <atelier du Grand Caunet>\construction\speciales_ajoutees et lance
       6_table_asphalte.ps1 DU GRAND CAUNET, qui refait la table commune (voie vue en jeu le 18 et le 19/11/2026).
    2. PC sans le Grand Caunet, et paquet du testeur : CE script. Il part des tables DU JEU seules (pas de mod registre,
       sauf -DepuisMods), y ajoute la montée avec acr-additive registry (voie additive d'ACR Extra Stages), puis la passe
       en asphalte avec pneus_asphalte.py :
         - lieu : Alsace (France, asphalte), un lieu du jeu (pc.table_autonome.lieu d'epreuve.json) ;
         - spéciale copiée de Munster : tirage du temps Alsace et 30 °C de référence, les valeurs retenues au Grand
           Caunet depuis son build 23 ;
         - variante copiée de WelesS4HafrenSouthFullForward (calques de données de Hafren South, que la copie garde),
           puis Tarmac partout, pneus TarmacSnow, météo Alsace, longueur de la montée.
       Spécification identique à celle du contrôle d'ajout_copie.ps1 et de la greffe Munster (registre d'essai, contrôlé
       par acr-additive verify), au lieu près. Les autres lignes des quatre tables doivent rester celles du jeu : sinon
       ÉCHEC. Avec cette table, les spéciales ajoutées d'autres mods de spéciales (BioBio, Thiérache, table commune du
       Grand Caunet) disparaissent du menu tant qu'elle est installée ; rien ne casse.

.PARAMETER LongueurKm  longueur affichée au menu (défaut : celle de stage.json)
.PARAMETER DepuisMods  part de la table d'un mod « registre » installé dans Paks (hors ~mods), comme le Grand Caunet,
                       au lieu de celle du jeu : NE PAS l'employer pour le paquet du testeur
.PARAMETER Dist        dossier de sortie (défaut : <atelier>\construction\ajout_ceyreste\dist)

.EXAMPLE
  pwsh -ExecutionPolicy Bypass -File pc\scripts\6_table_asphalte.ps1
#>
param([string]$Jeu, [string]$Travail, [double]$LongueurKm = 0, [switch]$DepuisMods, [string]$Dist)
. "$PSScriptRoot\commun.ps1"
$ErrorActionPreference = 'Stop'
if (-not $Jeu) { $Jeu = $script:JeuParDefaut }
if (-not $Travail) { $Travail = $script:TravailParDefaut }
Assert-Jeu $Jeu
if (-not $script:IdAjout) { Echec "ancien montage (pc.id_ajout vide) : la table autonome suppose la copie de Hafren South (mode ajout)" }
if (Test-JeuLance) { Echec "fermer le jeu d'abord" }
$id = $script:IdAjout
$cfg = $script:TableAutonome
$lieu = if ($cfg.lieu) { $cfg.lieu } else { 'Alsace' }
$modeleSpeciale = if ($cfg.modele_speciale) { $cfg.modele_speciale } else { 'Munster' }
$modeleVariante = if ($cfg.modele_variante) { $cfg.modele_variante } else { 'WelesS4HafrenSouthFullForward' }
$meteo = if ($cfg.meteo) { $cfg.meteo } else { 'Alsace' }
$ligne = "${id}FullForward"
$niveau = "/Game/AcrXs/Stages/$id/$id"
$stage = Get-Content (Join-Path $script:DossierIr 'stage.json') -Raw | ConvertFrom-Json
if ($LongueurKm -le 0) { $LongueurKm = [math]::Round($stage.length_m / 1000, 3) }
$acrRef = Join-Path $Travail 'bin\acr-ref\acr-ref.exe'
$additive = Join-Path $Travail 'bin\acr-additive\acr-additive.exe'
$retoc = Join-Path $Travail 'bin\retoc\bin\retoc.exe'
$usmap = Get-Usmap $Travail
foreach ($f in $acrRef, $additive, $retoc, $usmap) { if (-not (Test-Path $f)) { Echec "$f absent : lancer 2_recuperer_acrxs.ps1 et 3_usmap.ps1" } }
$env:DOTNET_SYSTEM_GLOBALIZATION_INVARIANT = '1'
$env:ACR_USMAP = $usmap
$work = Join-Path $Travail 'construction'
$tw = Join-Path $work "table_$($id.ToLower())"
$paks = Get-Paks $Jeu
$vanilla = Join-Path $work 'vanilla\acr\Content\Paks'
if (-not (Test-Path (Join-Path $vanilla 'global.utoc'))) { Echec "vue d'origine absente ($vanilla) : lancer d'abord 4_construire.ps1" }
if (-not $Dist) { $Dist = Join-Path (Get-DossierRoute $Travail) 'dist' }
$nom = $script:NomTable
$tables = 'DT_Levels', 'DT_Tracks', 'DT_TracksVariants', 'DT_TracksLocations'
function Dossier-Table([string]$t) { if ($t -eq 'DT_Levels') { 'Common' } else { 'TrackSelection' } }
function New-Vue([string]$racine, [System.IO.FileInfo[]]$fichiers) {
    if (Test-Path $racine) { [IO.Directory]::Delete($racine, $true) }
    $d = Join-Path $racine 'acr\Content\Paks'
    New-Item -ItemType Directory -Force $d | Out-Null
    foreach ($f in $fichiers) { New-Item -ItemType HardLink -Path (Join-Path $d $f.Name) -Target $f.FullName | Out-Null }
    return $d
}
function Read-Table([string]$t, [string]$racine) {
    $sortie = Join-Path $racine "$t.json"
    & $acrRef export "acr/Content/Data/Database/Main/$(Dossier-Table $t)/$t.uasset" --game $racine --usmap $usmap --out $sortie 2>&1 | Out-Null
    if (-not (Test-Path $sortie)) { Echec "lecture de $t impossible dans $racine" }
    return (Get-Content $sortie -Raw | ConvertFrom-Json)[0].Rows
}
function Json([object]$o) { $o | ConvertTo-Json -Depth 12 -Compress }
Start-Journal $Travail '6_table_asphalte'
New-Item -ItemType Directory -Force $tw | Out-Null

Etape "Tables de départ"
$depart = @(Get-ChildItem $vanilla -File)
if ($DepuisMods) {
    $origine = @($depart | ForEach-Object Name)
    $autres = @(Get-ChildItem $paks -File | Where-Object { $_.Name -notin $origine })
    if ($autres) { Attention "-DepuisMods : on part aussi de $(($autres | ForEach-Object Name) -join ', ') (ne pas livrer cette table au testeur)" }
    $depart += $autres
}
$vueDepart = Join-Path $tw 'vue_depart'
New-Vue $vueDepart $depart | Out-Null
$avant = @{}
foreach ($t in $tables) { $avant[$t] = Read-Table $t $vueDepart }
if (-not $avant['DT_TracksLocations'].$lieu) { Echec "lieu $lieu absent de DT_TracksLocations" }
if (-not $avant['DT_Tracks'].$modeleSpeciale) { Echec "spéciale modèle $modeleSpeciale absente de DT_Tracks" }
$mv = $avant['DT_TracksVariants'].$modeleVariante
if (-not $mv) { Echec "variante modèle $modeleVariante absente de DT_TracksVariants" }
foreach ($t in $tables) { if ($avant[$t].$id -or $avant[$t].$ligne) { Echec "$t contient déjà $id / $ligne : table de départ inattendue (un autre mod ?)" } }
Ok "$(@($avant['DT_TracksVariants'].PSObject.Properties).Count) variantes, $(@($avant['DT_Tracks'].PSObject.Properties).Count) spéciales, $(@($avant['DT_TracksLocations'].PSObject.Properties).Count) lieux ; modèle $modeleVariante : $($mv.TireCompounds.Row), $($mv.Length) km"

Etape "Extraction (retoc to-legacy)"
$legacy = Join-Path $tw 'legacy'
$mod = Join-Path $tw 'mod'
foreach ($d in $legacy, $mod) { if (Test-Path $d) { [IO.Directory]::Delete($d, $true) } }
Lancer $retoc @('to-legacy', '--version', 'UE5_6', '--no-shaders', '--filter', 'TrackSelection/DT_Tracks', '--filter', 'Common/DT_Levels', $vueDepart, $legacy) "extraction des tables"
foreach ($t in $tables) {
    $rel = "acr\Content\Data\Database\Main\$(Dossier-Table $t)"
    New-Item -ItemType Directory -Force (Join-Path $mod $rel) | Out-Null
    foreach ($e in 'uasset', 'uexp') {
        $f = Join-Path $legacy "$rel\$t.$e"
        if (-not (Test-Path $f)) { Echec "$f absent après extraction" }
        Copy-Item $f (Join-Path $mod "$rel\$t.$e")
    }
}

Etape "Ajout de la montée (acr-additive registry)"
$spec = [ordered]@{ Id = $id; Level = $niveau; Location = @{ Row = $lieu }
    Track = [ordered]@{ Template = $modeleSpeciale; Name = $script:NomMenu }
    Variants = @([ordered]@{ Row = $ligne; Template = $modeleVariante; Name = $script:NomMenu; StageName = $script:NomMenu; Length = $LongueurKm }) }
$specs = Join-Path $tw 'specs'
if (Test-Path $specs) { [IO.Directory]::Delete($specs, $true) }
New-Item -ItemType Directory -Force $specs | Out-Null
$fSpec = Join-Path $specs "$($id.ToLower()).json"
$spec | ConvertTo-Json -Depth 6 | Set-Content $fSpec -Encoding utf8
$reg = Join-Path $tw 'registre'
if (Test-Path $reg) { [IO.Directory]::Delete($reg, $true) }
Lancer $additive @('registry', '--usmap', $usmap, '--legacy', $mod, '--out', $reg, $fSpec) "ajout de la montée (acr-additive registry)"
& robocopy $reg $mod /E /NFL /NDL /NJH /NJS /nc /ns /np | Out-Null
if ($LASTEXITCODE -ge 8) { Echec "copie des tables de l'ajout ($LASTEXITCODE)" }

Etape "Ordre des lignes après l'ajout (pour borner la nôtre)"
# pneus_asphalte.py travaille sur le .uexp : il lui faut la ligne qui suit la nôtre (ou --derniere). On empaquette les
# tables telles qu'elles sont, on les relit par-dessus le jeu, et on lit l'ordre des lignes.
$essai = Join-Path $tw 'essai'
if (Test-Path $essai) { [IO.Directory]::Delete($essai, $true) }
New-Item -ItemType Directory -Force $essai | Out-Null
Lancer $retoc @('to-zen', '--version', 'UE5_6', $mod, (Join-Path $essai "$nom.utoc")) "empaquetage d'essai"
$vueEssai = Join-Path $tw 'vue_essai'
New-Vue $vueEssai ($depart + @(Get-ChildItem $essai -File)) | Out-Null
$v1 = Read-Table 'DT_TracksVariants' $vueEssai
$noms = @($v1.PSObject.Properties.Name)
$rang = [array]::IndexOf($noms, $ligne)
if ($rang -lt 0) { Echec "variante $ligne absente après acr-additive registry" }
$suivante = if ($rang + 1 -lt $noms.Count) { $noms[$rang + 1] } else { $null }
Ok "variante $ligne : rang $($rang + 1) sur $($noms.Count) ; $(if ($suivante) { "suivie de $suivante" } else { 'dernière de la table' }) ; au départ : $($v1.$ligne.TireCompounds.Row), $($v1.$ligne.Length) km"

Etape "Classement en asphalte (pneus_asphalte.py)"
$p = @((Join-Path $PSScriptRoot 'pneus_asphalte.py'), $mod, '--ligne', $ligne, '--longueur-km', $LongueurKm.ToString([cultureinfo]::InvariantCulture),
       '--longueur-d-origine-km', ([double]$v1.$ligne.Length).ToString([cultureinfo]::InvariantCulture), '--meteo', $meteo)
if ($suivante) { $p += @('--suivante', $suivante) } else { $p += '--derniere' }
Lancer 'python' $p "classement de la ligne en asphalte"

Etape "Empaquetage"
New-Item -ItemType Directory -Force $Dist | Out-Null
Remove-Item (Join-Path $Dist "$nom.*") -ErrorAction SilentlyContinue
Lancer $retoc @('to-zen', '--version', 'UE5_6', $mod, (Join-Path $Dist "$nom.utoc")) "empaquetage"

Etape "Relecture : le jeu (tel que la table est partie) + notre conteneur"
$vueFin = Join-Path $tw 'vue_fin'
New-Vue $vueFin ($depart + @(Get-ChildItem $Dist -File -Filter "$nom.*")) | Out-Null
$apres = @{}
foreach ($t in $tables) { $apres[$t] = Read-Table $t $vueFin }
$ecarts = @()
foreach ($t in $tables) {
    $nouv = @($apres[$t].PSObject.Properties.Name | Where-Object { $_ -notin @($avant[$t].PSObject.Properties.Name) })
    $chg = @($avant[$t].PSObject.Properties.Name | Where-Object { (Json $avant[$t].$_) -ne (Json $apres[$t].$_) })
    $nouvAttendu = if ($t -eq 'DT_TracksVariants') { @($ligne) } elseif ($t -eq 'DT_TracksLocations') { @() } else { @($id) }
    $chgAttendu = if ($t -eq 'DT_TracksLocations') { @($lieu) } else { @() }
    if (($nouv -join ',') -ne ($nouvAttendu -join ',') -or ($chg -join ',') -ne ($chgAttendu -join ',')) {
        $ecarts += "$t : nouvelles [$($nouv -join ',')] (attendu [$($nouvAttendu -join ',')]) ; changées [$($chg -join ',')] (attendu [$($chgAttendu -join ',')])"
    }
}
$l = $apres['DT_TracksVariants'].$ligne
$s = $apres['DT_Tracks'].$id
$n = $apres['DT_Levels'].$id
$surf = @($l.SurfaceTypes | ForEach-Object { $_.Key.Row }) -join ','
$sect = @($l.Sectors | ForEach-Object { $_.SurfaceType.Row }) -join ','
$etat = "surface $surf ; réglages $($l.CarSetupDefaultSurfaceType.Row) ; pneus $($l.TireCompounds.Row) ; secteurs $sect ; météo $($l.WeatherConfig.Row) ; $($l.Length) km"
if ($surf -ne 'Tarmac' -or $l.CarSetupDefaultSurfaceType.Row -ne 'Tarmac' -or $l.TireCompounds.Row -ne 'TarmacSnow' -or ($sect -replace 'Tarmac', '' -replace ',', '') -ne '' -or
    $l.WeatherConfig.Row -ne $meteo -or [math]::Abs([double]$l.Length - $LongueurKm) -gt 1e-3) { $ecarts += "variante : $etat" }
if ($l.Track.Row -ne $id -or $s.Location.Row -ne $lieu -or $s.Asset.Row -ne $id -or $n.Value.AssetPathName -ne "$niveau.$id") {
    $ecarts += "renvois : variante -> $($l.Track.Row) ; spéciale -> lieu $($s.Location.Row), niveau $($s.Asset.Row) ; DT_Levels -> $($n.Value.AssetPathName)"
}
if ($id -notin @($apres['DT_TracksLocations'].$lieu.Tracks | ForEach-Object Row)) { $ecarts += "lieu $lieu sans la spéciale $id" }
if ($ecarts) { Echec "relecture non conforme : $($ecarts -join ' | ')" }
Ok "variante $ligne : $etat"
Ok "spéciale « $($s.Name.CultureInvariantString) » ($id) au lieu $lieu, niveau $($n.Value.AssetPathName) ; tirage du temps $($s.WeatherTypesDistribution.Row), $($s.OptimalAirTemperature) °C"
Ok "toutes les autres lignes des quatre tables identiques à la table de départ ($(if ($DepuisMods) { 'jeu + mods de Paks' } else { 'jeu seul' }))"
Get-ChildItem $Dist "$nom.*" | ForEach-Object { Ok ("{0} ({1:N0} octets)" -f $_.Name, $_.Length) }
Write-Host ""
Write-Host "TABLE AUTONOME CONFORME : $(Join-Path $Dist $nom)" -ForegroundColor Green
Stop-Journal
