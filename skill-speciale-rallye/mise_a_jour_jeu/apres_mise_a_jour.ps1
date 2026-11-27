#Requires -Version 7.2
<#
.SYNOPSIS
  À lancer APRÈS la mise à jour du jeu par Steam, jeu fermé, mods retirés (avant_mise_a_jour.ps1). Diagnostic seulement :
  n'écrit ni dans le jeu ni dans les projets. Résultat : Z:\acrxs\versions_jeu\<nouvelle>\RAPPORT.md, avec un verdict par
  sujet (tables du menu, Hafren South, Munster, surfaces, éléments du jeu cités par nos décors, mods mis de côté).

  1. Relevé de la nouvelle version (comme avant_mise_a_jour.ps1) et vue d'origine (vue\, liens physiques).
  2. Instantané de l'ancienne version : intact (Steam a remplacé les fichiers) ou modifié sur place (empreintes).
  3. Caches d'extraction de la chaîne (construction\legacy-*) mis de côté dans versions_jeu\<ancienne>\caches_legacy :
     leur contrôle (Test-VanillaStamp) ne regarde pas la version du jeu ; laissés là, ils feraient construire les routes
     avec les paquets de Hafren de l'ancienne version.
  4. Fichier de correspondance de la nouvelle version (acr-mappings dump : LE JEU DÉMARRE puis se ferme ; on retente avec
     --allow-build-mismatch si les signatures d'ACR Extra Stages refusent la version ; -Usmap pour un fichier Dumper-7),
     contrôle (validate) sur la vue d'origine, et écarts de types avec l'ancien fichier (diff_usmap.txt).
  5. Conversion d'une table avec retoc --version UE5_6 (format des paquets inchangé ?).
  6. Export des tables du menu et des surfaces, liste des paquets des mods mis de côté, puis comparer_versions.py.

.EXAMPLE
  pwsh -File apres_mise_a_jour.ps1                  (après la mise à jour : diagnostic complet ; le jeu démarre une fois)
  pwsh -File apres_mise_a_jour.ps1 -Essai           (sur la version actuelle, sans mise à jour : essai à blanc du kit)
#>
param(
    [string]$Ancienne,        # version d'avant (défaut : celle de la chaîne, $script:BuildJeu du Grand Caunet)
    [string]$Usmap,           # fichier de correspondance fourni (Dumper-7) au lieu de acr-mappings dump
    [switch]$SansMappings,    # ne pas produire le fichier de correspondance (rapport limité aux empreintes)
    [switch]$Essai,           # même version : essai à blanc, rien n'est déplacé
    [switch]$Oui
)
. "$PSScriptRoot\commun_maj.ps1"
$ErrorActionPreference = 'Stop'
Start-Journal 'apres_mise_a_jour'
if (-not (Test-Path (Join-Path (Get-Paks) 'global.utoc'))) { Echec "pas de jeu à $script:Jeu" }
if (Test-JeuLance) { Echec "fermer le jeu d'abord" }
foreach ($o in $script:Retoc, $script:AcrRef, $script:AcrMappings, $script:AcrAdditive) { if (-not (Test-Path $o)) { Echec "$o absent" } }
$etat = [ordered]@{}

Etape "Versions"
$e = Get-EtatSteam
$nouvelle = $e.buildid
if (-not (Test-SteamStable $e)) { Echec "Steam n'a pas fini (StateFlags $($e.etat), cible $($e.cible)) : laisser finir la mise à jour, lancer le jeu une fois, le quitter" }
if (-not $Ancienne) { $Ancienne = Get-BuildChaine }
$dA = Join-Path $script:Versions $Ancienne
if ($nouvelle -eq $Ancienne -and -not $Essai) { Echec "le jeu est toujours en version $Ancienne : la mise à jour n'est pas faite (ou -Essai pour un essai à blanc)" }
$dB = Join-Path $script:Versions $(if ($nouvelle -eq $Ancienne) { "${nouvelle}_essai" } else { $nouvelle })
New-Item -ItemType Directory -Force $dB | Out-Null
Ok "ancienne $Ancienne, nouvelle $nouvelle (manifeste $($e.manifeste)) ; dossier $dB"
$usmapAncien = Join-Path $script:Travail "mappings\acr_$Ancienne.usmap"

# relevé de l'ancienne version : celui d'avant_mise_a_jour.ps1 ; à défaut, la vue Z:\acrxs\vanilla si elle n'a pas été
# refaite depuis (liens physiques vers les anciens fichiers, gardés quand Steam remplace les fichiers)
if (-not (Test-Path (Join-Path $dA 'liste_retoc.txt'))) {
    $secours = Join-Path $script:Travail 'vanilla'
    $u0 = Join-Path (Get-Paks $secours) 'pakchunk0-Windows.utoc'
    if (-not (Test-Path $u0)) { Echec "pas de relevé de la version $Ancienne ($dA) ni de vue $secours : comparaison impossible" }
    if ((Get-Empreinte $u0) -eq (Get-Empreinte (Join-Path (Get-Paks) 'pakchunk0-Windows.utoc')) -and -not $Essai) {
        Echec "pas de relevé de la version $Ancienne, et $secours montre déjà la nouvelle version : comparaison impossible"
    }
    Attention "pas de relevé d'avant la mise à jour : on prend $secours pour l'ancienne version"
    New-Item -ItemType Directory -Force $dA | Out-Null
    Save-ListeRetoc (Get-Paks $secours) (Join-Path $dA 'liste_retoc.txt') | Out-Null
    if (Test-Path $usmapAncien) { Export-Donnees $secours $usmapAncien (Join-Path $dA 'tables') | Out-Null }
}

Etape "Mods présents dans le jeu"
$presents = @(Get-ChildItem $script:Jeu -Recurse -File -Force | Where-Object { Test-NonSteam $_.FullName.Substring($script:Jeu.Length + 1) })
$presents | ForEach-Object { Write-Host "  $($_.FullName.Substring($script:Jeu.Length + 1))" -ForegroundColor DarkGray }
$nosMods = @($presents | Where-Object { $_.DirectoryName -like '*\~mods' -and $_.Name -like 'zz_*' })
if ($nosMods -and -not $Essai) { Echec "nos spéciales sont encore dans ~mods : mods_du_jeu.ps1 -Action Retirer -Quoi Speciales,Tiers (elles cachent les nouvelles tables)" }
if ($presents) { Attention "$($presents.Count) fichier(s) de mods présents (voir ci-dessus)" } else { Ok "aucun mod dans le jeu" }

Etape "Relevé de la nouvelle version"
Copy-Item (Get-Acf) (Join-Path $dB "appmanifest_$($script:AppId).acf") -Force
$r = Get-Releve
$r | ConvertTo-Json -Depth 6 | Set-Content (Join-Path $dB 'releve.json') -Encoding utf8
$vue = New-VueOrigine $script:Jeu (Join-Path $dB 'vue')
$n = Save-ListeRetoc (Get-Paks $vue) (Join-Path $dB 'liste_retoc.txt')
Ok "$(@($r.fichiers_steam).Count) fichiers Steam ; $n morceaux de paquets ; exe $($r.exe.nom) du $($r.exe.date)"

Etape "Instantané de l'ancienne version"
$inst = Join-Path $dA 'jeu'
$relA = Join-Path $dA 'releve.json'
if (-not (Test-Path $inst) -or -not (Test-Path $relA)) { $etat.instantane = "absent : pas d'instantané de la version $Ancienne (pour y revenir : download_depot, LISEZMOI § 6)" }
else {
    $ra = Get-Content $relA -Raw -Encoding utf8 | ConvertFrom-Json
    $temoins = @($ra.fichiers_steam | Where-Object { $_.sha256 -and ($_.chemin -match '\.(utoc|pak)$' -or $_.chemin -match '\\acr\.exe$') })
    $abimes = @($temoins | Where-Object { $p = Join-Path $inst $_.chemin; -not (Test-Path -LiteralPath $p) -or (Get-Empreinte $p) -ne $_.sha256 })
    $etat.instantane = if (-not $abimes) { "intact : la version $Ancienne est entière dans $inst ($($temoins.Count) fichiers témoins)" }
                       else { "modifié par Steam sur place ($($abimes.Count)/$($temoins.Count) témoins changés) : la version $Ancienne n'est plus sur le disque (pour y revenir : download_depot, LISEZMOI § 6)" }
}
if ($etat.instantane.StartsWith('intact')) { Ok $etat.instantane } else { Attention $etat.instantane }

Etape "Caches d'extraction de la chaîne"
$c = @($script:Caches | Where-Object { Test-Path (Join-Path $script:Travail "construction\$_") })
if (-not $c) { $etat.caches = 'aucun cache à écarter' }
elseif ($Essai) { $etat.caches = "essai à blanc : laissés en place ($($c -join ', '))" }
else {
    $dest = Join-Path $dA 'caches_legacy'
    New-Item -ItemType Directory -Force $dest | Out-Null
    foreach ($x in $c) {
        $d = Join-Path $dest $x
        if (Test-Path $d) { $d = "$d`_$(Get-Date -Format yyyyMMdd_HHmmss)" }
        Move-Item (Join-Path $script:Travail "construction\$x") $d
    }
    $etat.caches = "mis de côté dans $dest : $($c -join ', ') (la prochaine construction les refait depuis la nouvelle version)"
}
Ok $etat.caches

Etape "Fichier de correspondance (.usmap) de la version $nouvelle"
$cible = Join-Path $script:Travail "mappings\acr_$nouvelle.usmap"
$cache = Join-Path $script:Travail 'mappings\cache'
$journalMappings = Join-Path $dB 'acr_mappings.log'
if (Test-Path $cible) { $etat.mappings = "déjà présent : $cible" }
elseif ($Usmap) {
    if (-not (Test-Path $Usmap)) { Echec "fichier introuvable : $Usmap" }
    Copy-Item $Usmap $cible
    $etat.mappings = "fourni (-Usmap $Usmap)"
}
elseif ($SansMappings) { $etat.mappings = "non produit (-SansMappings) : tables non comparées ligne à ligne" }
else {
    if (-not (Confirmer "acr-mappings va lancer le jeu par Steam (hors ligne conseillé), lire ses types puis le fermer (1 à 5 min). Continuer ?" -Oui:$Oui)) { Echec "abandon à la demande" }
    & $script:AcrMappings dump --game $script:Jeu --out $cible --cache-dir $cache 2>&1 | ForEach-Object { "$_" } | Tee-Object -FilePath $journalMappings | Out-Host
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path $cible)) {
        Attention "acr-mappings refuse ou échoue (signatures vérifiées pour une autre version) : nouvel essai avec --allow-build-mismatch"
        if (Test-JeuLance) { Get-Process -Name 'acr', 'acr-Win64-Shipping' -ErrorAction SilentlyContinue | Stop-Process -Force; Start-Sleep 5 }
        & $script:AcrMappings dump --game $script:Jeu --out $cible --cache-dir $cache --allow-build-mismatch 2>&1 | ForEach-Object { "$_" } |
            Tee-Object -FilePath $journalMappings -Append | Out-Host
    }
    $etat.mappings = if (Test-Path $cible) { "produit par acr-mappings : $cible" } else { "NON PRODUIT : acr-mappings ne lit plus cette version (voir $journalMappings). Secours : Dumper-7 (pc\LISEZMOI.md des projets), puis -Usmap <fichier>" }
}
$etat.mappings_valide = $false
if (Test-Path $cible) {
    $sortie = & $script:AcrMappings validate --game $script:Jeu --usmap $cible --vanilla $vue --tool $script:AcrAdditive --cache-dir $cache 2>&1 | ForEach-Object { "$_" }
    $codeV = $LASTEXITCODE
    $sortie | Set-Content (Join-Path $dB 'validate.log') -Encoding utf8
    $mal = @($sortie | Select-String -Pattern 'could not read correctly|Exception' -SimpleMatch:$false)
    $etat.mappings_valide = ($codeV -eq 0 -and -not $mal)
    $suite = if ($etat.mappings_valide) { " ; contrôle (validate) réussi" } else { " ; CONTRÔLE EN ÉCHEC (code $codeV, $($mal.Count) avertissements : validate.log)" }
    $etat.mappings = "$($etat.mappings)$suite"
    if ($etat.mappings_valide) {
        @{ build = $nouvelle; date = (Get-Date).ToString('s'); vue = $vue } | ConvertTo-Json | Set-Content (Join-Path $script:Travail "mappings\acr_$nouvelle.valide.json") -Encoding utf8
    }
    if ((Test-Path $usmapAncien) -and $usmapAncien -ne $cible) {
        $d = & $script:AcrMappings diff $usmapAncien $cible --limit 400 2>&1 | ForEach-Object { "$_" }
        $d | Set-Content (Join-Path $dB 'diff_usmap.txt') -Encoding utf8
        $etat.diff_usmap_texte = $d -join "`n"
        Ok "écarts de types : $(Join-Path $dB 'diff_usmap.txt') ($(@($d).Count) lignes)"
    }
}
if ($etat.mappings_valide) { Ok $etat.mappings } else { Attention $etat.mappings }

