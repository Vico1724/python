#Requires -Version 7.2
<#
.SYNOPSIS
  À lancer AVANT de laisser Steam mettre le jeu à jour, jeu fermé. Garde de quoi comparer et revenir en arrière, puis
  met les mods de côté pour que la nouvelle version démarre propre.

  1. Relevé de la version installée dans Z:\acrxs\versions_jeu\<build>\ : appmanifest de Steam (version, manifeste du
     dépôt pour revenir en arrière), fichiers du jeu avec leurs empreintes, mods présents (releve.json), liste de tous les
     paquets du jeu avec l'empreinte de chacun (liste_retoc.txt, par retoc), tables du menu et données des surfaces
     exportées en JSON (tables\, par acr-ref avec le fichier de correspondance de cette version).
  2. Instantané des fichiers livrés par Steam, par liens physiques (jeu\) : il ne prend pas de place tant que Steam ne
     remplace pas les fichiers. Si Steam les remplace (cas habituel), l'instantané garde l'ancienne version ; s'il les
     modifiait sur place, apres_mise_a_jour.ps1 le verra aux empreintes.
  3. Sauf -SansRetrait : mods_du_jeu.ps1 -Action Retirer -Quoi Speciales,Tiers (et Injecteurs avec -AussiInjecteurs).

  Rien n'est effacé, rien n'est écrit dans les projets. Peut être relancé tant que la version n'a pas changé.

.EXAMPLE
  pwsh -File avant_mise_a_jour.ps1                 (relevé, instantané, retrait des mods ; demande confirmation)
  pwsh -File avant_mise_a_jour.ps1 -SansRetrait    (relevé et instantané seulement : les spéciales restent jouables)
#>
param([switch]$SansRetrait, [switch]$AussiInjecteurs, [switch]$Oui)
. "$PSScriptRoot\commun_maj.ps1"
$ErrorActionPreference = 'Stop'
Start-Journal 'avant_mise_a_jour'
if (-not (Test-Path (Join-Path (Get-Paks) 'global.utoc'))) { Echec "pas de jeu à $script:Jeu" }
if (Test-JeuLance) { Echec "fermer le jeu d'abord" }
foreach ($o in $script:Retoc, $script:AcrRef) { if (-not (Test-Path $o)) { Echec "$o absent" } }

Etape "Version installée"
$e = Get-EtatSteam
$build = $e.buildid
Ok "version $build, manifeste du dépôt $($script:DepotSteam) : $($e.manifeste) (StateFlags $($e.etat))"
if (-not (Test-SteamStable $e)) {
    Attention "Steam a déjà une mise à jour en cours ou en attente (StateFlags $($e.etat), cible $($e.cible)) : les fichiers peuvent être en partie remplacés"
    if (-not (Confirmer "Continuer quand même ?" -Oui:$Oui)) { Echec "abandon" }
}
$chaine = Get-BuildChaine
if ($build -ne $chaine) { Attention "la chaîne est réglée sur $chaine, le jeu est en $build : ce relevé n'est pas celui de la version des spéciales" }
if ($e.mise_a_jour_auto -eq '1') { Ok "Steam : « mettre à jour au lancement » ; lancer le jeu = installer la mise à jour" }
$dossier = Join-Path $script:Versions $build
New-Item -ItemType Directory -Force $dossier | Out-Null
$autre = @(Get-ChildItem $script:Versions -Directory | Where-Object { $_.Name -match '^\d+$' -and $_.Name -ne $build -and (Test-Path (Join-Path $_.FullName 'releve.json')) })
if ($autre) { Write-Host "  autres versions déjà relevées : $(($autre | ForEach-Object Name) -join ', ')" }

Etape "Relevé des fichiers (empreintes)"
Copy-Item (Get-Acf) (Join-Path $dossier "appmanifest_$($script:AppId).acf") -Force
$r = Get-Releve
$r | ConvertTo-Json -Depth 6 | Set-Content (Join-Path $dossier 'releve.json') -Encoding utf8
Ok "$(@($r.fichiers_steam).Count) fichiers livrés par Steam, $(@($r.mods).Count) fichiers de mods ; exe $($r.exe.nom) du $($r.exe.date)"
foreach ($m in $r.mods) { Write-Host ("  mod : {0,16:N0}  {1}" -f $m.taille, $m.chemin) -ForegroundColor DarkGray }

Etape "Instantané par liens physiques (jeu\)"
$inst = Join-Path $dossier 'jeu'
$crees = 0; $deja = 0
foreach ($f in $r.fichiers_steam) {
    $src = Join-Path $script:Jeu $f.chemin
    $dst = Join-Path $inst $f.chemin
    if (Test-Path -LiteralPath $dst) {
        # déjà dans l'instantané : même fichier (même taille et même date), sinon on le refait
        $d = Get-Item -LiteralPath $dst
        if ($d.Length -eq $f.taille -and $d.LastWriteTimeUtc.ToString('s') -eq $f.date) { $deja++; continue }
        Remove-Item -LiteralPath $dst -Force
    }
    New-Item -ItemType Directory -Force (Split-Path $dst) | Out-Null
    New-Item -ItemType HardLink -Path $dst -Target $src | Out-Null
    $crees++
}
@{ build = $build; manifeste = $e.manifeste; date = (Get-Date).ToString('s'); fichiers = @($r.fichiers_steam).Count } |
    ConvertTo-Json | Set-Content (Join-Path $dossier 'INSTANTANE.json') -Encoding utf8
Ok "$crees liens créés, $deja déjà présents : $inst"

Etape "Liste des paquets du jeu avec leurs empreintes (retoc list)"
$n = Save-ListeRetoc (Get-Paks $inst) (Join-Path $dossier 'liste_retoc.txt')
Ok "$n morceaux de paquets : $(Join-Path $dossier 'liste_retoc.txt')"

Etape "Tables du menu et surfaces de la physique (acr-ref)"
$usmap = Join-Path $script:Travail "mappings\acr_$build.usmap"
if (Test-Path $usmap) {
    $k = Export-Donnees $inst $usmap (Join-Path $dossier 'tables')
    Ok "$k exports JSON dans $(Join-Path $dossier 'tables')"
} else { Attention "pas de fichier de correspondance pour la version $build ($usmap) : tables non exportées" }

if ($SansRetrait) {
    Etape "Bilan"
    Ok "version $build relevée ; mods laissés en place (-SansRetrait)"
    Write-Host "Avant la mise à jour : relancer sans -SansRetrait (ou mods_du_jeu.ps1 -Action Retirer)."
    Stop-Journal; exit 0
}

Etape "Retrait des mods"
$quoi = @('Speciales', 'Tiers') + @(if ($AussiInjecteurs) { 'Injecteurs' })
Stop-Journal
& (Join-Path $PSScriptRoot 'mods_du_jeu.ps1') -Action Retirer -Quoi $quoi -Oui:$Oui     # dans ce processus (un tableau ne passe pas par -File)
if ($LASTEXITCODE -ne 0) { throw "retrait des mods en échec (code $LASTEXITCODE)" }
Write-Host ""
Write-Host "Prêt pour la mise à jour. Dans Steam : laisser le jeu se mettre à jour, le lancer une fois (le menu doit montrer la" -ForegroundColor Cyan
Write-Host "Suède), le quitter, puis lancer apres_mise_a_jour.ps1. Pour revenir à la version $build : LISEZMOI.md, § 6." -ForegroundColor Cyan
