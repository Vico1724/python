#Requires -Version 7.2
<#
.SYNOPSIS
  Classe la spéciale en asphalte (pneus asphalte, 6,74 km au menu) en livrant la table des variantes du jeu
  (DT_TracksVariants) dans un petit conteneur à part : <dist>\zz_acrxs_grandcaunet_table_9_P.{pak,ucas,utoc}.
  N'écrit RIEN dans le jeu : 5_installer.ps1 ou choisir_decor.ps1 copient ensuite les fichiers dans ~mods.

  Pourquoi un conteneur à part, et ce « _9_ » dans son nom. Une table du jeu est remplacée en entier par le dernier
  mod qui la livre. Sur le PC du directeur, un mod « registre » installé dans le dossier Paks du jeu
  (pakchunk99-SandoRegistry_2_P) la livre déjà, avec les lignes de la spéciale BioBio. Constat du 13/11/2026 : notre
  table, livrée dans zz_acrxs_notredamedorgnon_P, restait sans effet (spéciale toujours « terre », pneus terre). Le moteur
  classe les conteneurs dont le nom finit par _<nombre>_P d'après ce nombre (FPakPlatformFile : 100 x (nombre + 1)) ;
  sans nombre, le nôtre valait 1, le registre 2. Avec 9, le nôtre passe devant.

  Pour ne pas casser BioBio, notre table PART DE CELLE DU REGISTRE (autorisation du directeur, 13/11/2026, par exception
  à la règle « aucun fichier BioBio réutilisé ») : seule notre ligne (WelesS4HafrenSouthFullForward) y est modifiée,
  par pneus_asphalte.py. Sans registre installé, on part de la table du jeu.
  À REFAIRE si le registre est mis à jour ou retiré : notre copie figerait sinon son ancienne table.

  Rallye propre (demande du directeur, 17/11/2026 ; docs/19_rallye_propre.md) : le même conteneur livre aussi les
  tables des spéciales et des lieux (DT_Tracks, DT_TracksLocations, logos et fonds), où acr-ref rally-tables ajoute le
  lieu « Le Grand Caunet » et sa spéciale, d'après pc\scripts\rallye_notre_dame_d_orgnon.json ; notre variante quitte
  Hafren Sud (pays de Galles). Les lignes modèles sont celles de BioBio : sans le registre, -SansRallye.

  Plusieurs spéciales (docs/20_plusieurs_speciales.md, 18/11/2026) : chaque spéciale construite en mode ajout
  (4_construire.ps1 -Ajout) dépose sa spécification dans <Travail>\construction\speciales_ajoutees\<id>.json (fait par
  installer_auto.ps1 du skill). S'il y en a, acr-additive registry ajoute, APRÈS rally-tables, la ligne DT_Levels de sa
  copie de Hafren South, sa spéciale (copie de celle du Grand Caunet) et sa variante (copie de notre ligne en asphalte)
  au lieu commun ; le conteneur livre alors aussi DT_Levels, parti de celui du registre BioBio. Sans fichier dans ce
  dossier, la table est exactement celle d'avant. -SansAjouts les laisse de côté.

  Grand Caunet sur sa propre copie (essai du directeur du 18/11/2026, docs/20, § 20.8) : quand la configuration du
  rallye porte track.variant_template, notre variante est une NOUVELLE ligne (AcrXsNotreDameDOrgnonFullForward) copiée de
  WelesS4HafrenSouthFullForward par rally-tables, puis classée en asphalte par pneus_asphalte.py. La ligne galloise et
  la spéciale Hafren South restent celles de la table de départ : Hafren South aller et inverse retrouvent leur pays de
  Galles. Le niveau de la copie (track.level_package) s'ajoute à DT_Levels, que le conteneur livre alors toujours.

  Sans BioBio (27/11/2026, docs/19 § 19.5) : si aucun registre n'est installé, si le registre installé n'a pas toutes
  les lignes du jeu (fait pour une autre version du jeu, la 0.6 sur la 0.7 par exemple), avec -ModelesDuJeu, ou si
  modeles_du_jeu.par_defaut est vrai (décision du directeur du 27/11/2026 : menu sans BioBio), la table
  part de celle du jeu et les lignes modèles sont celles du jeu : lieu Alsace et spéciale de Munster (rubrique
  modeles_du_jeu de rallye_notre_dame_d_orgnon.json, qui remplace les clés template_* ; retouche 0012 de rally-tables). Le lieu
  de BioBio disparaît alors du menu ; nos spéciales y prennent la carte et l'image de Munster.

