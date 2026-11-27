#Requires -Version 7.2
<#
.SYNOPSIS
  Reconstruit, sur la version du jeu installée, tout ce qui dépend des fichiers du jeu : les routes physiques (copies de
  Hafren South), les greffes sur Munster et la table commune du menu. Les décors cuits (zz_gc_*) sont repris tels quels :
  ils ne contiennent que nos paquets et ne renvoient au jeu que par les chemins vérifiés dans RAPPORT.md.

  Ordre (le même que les constructions habituelles) :
    1. chaque spéciale « ajoutée » de Z:\acrxs\construction\speciales_ajoutees qui a un projet (_projet) :
       pc\scripts\4_construire.ps1 du projet, avec les options de son 7_tout_refaire.ps1 ; sa spécification du menu est
       reposée dans speciales_ajoutees ; relever_placement.py --verifier dit si le décor doit être reposé ;
    2. chaque greffe sur Munster (_hote Munster) : greffe_munster.ps1 sur la construction du point 1 ;
    3. le Grand Caunet : 4_construire.ps1 -Asphalte, qui refait aussi la table commune avec toutes les spécifications.
  Le résultat est rangé dans Z:\acrxs\unreal\dist\maj_<build>_<date>\ (liens physiques) avec les décors repris de la
  réserve des mods mis de côté (ou de ~mods). -Installer le pose ensuite dans ~mods, jeu fermé.

  Refuse si la chaîne n'est pas réglée sur la version installée (basculer_version.ps1) ; écarte d'office les caches
  d'extraction qui viennent d'une autre version du jeu.

.EXAMPLE
  pwsh -File reconstruire_speciales.ps1 -Plan          (ce qui serait fait, sans rien lancer)
  pwsh -File reconstruire_speciales.ps1                (reconstruit et range, sans installer)
  pwsh -File reconstruire_speciales.ps1 -Installer     (puis installe dans ~mods ; demande confirmation)
#>
param([switch]$Plan, [switch]$Installer, [string[]]$Seulement, [switch]$Oui)
. "$PSScriptRoot\commun_maj.ps1"
$ErrorActionPreference = 'Stop'
if ($Seulement) { $Seulement = @($Seulement | ForEach-Object { $_ -split ',' } | ForEach-Object { $_.Trim() } | Where-Object { $_ }) }   # -File passe « A,B » en une chaîne
Start-Journal 'reconstruire_speciales'
if (Test-JeuLance) { Echec "fermer le jeu d'abord" }
$e = Get-EtatSteam
$build = $e.buildid
if (-not (Test-SteamStable $e)) { Echec "Steam n'a pas fini sa mise à jour (StateFlags $($e.etat))" }

Etape "Version"
foreach ($p in Get-Projets) {
    $b = Get-BuildChaine $p.FullName
    if ($b -ne $build) { Echec "$($p.Name) est réglé sur la version $b, le jeu est en $build : basculer_version.ps1 -Appliquer d'abord" }
}
$usmap = Join-Path $script:Travail "mappings\acr_$build.usmap"
if (-not (Test-Path $usmap)) { Echec "$usmap absent : apres_mise_a_jour.ps1 d'abord" }
Ok "jeu et chaîne en version $build ($(@(Get-Projets).Count) projets) ; $usmap"

Etape "Caches d'extraction"
$tailles = @{}
Get-ChildItem (Get-Paks) -File -Filter '*.utoc' | Where-Object { $_.BaseName -match $script:ConteneurOrigine } | ForEach-Object { $tailles[$_.BaseName] = $_.Length }
foreach ($x in $script:Caches) {
    $d = Join-Path $script:Travail "construction\$x"
    $s = Join-Path $d '.source.json'
    if (-not (Test-Path $s)) { continue }
    # le tampon écrit par Write-VanillaStamp liste « <conteneur> <taille du .utoc> » : il doit correspondre au jeu installé
    $liste = @((Get-Content $s -Raw | ConvertFrom-Json).containers)
    $perime = $liste.Count -ne $tailles.Count -or @($liste | Where-Object { $n, $t = $_ -split ' '; $tailles[$n] -ne [long]$t }).Count -gt 0
    if (-not $perime) { Ok "$x : de la version installée"; continue }
    if ($Plan) { Attention "$x : d'une autre version du jeu (serait écarté)"; continue }
    $dest = Join-Path $script:Versions "$build\caches_perimes\$x`_$(Get-Date -Format yyyyMMdd_HHmmss)"
    New-Item -ItemType Directory -Force (Split-Path $dest) | Out-Null
    Move-Item $d $dest
    Attention "$x venait d'une autre version du jeu : écarté dans $dest"
}