Etape "Format des paquets (retoc to-legacy --version UE5_6)"
$t = Join-Path $dB 'essai_conversion'
if (Test-Path $t) { [IO.Directory]::Delete($t, $true) }
& $script:Retoc to-legacy --version UE5_6 --no-shaders --filter 'Common/DT_Levels' (Get-Paks $vue) $t 2>&1 | Out-Null
$f = Join-Path $t 'acr\Content\Data\Database\Main\Common\DT_Levels.uexp'
$etat.conversion = if (Test-Path $f) { "ok : DT_Levels converti ($((Get-Item $f).Length) octets)" } else { "ÉCHEC : retoc ne convertit plus les paquets en UE5_6 (moteur ou format changé)" }
if ($etat.conversion.StartsWith('ok')) { Ok $etat.conversion } else { Attention $etat.conversion }

Etape "Tables du menu et surfaces de la nouvelle version"
if ($etat.mappings_valide) {
    $k = Export-Donnees $vue $cible (Join-Path $dB 'tables')
    Ok "$k exports"
} else { Attention "sans fichier de correspondance validé : pas d'export (les tables ne sont comparées qu'aux empreintes)" }

Etape "Paquets des mods mis de côté ou présents"
$listeMods = Join-Path $dB 'mods_retoc.txt'
$utocs = @(if (Test-Path $script:Retires) { Get-ChildItem $script:Retires -Recurse -File -Filter '*.utoc' }) + @($presents | Where-Object Extension -eq '.utoc')
$lignes = foreach ($u in $utocs) { & $script:Retoc list --path $u.FullName 2>$null }
@($lignes) | Set-Content $listeMods -Encoding utf8
Ok "$($utocs.Count) conteneurs, $(@($lignes).Count) morceaux"

Etape "Comparaison"
$fEtat = Join-Path $dB 'etat_diagnostic.json'
$etat | ConvertTo-Json -Depth 4 | Set-Content $fEtat -Encoding utf8
$rapport = Join-Path $dB 'RAPPORT.md'
$env:PYTHONIOENCODING = 'utf-8'
& python -I (Join-Path $PSScriptRoot 'comparer_versions.py') --ancienne $dA --nouvelle $dB --depot $script:Depot --mods $listeMods `
    --etat $fEtat --sortie (Join-Path $dB 'comparaison') --rapport $rapport 2>&1 | ForEach-Object { "  $_" } | Out-Host
if ($LASTEXITCODE -ne 0) { Echec "comparer_versions.py en échec (code $LASTEXITCODE)" }
Ok "rapport : $rapport"
Write-Host "Suite : lire le rapport ; s'il ne signale rien de bloquant, basculer_version.ps1 puis reconstruire_speciales.ps1." -ForegroundColor Cyan
Stop-Journal