.EXAMPLE
  pwsh -ExecutionPolicy Bypass -File pc\scripts\6_table_asphalte.ps1 -LongueurKm 5.879
#>
param([string]$Jeu, [string]$Travail, [double]$LongueurKm = 5.879, [string]$Ligne = 'WelesS4HafrenSouthFullForward',
      [string]$Meteo = 'Alsace', [switch]$SansRallye,   # Alsace depuis le build 23 (météo d'été ; MonteCarlo = hiver : docs/18)
      [string]$Rallye = (Join-Path $PSScriptRoot 'rallye_notre_dame_d_orgnon.json'),   # configuration météo de la ligne (Wales d'origine : 4 °C, essai de la 17) ; '' pour la garder
      [string]$Ajouts, [switch]$SansAjouts,   # dossier des spécifications des spéciales ajoutées (par défaut <Travail>\construction\speciales_ajoutees)
      [switch]$ModelesDuJeu)   # lignes modèles du jeu même si un registre BioBio à jour est installé (déjà le cas avec modeles_du_jeu.par_defaut)
. "$PSScriptRoot\commun.ps1"
$ErrorActionPreference = 'Stop'
if (-not $Jeu) { $Jeu = $script:JeuParDefaut }
if (-not $Travail) { $Travail = $script:TravailParDefaut }
Assert-Jeu $Jeu
Assert-VersionJeu $Jeu                            # même version que la chaîne (mise_a_jour_jeu du skill)
$acrRef = Join-Path $Travail 'bin\acr-ref\acr-ref.exe'
$retoc = Join-Path $Travail 'bin\retoc\bin\retoc.exe'
$usmap = Get-Usmap $Travail
$env:DOTNET_SYSTEM_GLOBALIZATION_INVARIANT = '1'
$work = Join-Path $Travail 'construction'
$paks = Get-Paks $Jeu
$vanilla = Join-Path $work 'vanilla\acr\Content\Paks'
$table = 'acr/Content/Data/Database/Main/TrackSelection/DT_TracksVariants.uasset'
$nom = $script:NomTableCommune
if (-not (Test-NotreDameDOrgnon)) {
    Echec "mode ajout ($($script:IdAjout)) : la table commune du menu est faite par 6_table_asphalte.ps1 du Grand Caunet (installer_auto.ps1 du skill la lance), jamais par la copie de ce script"
}
if (-not $Ajouts) { $Ajouts = Get-DossierAjouts $Travail }
$specs = @(if (-not $SansAjouts -and -not $SansRallye -and (Test-Path $Ajouts)) { Get-ChildItem $Ajouts -Filter '*.json' -File | Sort-Object Name })
$ajoutes = @($specs | ForEach-Object { Get-Content $_.FullName -Raw -Encoding utf8 | ConvertFrom-Json })
if ($ajoutes) { Ok "spéciales ajoutées au menu : $(($ajoutes | ForEach-Object { "$($_.Id) (« $($_.Track.Name) »)" }) -join ', ')" }

function New-Vue([string]$racine, [System.IO.FileInfo[]]$fichiers) {
    if (Test-Path $racine) { [IO.Directory]::Delete($racine, $true) }
    $d = Join-Path $racine 'acr\Content\Paks'
    New-Item -ItemType Directory -Force $d | Out-Null
    foreach ($f in $fichiers) { New-Item -ItemType HardLink -Path (Join-Path $d $f.Name) -Target $f.FullName | Out-Null }
    return $d
}
function Read-Ligne([string]$racineJeu, [string]$sortie) {
    & $acrRef export $table --game $racineJeu --usmap $usmap --out $sortie 2>&1 | Out-Null
    if (-not (Test-Path $sortie)) { return $null }
    return (Get-Content $sortie -Raw | ConvertFrom-Json)[0].Rows
}