Etape "Spéciales à reconstruire"
$ajouts = Join-Path $script:Travail 'construction\speciales_ajoutees'
$specs = @(Get-ChildItem $ajouts -Filter '*.json' -File | ForEach-Object { $j = Get-Content $_.FullName -Raw -Encoding utf8 | ConvertFrom-Json; $j | Add-Member -NotePropertyName _fichier -NotePropertyValue $_.FullName -PassThru })
$taches = @()
function Get-Options([string]$projet) {
    # options de 4_construire.ps1 telles que les passe le 7_tout_refaire.ps1 du projet
    $t = Get-Content (Join-Path $projet 'pc\scripts\7_tout_refaire.ps1') -Raw -Encoding utf8
    if ($t -match "& 'pc\\scripts\\4_construire\.ps1'([^`"]*)`"") { return $Matches[1].Trim() }
    Echec "options de 4_construire.ps1 introuvables dans $projet\pc\scripts\7_tout_refaire.ps1"
}
foreach ($s in $specs | Where-Object { $_._projet }) {
    $taches += [pscustomobject]@{ genre = 'hafren'; id = $s.Id; projet = $s._projet; spec = $s; options = Get-Options $s._projet }
}
foreach ($s in $specs | Where-Object { $_._hote -like 'Munster*' }) {
    $taches += [pscustomobject]@{ genre = 'greffe'; id = $s.Id; projet = $null; spec = $s; options = $null }
}
$taches += [pscustomobject]@{ genre = 'grandcaunet'; id = 'AcrXsGrandCaunet'; projet = $script:GrandCaunet; spec = $null; options = Get-Options $script:GrandCaunet }
$inconnues = @($specs | Where-Object { -not $_._projet -and $_._hote -notlike 'Munster*' })
foreach ($s in $inconnues) { Attention "$($s.Id) : ni projet ni hôte Munster dans $($s._fichier) : laissée de côté" }
if ($Seulement) { $taches = @($taches | Where-Object { $_.id -in $Seulement }) }
foreach ($t in $taches) { Write-Host ("  {0,-11} {1,-20} {2}" -f $t.genre, $t.id, $(if ($t.projet) { "$($t.projet) ; 4_construire.ps1 $($t.options)" } else { "greffe_munster.ps1 sur $($t.spec._construction)" })) }

# décor d'une spéciale : conteneur zz_gc_* repris de la réserve, de ~mods ou du dernier rangement
function Find-Decor([string]$nom) {
    foreach ($d in (Join-Path $script:Retires 'Speciales\acr\Content\Paks\~mods'), (Join-Path (Get-Paks) '~mods')) {
        $f = @(Get-ChildItem $d -File -Filter "$nom.*" -ErrorAction SilentlyContinue)
        if ($f.Count -eq 3) { return $f }
    }
    $f = @(Get-ChildItem (Join-Path $script:Travail 'unreal\dist') -Recurse -File -Filter "$nom.utoc" -ErrorAction SilentlyContinue | Sort-Object LastWriteTime -Descending)
    if ($f) { return @(Get-ChildItem $f[0].DirectoryName -File -Filter "$nom.*") }
    return @()
}
$decors = [ordered]@{ 'zz_gc_gc_P' = Find-Decor 'zz_gc_gc_P' }
foreach ($s in $specs) { foreach ($c in @($s._conteneurs) | Where-Object { $_ -like 'zz_gc_*' }) { $decors[$c] = Find-Decor $c } }
foreach ($k in $decors.Keys) {
    if ($decors[$k].Count -ne 3) { Echec "décor $k introuvable (réserve des mods, ~mods, unreal\dist)" }
    Write-Host "  décor repris : $k ($($decors[$k][0].DirectoryName))"
}
Etape "Lignes modèles de la table commune"
# rally-tables copie le lieu et la spéciale du Grand Caunet de lignes modèles : celles du registre BioBio s'il est installé
# et fait pour cette version du jeu (docs/19 du Grand Caunet), sinon celles du jeu (lieu Alsace, spéciale de Munster :
# modeles_du_jeu de rallye_grand_caunet.json, retouche 0012 de acr-ref ; 6_table_asphalte.ps1 choisit lui-même).
$rallye = Get-Content (Join-Path $script:GrandCaunet 'pc\scripts\rallye_grand_caunet.json') -Raw -Encoding utf8 | ConvertFrom-Json
$registre = @(Get-ChildItem (Get-Paks) -File -Filter 'pakchunk99-SandoRegistry*.utoc')
$avec0012 = [Text.Encoding]::Latin1.GetString([IO.File]::ReadAllBytes((Join-Path $script:Travail 'bin\acr-ref\acr-ref.dll'))).Contains('SwapHandle')   # nom de méthode de la retouche 0012
if (-not $registre -or $rallye.modeles_du_jeu.par_defaut) {
    if (-not $rallye.modeles_du_jeu -or -not $avec0012) { Echec "pas de lignes modèles du jeu (modeles_du_jeu de rallye_grand_caunet.json, ou acr-ref sans la retouche 0012) alors qu'elles doivent servir" }
    $pourquoi = if ($rallye.modeles_du_jeu.par_defaut) { "choix du 27/11/2026 (modeles_du_jeu.par_defaut)" } else { "registre BioBio absent" }
    Ok "$pourquoi : la table part des lignes modèles du jeu (lieu $($rallye.modeles_du_jeu.location.template), spéciale $($rallye.modeles_du_jeu.track.template)) ; BioBio n'a pas de lieu au menu"
} else {
    Ok "registre BioBio présent : $($registre[0].Name) du $($registre[0].LastWriteTime.ToString('dd/MM/yyyy')). S'il lui manque des lignes du jeu (autre version), 6_table_asphalte.ps1 le laisse de côté et prend les lignes modèles du jeu"
}
if ($Plan) { Ok "plan seulement (-Plan) : rien n'a été lancé"; Stop-Journal; exit 0 }

$dossier = Join-Path $script:Versions "$build\reconstruction"
New-Item -ItemType Directory -Force $dossier | Out-Null
$resultats = @()
function Test-Journal([string]$f) {
    $mal = @(Select-String -Path $f -Pattern '^\s*FAIL|ÉCHEC|Traceback' | Select-Object -First 3)
    return $mal
}
foreach ($t in $taches) {
    $log = Join-Path $dossier "$($t.id).log"
    Etape "$($t.id) ($($t.genre))"
    $t0 = Get-Date
    if ($t.genre -eq 'greffe') {
        $decor = @($t.spec._conteneurs | Where-Object { $_ -like 'zz_gc_*' })[0]
        $utoc = @($decors[$decor] | Where-Object Extension -eq '.utoc')[0].FullName
        # nom et longueur au menu repris de la spécification installée (greffe_munster.ps1 prendrait sinon le nom de la
        # spéciale sur Hafren : deux « La Sainte Baume » au menu)
        & pwsh -NoProfile -ExecutionPolicy Bypass -File (Join-Path $script:Depot 'skill-speciale-rallye\hote_munster\greffe_munster.ps1') `
            -Construction $t.spec._construction -Id $t.id -NiveauDecor $t.spec._decor -ConteneurDecor $utoc `
            -NomMenu $t.spec.Track.Name -LongueurKm ([double]$t.spec.Variants[0].Length) *> $log
        $code = $LASTEXITCODE
        $dist = Join-Path $script:Travail "construction\greffe_$($t.id.ToLower())\dist"
    } else {
        Push-Location $t.projet
        try { & pwsh -NoProfile -ExecutionPolicy Bypass -Command "& 'pc\scripts\4_construire.ps1' $($t.options)" *> $log; $code = $LASTEXITCODE }
        finally { Pop-Location }
        $dist = if ($t.genre -eq 'grandcaunet') { Join-Path $script:Travail 'construction\dist' } else { Join-Path $script:Travail "construction\ajout_$($t.id.ToLower())\dist" }
    }
    $mal = Test-Journal $log
    $duree = [int]((Get-Date) - $t0).TotalSeconds
    if ($code -ne 0 -or $mal) {
        $resultats += [pscustomobject]@{ id = $t.id; ok = $false; detail = "code $code ; $(($mal | ForEach-Object { $_.Line.Trim() }) -join ' | ')"; log = $log }
        Attention "$($t.id) en échec (code $code) : $log"
        if ($t.genre -eq 'hafren') { Echec "$($t.id) en échec : on s'arrête (la greffe et la table commune en dépendent). Journal : $log" }
        continue
    }
    # spécification du menu reposée là où 6_table_asphalte.ps1 la lit (comme installer_auto.ps1 du skill)
    if ($t.spec) {
        $neuve = Join-Path $dist "$($t.id.ToLower()).json"
        if (-not (Test-Path $neuve)) { Echec "$neuve absente après la construction de $($t.id)" }
        $j = Get-Content $neuve -Raw -Encoding utf8 | ConvertFrom-Json
        foreach ($p in $t.spec.PSObject.Properties | Where-Object { $_.Name -like '_*' -and $_.Name -ne '_fichier' -and -not $j.PSObject.Properties[$_.Name] }) {
            $j | Add-Member -NotePropertyName $p.Name -NotePropertyValue $p.Value
        }
        $j._construit_le = (Get-Date).ToString('s')
        # ce qui est inscrit au menu doit rester le même (nom, longueur, niveau, variante) : sinon on le dit
        $ancien = $t.spec.PSObject.Properties | Where-Object { $_.Name -notlike '_*' } | ForEach-Object { "$($_.Name)=$($_.Value | ConvertTo-Json -Depth 12 -Compress)" }
        $nouveau = $j.PSObject.Properties | Where-Object { $_.Name -notlike '_*' } | ForEach-Object { "$($_.Name)=$($_.Value | ConvertTo-Json -Depth 12 -Compress)" }
        $ecart = @(Compare-Object @($ancien) @($nouveau) | Where-Object SideIndicator -eq '=>' | ForEach-Object InputObject)
        if ($ecart) { Attention "$($t.id) : inscription au menu changée : $($ecart -join ' | ')" }
        $j | ConvertTo-Json -Depth 12 | Set-Content $t.spec._fichier -Encoding utf8
    }
    # le décor est-il toujours posé au bon endroit ? (placement calculé par stage-build)
    $placement = ''
    if ($t.projet) {
        $rapport = @(Get-ChildItem (Join-Path $script:Travail "construction\ajout_$($t.id.ToLower())") -Filter 'stage-*.report.json' -File | Sort-Object LastWriteTime -Descending)[0]
        $outil = Join-Path $t.projet 'pc\etape2_unreal\outils\relever_placement.py'
        if ($rapport -and (Test-Path $outil)) {
            $sortie = & python -I $outil --rapport $rapport.FullName --verifier 2>&1 | ForEach-Object { "$_" }
            $placement = if ($LASTEXITCODE -eq 0) { "décor en place" } else { "DÉCOR À REPOSER : $($sortie -join ' ')" }
        }
    }
    $resultats += [pscustomobject]@{ id = $t.id; ok = $true; detail = "$duree s$(if ($placement) { " ; $placement" })"; log = $log; dist = $dist }
    Ok "$($t.id) : $duree s$(if ($placement) { " ; $placement" })"
}

Etape "La table commune garde-t-elle toutes les lignes du jeu ?"
# notre table remplace celles du jeu en entier : partie d'un registre d'une autre version, elle cacherait des lignes
# (spéciales, variantes, lieux) de la version installée
$table = @(Get-ChildItem (Join-Path $script:Travail 'construction\dist') -File -Filter 'zz_acrxs_grandcaunet_table_9_P.*')
if ($table.Count -eq 3 -and (-not $Seulement -or 'AcrXsGrandCaunet' -in $Seulement)) {
    $vj = New-VueOrigine $script:Jeu (Join-Path $dossier 'vue_jeu')
    $vt = New-VueOrigine $script:Jeu (Join-Path $dossier 'vue_table')
    $table | ForEach-Object { New-Item -ItemType HardLink -Path (Join-Path (Get-Paks $vt) $_.Name) -Target $_.FullName | Out-Null }
    Export-Donnees $vj $usmap (Join-Path $dossier 'tables_jeu') | Out-Null
    Export-Donnees $vt $usmap (Join-Path $dossier 'tables_avec_la_notre') | Out-Null
    $cachees = @()
    foreach ($nomT in $script:Tables.Keys) {
        $fj = Join-Path $dossier "tables_jeu\$nomT.json"; $ft = Join-Path $dossier "tables_avec_la_notre\$nomT.json"
        if (-not (Test-Path $fj) -or -not (Test-Path $ft)) { continue }
        $lj = @((Get-Content $fj -Raw -Encoding utf8 | ConvertFrom-Json)[0].Rows.PSObject.Properties.Name)
        $lt = @((Get-Content $ft -Raw -Encoding utf8 | ConvertFrom-Json)[0].Rows.PSObject.Properties.Name)
        $manquent = @($lj | Where-Object { $_ -notin $lt })
        if ($manquent) { $cachees += "$nomT : $($manquent -join ', ')" } else { Ok "$nomT : les $($lj.Count) lignes du jeu sont là ($($lt.Count) en tout)" }
    }
    if ($cachees) { Echec "la table commune cache des lignes du jeu (registre BioBio d'une autre version ?) : $($cachees -join ' | ')" }
} elseif ($table.Count -ne 3) { Attention "table commune absente de construction\dist : non contrôlée" }

Etape "Rangement"
$noms = @('zz_acrxs_grandcaunet_P', 'zz_acrxs_grandcaunet_table_9_P')
foreach ($s in $specs) { $noms += @($s._conteneurs | Where-Object { $_ -like 'zz_acrxs_*' }) }
$version = Join-Path $script:Travail "unreal\dist\maj_${build}_$(Get-Date -Format yyyyMMdd_HHmm)"
New-Item -ItemType Directory -Force $version | Out-Null
$sources = @{ 'zz_acrxs_grandcaunet_P' = 'construction\dist'; 'zz_acrxs_grandcaunet_table_9_P' = 'construction\dist' }
foreach ($s in $specs) {
    $r = @($s._conteneurs | Where-Object { $_ -like 'zz_acrxs_*' })[0]
    $sources[$r] = if ($s._hote -like 'Munster*') { "construction\greffe_$($s.Id.ToLower())\dist" } else { "construction\ajout_$($s.Id.ToLower())\dist" }
}
$manque = @()
foreach ($n in $noms | Select-Object -Unique) {
    $f = @(Get-ChildItem (Join-Path $script:Travail $sources[$n]) -File -Filter "$n.*" -ErrorAction SilentlyContinue)
    $neufs = @($f | Where-Object { $_.LastWriteTime -gt (Get-Date).AddHours(-12) })
    if ($f.Count -ne 3 -or $neufs.Count -ne 3) { $manque += "$n ($($f.Count) fichiers, $($neufs.Count) récents)"; continue }
    $f | ForEach-Object { New-Item -ItemType HardLink -Path (Join-Path $version $_.Name) -Target $_.FullName | Out-Null }
}
foreach ($k in $decors.Keys) { $decors[$k] | ForEach-Object { New-Item -ItemType HardLink -Path (Join-Path $version $_.Name) -Target $_.FullName | Out-Null } }
$resultats | ConvertTo-Json -Depth 4 | Set-Content (Join-Path $version 'reconstruction.json') -Encoding utf8
if ($manque) { Echec "conteneurs manquants ou anciens : $($manque -join ', ') (voir $dossier)" }
if (@($resultats | Where-Object { -not $_.ok })) { Echec "constructions en échec : $((@($resultats | Where-Object { -not $_.ok }) | ForEach-Object id) -join ', ') (voir $dossier)" }
Ok "$(@(Get-ChildItem $version -File -Filter '*.utoc').Count) conteneurs rangés dans $version"
$reposer = @($resultats | Where-Object { $_.detail -like '*DÉCOR À REPOSER*' })
if ($reposer) { Attention "décor à reposer pour $(($reposer | ForEach-Object id) -join ', ') : chaine_decor.ps1 -SansPaquet du projet, puis remplacer son zz_gc_* (LISEZMOI § 4)" }

if (-not $Installer) { Write-Host "Pour installer (jeu fermé) : reconstruire_speciales.ps1 -Installer, ou poser à la main les fichiers de $version dans ~mods." -ForegroundColor Cyan; Stop-Journal; exit 0 }

Etape "Installation dans ~mods"
if (Test-JeuLance) { Echec "fermer le jeu d'abord" }
$mods = Join-Path (Get-Paks) '~mods'
New-Item -ItemType Directory -Force $mods | Out-Null
$deja = @(Get-ChildItem $mods -File -Filter 'zz_*')
if ($deja) { Echec "~mods contient déjà $($deja.Count) fichiers zz_* : mods_du_jeu.ps1 -Action Retirer -Quoi Speciales d'abord" }
$aPoser = @(Get-ChildItem $version -File | Where-Object Extension -in '.pak', '.ucas', '.utoc')
$aPoser | ForEach-Object { Write-Host ("  {0,16:N0}  {1}" -f $_.Length, $_.Name) }
if (-not (Confirmer "Poser ces $($aPoser.Count) fichiers dans $mods ?" -Oui:$Oui)) { Echec "abandon à la demande" }
$aPoser | ForEach-Object { New-Item -ItemType HardLink -Path (Join-Path $mods $_.Name) -Target $_.FullName | Out-Null }
@{ build = $build; version = (Split-Path $version -Leaf); date = (Get-Date).ToString('s'); fichiers = @($aPoser.Name) } |
    ConvertTo-Json | Set-Content (Join-Path $script:Versions "$build\installation.json") -Encoding utf8
Ok "installé : $(Split-Path $version -Leaf). Le registre BioBio et son paquet restent de côté (LISEZMOI § 4)."
Stop-Journal