Etape "Table de départ"
# la vue d'origine (refaite par 4_construire.ps1) doit montrer les archives du jeu installé, pas celles d'une ancienne version
foreach ($u in Get-ChildItem $vanilla -File -Filter '*.utoc') {
    $j = Join-Path $paks $u.Name
    if (-not (Test-Path $j) -or (Get-Item $j).Length -ne $u.Length) { Echec "vue d'origine $vanilla périmée ($($u.Name) diffère du jeu) : lancer 4_construire.ps1, qui la refait" }
}
# conteneurs présents dans le dossier Paks du jeu et absents de la vue d'origine : des mods installés hors de ~mods
$origine = @(Get-ChildItem $vanilla -File | ForEach-Object Name)
$autres = @(Get-ChildItem $paks -File -Filter '*.utoc' | Where-Object { $_.Name -notin $origine })
$global = @(Get-ChildItem $vanilla -File -Filter 'global.*')
$source = $null
foreach ($u in $autres) {
    $lot = @(Get-ChildItem $paks -File -Filter "$($u.BaseName).*")
    $vue = New-Vue (Join-Path $work 'vue_registre') ($global + $lot)
    $rows = Read-Ligne (Join-Path $work 'vue_registre') (Join-Path $work 'vue_registre\table.json')
    if ($rows -and $rows.$Ligne) { $source = $u.BaseName; break }
}
$cfgBrute = if (-not $SansRallye) { Get-Content $Rallye -Raw -Encoding utf8 | ConvertFrom-Json } else { $null }
$choix = if ($ModelesDuJeu) { '-ModelesDuJeu' } elseif ($cfgBrute -and $cfgBrute.modeles_du_jeu.par_defaut) { 'modeles_du_jeu.par_defaut, décision du 27/11/2026' } else { $null }
if ($source) {
    # un registre fait pour une autre version du jeu cacherait des lignes du jeu (la Suède de la 0.7, par exemple)
    New-Vue (Join-Path $work 'vue_jeu_seul') @(Get-ChildItem $vanilla -File) | Out-Null
    $rowsJeu = Read-Ligne (Join-Path $work 'vue_jeu_seul') (Join-Path $work 'vue_jeu_seul\table.json')
    $absentes = @($rowsJeu.PSObject.Properties.Name | Where-Object { -not $rows.$_ })
    if ($absentes) { Attention "le mod $source n'a pas $($absentes.Count) ligne(s) du jeu ($(($absentes | Select-Object -First 6) -join ', ')) : fait pour une autre version, il est laissé de côté (son lieu disparaît du menu)"; $source = $null }
    elseif ($choix) { Ok "le mod $source est laissé de côté ($choix) : son lieu disparaît du menu"; $source = $null }
}
if ($source) {
    Ok "table livrée par le mod $source : on part d'elle ($(@($rows.PSObject.Properties).Count) lignes)"
} else {
    $vue = New-Vue (Join-Path $work 'vue_registre') @(Get-ChildItem $vanilla -File)
    $rows = Read-Ligne (Join-Path $work 'vue_registre') (Join-Path $work 'vue_registre\table.json')
    Ok "on part de la table du jeu ($(@($rows.PSObject.Properties).Count) lignes)"
    # lignes modèles du lieu et de la spéciale : celles du jeu (retouche 0012 de rally-tables), à la place de celles de BioBio
    if ($cfgBrute -and $cfgBrute.location.template -like 'Sando*') {
        if (-not $cfgBrute.modeles_du_jeu) { Echec "les lignes modèles de $Rallye sont celles de BioBio, absent : ajouter modeles_du_jeu à la configuration (ou -SansRallye)" }
        $m = $cfgBrute.modeles_du_jeu
        $cfgBrute.template_tracks = $m.template_tracks
        foreach ($p in $m.location.PSObject.Properties) { $cfgBrute.location | Add-Member -Force -NotePropertyName $p.Name -NotePropertyValue $p.Value }
        foreach ($p in $m.track.PSObject.Properties) { $cfgBrute.track | Add-Member -Force -NotePropertyName $p.Name -NotePropertyValue $p.Value }
        $cfgBrute.PSObject.Properties.Remove('modeles_du_jeu')
        $Rallye = Join-Path $work 'rallye_modeles_du_jeu.json'
        $cfgBrute | ConvertTo-Json -Depth 10 | Set-Content $Rallye -Encoding utf8NoBOM
        Ok "lignes modèles du jeu : lieu $($m.location.template), spéciale $($m.track.template) ($Rallye)"
    }
}
# conteneurs de départ : le jeu, et le registre s'il sert ; les vues de relecture partent des mêmes
$depart = @(Get-ChildItem $vanilla -File) + @(if ($source) { Get-ChildItem $paks -File -Filter "$source.*" })
$noms = @($rows.PSObject.Properties.Name)
$rang = [array]::IndexOf($noms, $Ligne)
if ($rang -lt 0) { Echec "ligne $Ligne absente de la table de départ" }
$suivante = if ($rang + 1 -lt $noms.Count) { $noms[$rang + 1] } else { $null }
$avant = $rows.$Ligne
$cfgRallye = if (-not $SansRallye) { Get-Content $Rallye -Raw -Encoding utf8 | ConvertFrom-Json } else { $null }
$copie = [bool]($cfgRallye -and $cfgRallye.track.variant_template)
if ($copie) {
    if ($cfgRallye.track.variant_template -ne $Ligne) { Echec "variant_template ($($cfgRallye.track.variant_template)) différent de -Ligne ($Ligne)" }
    $modele = $Ligne; $Ligne = $cfgRallye.track.variant; $suivante = $null     # notre ligne : la nouvelle, ajoutée en fin de table
    Ok "Grand Caunet sur sa propre copie : variante $Ligne copiée de $modele, qui reste intacte (niveau $($cfgRallye.track.level))"
}
Ok "notre ligne au départ : pneus $($avant.TireCompounds.Row), longueur $($avant.Length) km ; ligne suivante : $suivante"

Etape "Extraction et correction de la table"
$legacy = Join-Path $work 'table_legacy'
$mod = Join-Path $work 'table_mod'
foreach ($d in $legacy, $mod) { if (Test-Path $d) { [IO.Directory]::Delete($d, $true) } }
$tables = @('DT_TracksVariants')
if (-not $SansRallye) { $tables += @('DT_Tracks', 'DT_TracksLocations', 'DT_TracksLocationsLogos', 'DT_TracksLocationsBackgrounds') }
$filtres = @('--filter', 'TrackSelection/DT_Tracks')
if ($ajoutes -or $copie) { $filtres += @('--filter', 'Common/DT_Levels') }     # niveaux : celui de chaque copie s'y ajoute
Lancer $retoc (@('to-legacy', '--version', 'UE5_6', '--no-shaders') + $filtres + @($vue, $legacy)) "extraction des tables"
$rel = 'acr\Content\Data\Database\Main\TrackSelection'
New-Item -ItemType Directory -Force (Join-Path $mod $rel) | Out-Null
foreach ($t in $tables) {
    foreach ($e in 'uasset', 'uexp') {
        $f = Join-Path $legacy "$rel\$t.$e"
        if (-not (Test-Path $f)) { Echec "$f absent après extraction" }
        Copy-Item $f (Join-Path $mod "$rel\$t.$e")
    }
}
$lv = 'acr\Content\Data\Database\Main\Common'
if ($ajoutes -or $copie) {
    New-Item -ItemType Directory -Force (Join-Path $mod $lv) | Out-Null
    foreach ($e in 'uasset', 'uexp') {
        $f = Join-Path $legacy "$lv\DT_Levels.$e"
        if (-not (Test-Path $f)) { Echec "$f absent après extraction" }
        Copy-Item $f (Join-Path $mod "$lv\DT_Levels.$e")
    }
    $tables += 'DT_Levels'
}
# plaques de rallye de la voiture (section « sticker » du rallye, build 25) : DT_StickersTrackLogos n'est livrée que par le
# jeu (pas par le registre BioBio) ; extraite de la vue d'origine, sur le modèle de DT_Levels
$cfgSticker = if (-not $SansRallye) { (Get-Content $Rallye -Raw -Encoding utf8 | ConvertFrom-Json).sticker } else { $null }
$cu = 'acr\Content\Data\Database\Main\Customization'
if ($cfgSticker) {
    Lancer $retoc @('to-legacy', '--version', 'UE5_6', '--no-shaders', '--filter', 'Customization/DT_StickersTrackLogos', $vanilla, $legacy) "extraction de la table des plaques"
    New-Item -ItemType Directory -Force (Join-Path $mod $cu) | Out-Null
    foreach ($e in 'uasset', 'uexp') {
        $f = Join-Path $legacy "$cu\DT_StickersTrackLogos.$e"
        if (-not (Test-Path $f)) { Echec "$f absent après extraction" }
        Copy-Item $f (Join-Path $mod "$cu\DT_StickersTrackLogos.$e")
    }
}
$rallyeTables = { Lancer $acrRef (@('rally-tables', '--game', (Join-Path $work 'vue_registre'), '--usmap', $usmap, '--legacy', $mod, '--config', $Rallye,
                                   '--out', (Join-Path $work 'rallye.json')) + @(if ($cfgSticker) { '--sticker-game', (Split-Path (Split-Path (Split-Path $vanilla))) })) `
                                   "rallye propre (lieu, spéciale, logo, fond$(if ($cfgSticker) { ', plaques de la voiture' }))" }
if ($copie) { & $rallyeTables }     # d'abord la copie de la ligne, que pneus_asphalte classe ensuite
$p = @((Join-Path $PSScriptRoot 'pneus_asphalte.py'), $mod, '--ligne', $Ligne, '--longueur-km', $LongueurKm.ToString([cultureinfo]::InvariantCulture),
       '--longueur-d-origine-km', ([double]$avant.Length).ToString([cultureinfo]::InvariantCulture))
if ($suivante) { $p += @('--suivante', $suivante) } elseif ($copie) { $p += '--derniere' }
if ($Meteo) { $p += @('--meteo', $Meteo) }
Lancer 'python' $p "classement de la ligne en asphalte"
if (-not $SansRallye -and -not $copie) { & $rallyeTables }
if ($ajoutes) {
    # voie additive d'ACR Extra Stages : leur registre, appliqué à NOS tables (registre BioBio + asphalte + rallye propre)
    $additive = Join-Path $Travail 'bin\acr-additive\acr-additive.exe'
    if (-not (Test-Path $additive)) { Echec "$additive absent : lancer 2_recuperer_acrxs.ps1" }
    $reg = Join-Path $work 'table_ajouts'
    if (Test-Path $reg) { [IO.Directory]::Delete($reg, $true) }
    Lancer $additive (@('registry', '--usmap', $usmap, '--legacy', $mod, '--out', $reg) + @($specs | ForEach-Object FullName)) "spéciales ajoutées (acr-additive registry)"
    & robocopy $reg $mod /E /NFL /NDL /NJH /NJS /nc /ns /np | Out-Null
    if ($LASTEXITCODE -ge 8) { Echec "copie des tables des spéciales ajoutées ($LASTEXITCODE)" }
}

Etape "Empaquetage"
$dist = Join-Path $work 'dist'
New-Item -ItemType Directory -Force $dist | Out-Null
Remove-Item (Join-Path $dist "$nom.*") -ErrorAction SilentlyContinue
Lancer $retoc @('to-zen', '--version', 'UE5_6', $mod, (Join-Path $dist "$nom.utoc")) "empaquetage"

Etape "Relecture : le jeu, ses mods installés hors de ~mods, et notre conteneur"
# référence : la même vue sans notre conteneur (les textes et les renvois d'une table ne se lisent pareil que dans des
# vues complètes ; comparer à la vue réduite de l'étape 1 donnait toutes les lignes pour changées)
New-Vue (Join-Path $work 'vue_table') $depart | Out-Null
$rows = Read-Ligne (Join-Path $work 'vue_table') (Join-Path $work 'vue_table\table_avant.json')
$noms = @($rows.PSObject.Properties.Name)
$tout = $depart + @(Get-ChildItem $dist -File -Filter "$nom.*")
New-Vue (Join-Path $work 'vue_table') $tout | Out-Null
$apres = Read-Ligne (Join-Path $work 'vue_table') (Join-Path $work 'vue_table\table.json')
$l = $apres.$Ligne
$surf = @($l.SurfaceTypes | ForEach-Object { $_.Key.Row }) -join ','
$sect = @($l.Sectors | ForEach-Object { $_.SurfaceType.Row }) -join ','
$etat = "surface $surf ; réglages $($l.CarSetupDefaultSurfaceType.Row) ; pneus $($l.TireCompounds.Row) ; secteurs $sect ; météo $($l.WeatherConfig.Row) ; longueur $($l.Length) km"
$meteoOk = (-not $Meteo) -or ($l.WeatherConfig.Row -eq $Meteo)
$n0, $n1 = @($rows.PSObject.Properties).Count, @($apres.PSObject.Properties).Count
$varAjout = @($ajoutes | ForEach-Object { $_.Variants.Row })
$n1 -= @($varAjout | Where-Object { $apres.$_ }).Count
if ($copie -and $apres.$Ligne) { $n1 -= 1 }     # notre ligne, nouvelle
# les autres lignes doivent être celles de la table de départ, à l'identique
$autresChangees = @($noms | Where-Object { $_ -ne $Ligne -and (($rows.$_ | ConvertTo-Json -Depth 12 -Compress) -ne ($apres.$_ | ConvertTo-Json -Depth 12 -Compress)) })
if ($surf -eq 'Tarmac' -and $l.CarSetupDefaultSurfaceType.Row -eq 'Tarmac' -and $l.TireCompounds.Row -eq 'TarmacSnow' -and $sect -eq 'Tarmac,Tarmac,Tarmac' -and $meteoOk -and
    $n0 -eq $n1 -and $autresChangees.Count -eq 0) {
    Ok "notre conteneur passe devant : $etat"
    if ($copie) { Ok "$n0 lignes de départ identiques, $modele compris ; + $Ligne$(if ($varAjout) { ' + ' + ($varAjout -join ', ') })" }
    else { Ok "$n1 lignes, les $($n1 - 1) autres identiques à la table de départ, sauf le renvoi à la spéciale de notre ligne" }
    Get-ChildItem $dist "$nom.*" | ForEach-Object { Ok ("{0} ({1:N0} octets)" -f $_.Name, $_.Length) }
} else {
    Echec "relecture non conforme : $etat ; lignes $n0 -> $n1 ; autres lignes changées : $($autresChangees -join ', ')"
}
if (-not $SansRallye) {
    $cfg = $cfgRallye
    $lieu, $spe = $cfg.location.row, $cfg.track.row
    function Read-Table([string]$nomTable, [string]$racine, [string]$sortie) {
        $dossierTable = switch ($nomTable) { 'DT_Levels' { 'Common' } 'DT_StickersTrackLogos' { 'Customization' } default { 'TrackSelection' } }
        & $acrRef export "acr/Content/Data/Database/Main/$dossierTable/$nomTable.uasset" --game $racine --usmap $usmap --out $sortie 2>&1 | Out-Null
        return (Get-Content $sortie -Raw | ConvertFrom-Json)[0].Rows
    }
    $vt = Join-Path $work 'vue_table'
    $ecarts = @()
    foreach ($t in @('DT_Tracks', 'DT_TracksLocations', 'DT_TracksLocationsLogos', 'DT_TracksLocationsBackgrounds') + @(if ($ajoutes -or $copie) { 'DT_Levels' }) + @(if ($cfg.sticker) { 'DT_StickersTrackLogos' })) {
        $dossier = if ($t -eq 'DT_Levels') { 'Common' } else { 'TrackSelection' }
        New-Vue $vt $depart | Out-Null
        $av = Read-Table $t $vt (Join-Path $vt "$t.avant.json")
        New-Vue $vt $tout | Out-Null
        $ap = Read-Table $t $vt (Join-Path $vt "$t.json")
        $nouv = @($ap.PSObject.Properties.Name | Where-Object { $_ -notin @($av.PSObject.Properties.Name) })
        $chg = @($av.PSObject.Properties.Name | Where-Object { ($av.$_ | ConvertTo-Json -Depth 12 -Compress) -ne ($ap.$_ | ConvertTo-Json -Depth 12 -Compress) })
        $attendu = if ($t -eq 'DT_Tracks' -and -not $copie) { @($cfg.track.host) } else { @() }
        # nouvelles lignes attendues : le lieu (et la spéciale du même nom) ; spéciales ajoutées : leur spéciale et leur niveau
        $nouvAttendu = switch ($t) { 'DT_Tracks' { @($lieu) + @($ajoutes.Id) } 'DT_Levels' { @(if ($copie) { $cfg.track.level }) + @($ajoutes.Id) } default { @($lieu) } }
        if ((($nouv | Sort-Object) -join ',') -ne ((@($nouvAttendu | Where-Object { $_ }) | Sort-Object) -join ',') -or ($chg -join ',') -ne ($attendu -join ',')) { $ecarts += "$t : nouvelles $($nouv -join ',') ; changées $($chg -join ',')" }
        if ($t -eq 'DT_Tracks') { $pisteAp = $ap }
        if ($t -eq 'DT_TracksLocations') { $lieuAp = $ap.$lieu }
        if ($t -eq 'DT_Levels') { $niveauxAp = $ap }
        if ($t -eq 'DT_StickersTrackLogos') { $plaqueAp = $ap.$lieu }
    }
    $s = $pisteAp.$spe
    $hote = @($pisteAp.($cfg.track.host).Variants | ForEach-Object Row)
    # chaque spéciale ajoutée : sa variante, sa spéciale dans le lieu commun, son niveau (sa copie de Hafren South)
    foreach ($x in $ajoutes) {
        $v = $apres.($x.Variants[0].Row); $px = $pisteAp.($x.Id); $nx = $niveauxAp.($x.Id)
        $niv = "$($x.Level).$(($x.Level -split '/')[-1])"
        if (-not $v -or $v.Track.Row -ne $x.Id -or $v.TireCompounds.Row -ne $l.TireCompounds.Row -or [math]::Abs([double]$v.Length - [double]$x.Variants[0].Length) -gt 1e-3 -or
            -not $px -or $px.Location.Row -ne $lieu -or $px.Asset.Row -ne $x.Id -or -not $nx -or $nx.Value.AssetPathName -ne $niv) {
            $ecarts += "spéciale ajoutée $($x.Id) : variante $($v.Track.Row) / $($v.TireCompounds.Row) / $($v.Length) km ; spéciale $($px.Location.Row) / $($px.Asset.Row) ; niveau $($nx.Value.AssetPathName)"
        } else { Ok "spéciale ajoutée « $($px.Name.CultureInvariantString) » ($($x.Id)) : $($v.Length) km, pneus $($v.TireCompounds.Row), niveau $niv" }
    }
    $pistesLieu = (@($spe) + @($ajoutes | ForEach-Object Id)) -join ','
    if ($copie) {
        # notre spéciale sur le niveau de sa copie ; Hafren South garde sa variante aller
        $nc = $niveauxAp.($cfg.track.level).Value.AssetPathName
        $ncAttendu = "$($cfg.track.level_package).$(($cfg.track.level_package -split '/')[-1])"
        if ($s.Asset.Row -ne $cfg.track.level -or $nc -ne $ncAttendu) { $ecarts += "niveau de $spe : $($s.Asset.Row) -> $nc (attendu $ncAttendu)" }
        elseif ($modele -notin $hote) { $ecarts += "$($cfg.track.host) a perdu $modele" }
        else { Ok "$spe sur sa copie : niveau $($s.Asset.Row) = $nc ; nom de la variante « $($l.Name.CultureInvariantString) »" }
    }
    if ($ecarts.Count -eq 0 -and $l.Track.Row -eq $spe -and $s.Location.Row -eq $lieu -and (@($s.Variants | ForEach-Object Row) -join ',') -eq $Ligne -and
        ($copie -or $Ligne -notin $hote) -and (@($lieuAp.Tracks | ForEach-Object Row) -join ',') -eq $pistesLieu -and $lieuAp.Country.Row -eq $cfg.location.country) {
        Ok "rallye propre : lieu « $($lieuAp.Name.CultureInvariantString) » ($($lieuAp.Country.Row), $(@($lieuAp.SurfaceTypesData | ForEach-Object { $_.SurfaceType.Row }) -join ',')), spéciale « $($s.Name.CultureInvariantString) » ($Ligne) ; $($cfg.track.host) garde $($hote -join ', ')"
        if ($ajoutes) { Ok "lieu « $($lieuAp.Name.CultureInvariantString) » : $(@($lieuAp.Tracks).Count) spéciales ($pistesLieu)" }
        if ($cfg.sticker) {
            $pr, $pl = $cfg.sticker.round, $cfg.sticker.wide
            if ($plaqueAp.round.AssetPathName -ne "$($pr.package).$($pr.asset)" -or $plaqueAp.Wide.AssetPathName -ne "$($pl.package).$($pl.asset)") {
                Echec "plaques de la voiture : ligne $lieu de DT_StickersTrackLogos -> $($plaqueAp.round.AssetPathName) / $($plaqueAp.Wide.AssetPathName)"
            }
            Ok "plaques de la voiture : $($pr.asset) (ronde), $($pl.asset) (large) ; les autres lignes de DT_StickersTrackLogos inchangées"
        }
        Ok "logo $($lieuAp.Logo.Row), fond $($lieuAp.BackgroundImage.Row) ; météo tirée comme $($s.WeatherTypesDistribution.Row), $($s.OptimalAirTemperature) °C ; les autres lignes inchangées"
    } else {
        Echec "rallye propre non conforme : $($ecarts -join ' | ') ; variante -> $($l.Track.Row) ; hôte : $($hote -join ',')"
    }
}
