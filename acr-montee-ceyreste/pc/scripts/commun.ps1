# commun.ps1 - réglages et fonctions partagés par les scripts du kit (à « dot-sourcer » : . "$PSScriptRoot\commun.ps1").
#
# NON TESTÉ : ces scripts ont été écrits sur un serveur Linux, sans Windows ni le jeu. Ils n'ont jamais été exécutés.
# Ils sont prudents : ils n'écrivent jamais dans les archives d'origine du jeu (seulement dans Paks\~mods, et seulement
# après confirmation), et ils consignent tout dans un journal.
#
# Compatible Windows PowerShell 5.1 (pour 1_prerequis.ps1, qui installe PowerShell 7) et PowerShell 7.

# --- valeurs par défaut (modifiables par paramètre dans chaque script) -----------------------------------------------
$script:Projet = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path           # racine du projet acr-montee-ceyreste
# Jeu : variable d'environnement ACR_JEU, sinon l'emplacement Steam par défaut. L'atelier (dossier de travail) DOIT être
# sur le même disque que le jeu, car leur outil crée des « liens physiques » (hard links) vers les archives du jeu, qui
# ne traversent pas les disques : ACR_ATELIER, sinon <disque du jeu>\acrxs_ceyreste. Il est PROPRE à la montée : rien
# n'y est partagé avec l'atelier du Grand Caunet (acrxs), qu'aucun script de ce kit ne lit ni n'écrit.
$script:JeuParDefaut = if ($env:ACR_JEU) { $env:ACR_JEU } else { 'C:\Program Files (x86)\Steam\steamapps\common\Assetto Corsa Rally' }
$script:TravailParDefaut = if ($env:ACR_ATELIER) { $env:ACR_ATELIER } else { Join-Path (Split-Path -Qualifier $script:JeuParDefaut) 'acrxs_ceyreste' }
$script:DepotAcrXs = 'https://github.com/nitnerolf420/acr-extrastages'           # dépôt étudié (licences MIT / Apache-2.0)
$script:DepotAcrXsAmont = 'https://github.com/cherrymcgerry/acr-extrastages'     # dépôt d'origine, si le premier manque
$script:CommitAcrXs = '1324f07d35549a24bd7d2f7d11fe7faaf3e44265'                 # version exacte étudiée (31/10/2026)
# Version du jeu visée : UNE seule valeur, lue dans epreuve.json (pc.build_jeu ; 25170642 = jeu 0.6, celle de tous les
# essais en jeu du Grand Caunet et de La Sainte Baume). ACR_BUILD la remplace sans toucher au fichier. Elle nomme le
# fichier de correspondance (mappings\acr_<build>.usmap) et le contrôle de 0_controle.ps1. Passage à la 0.7 : prévu,
# non essayé (docs/guide_pc.md § 7).
# Noms propres à la montée, lus dans epreuve.json : identifiant, conteneurs du mod, noms affichés.
$script:Epreuve = $script:Projet
$e = Get-Content (Join-Path $script:Projet 'epreuve.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$script:BuildJeu = if ($env:ACR_BUILD) { $env:ACR_BUILD } elseif ($e.pc.build_jeu) { "$($e.pc.build_jeu)" } else { '25170642' }
$script:IdSpeciale = $e.stage_id                                                 # ceyreste_rally_01_route_0
$script:LieuIr = $e.id_lieu                                                      # ceyreste
$script:NomConteneur = $e.pc.nom_conteneur                                       # zz_acrxs_ceyreste_P
$script:NomTable = $e.pc.nom_table                                               # zz_acrxs_ceyreste_table_9_P (table autonome)
$script:NomDecor = "$($e.pc.prefixe_decor)_$($e.pc.nom_decor)_P"                 # zz_cey_cey_P
$script:NomMenu = $e.pc.nom_menu                                                 # Montée historique de Ceyreste
$script:TableAutonome = $e.pc.table_autonome                                     # lieu et modèles de la table autonome
$script:FichierNoms = Join-Path $script:Projet $e.pc.fichier_noms
$script:DossierIr = Join-Path $script:Projet "export\stage_ir\$($script:LieuIr)"

# Mode « ajout » (repris du Grand Caunet, docs/20_plusieurs_speciales.md de ce projet-là, vu en jeu le 18/11/2026 pour
# le Grand Caunet et depuis le 19/11 pour La Sainte Baume). La montée est construite et contrôlée sur Hafren South comme
# avant, puis copiée avec tout le niveau sous /Game/AcrXs/Stages/<IdAjout>/<IdAjout> (pc\scripts\ajout_copie.ps1) : le
# niveau du jeu n'est plus réécrit, et Hafren South aller et inverse, le Grand Caunet, La Sainte Baume et BioBio restent
# jouables. Le décor est cuit dans la cellule 1LS8… de cette copie. '' : ancien montage (la montée à la place de la
# variante 1/2 de Hafren South, exclusive du Grand Caunet : bascule_*.ps1).
$script:IdAjout = "$($e.pc.id_ajout)"                                           # Ceyreste
$script:IdGrandCaunet = 'AcrXsGrandCaunet'                                       # copie du Grand Caunet (lu, jamais écrit)
$script:VarianteModeleAjout = 'AcrXsGrandCaunetFullForward'                      # variante modèle dans la table commune
$script:LieuAjout = 'GrandCaunet'                                                # lieu commun « Sainte Baume Rallye »
$script:NomTableCommune = 'zz_acrxs_grandcaunet_table_9_P'                       # table commune, faite par le Grand Caunet
$script:CelluleDecor = '1LS8FPM8JIMX697U3QIPKC01K'                               # cellule toujours chargée qui reçoit le décor
# Hôte : '' = copie de Hafren South (défaut, vu en jeu sur les deux autres spéciales). 'Munster' = greffe sur une copie
# du niveau Munster (pc\hote_munster\, kit du skill speciale-rallye du 25/11/2026) : ESSAI, JAMAIS VU EN JEU, Essai libre
# seulement (parc d'assistance de Munster caché) ; à ne choisir que pour un essai comparatif (docs/guide_pc.md § 6).
$script:Hote = if ($env:ACR_HOTE) { $env:ACR_HOTE } else { '' }
# Conteneurs du Grand Caunet : jamais écrits ni supprimés par ce kit. En mode ajout, aucun conflit de niveau ni de cellule ;
# seule la table du menu est partagée (voir 6_table_asphalte.ps1 et installer.ps1). bascule_*.ps1 : ancien montage.
$script:ConteneursGrandCaunet = @('zz_acrxs_grandcaunet_P', 'zz_acrxs_grandcaunet_table_9_P', 'zz_gc_gc_P')
$script:ConteneursCeyreste = @($script:NomConteneur, $script:NomTable, $script:NomDecor)

# --- journal ----------------------------------------------------------------------------------------------------------
function Start-Journal([string]$Travail, [string]$Nom) {
    $dir = Join-Path $Travail 'journal'
    New-Item -ItemType Directory -Force $dir | Out-Null
    $script:Journal = Join-Path $dir ("{0}_{1}.log" -f $Nom, (Get-Date -Format 'yyyyMMdd_HHmmss'))
    Start-Transcript -Path $script:Journal -Append | Out-Null
    Write-Host "Journal : $script:Journal"
}

function Stop-Journal { try { Stop-Transcript | Out-Null } catch { } }

function Etape([string]$texte) { Write-Host ""; Write-Host "=== $texte ===" -ForegroundColor Cyan }
function Ok([string]$texte) { Write-Host "  OK   $texte" -ForegroundColor Green }
function Attention([string]$texte) { Write-Host "  ATTENTION  $texte" -ForegroundColor Yellow }
function Echec([string]$texte) { Write-Host "  ÉCHEC $texte" -ForegroundColor Red; Stop-Journal; throw $texte }

# Lance un programme, recopie sa sortie à l'écran et dans le journal, et s'arrête s'il échoue.
function Lancer([string]$exe, [string[]]$arguments, [string]$quoi) {
    Write-Host "  > $exe $($arguments -join ' ')" -ForegroundColor DarkGray
    # la sortie passe par l'hôte PowerShell, donc aussi par le journal (Start-Transcript)
    & $exe @arguments 2>&1 | ForEach-Object { "$_" } | Out-Host
    if ($LASTEXITCODE -ne 0) { Echec "$quoi (code de sortie $LASTEXITCODE ; voir le journal $script:Journal)" }
}

# Demande une confirmation explicite (o / n). -Oui sur la ligne de commande la donne d'avance.
function Confirmer([string]$question, [switch]$Oui) {
    if ($Oui) { return $true }
    $r = Read-Host "$question [o/n]"
    return $r -match '^(o|oui|y|yes)$'
}

function Test-Commande([string]$nom) { return [bool](Get-Command $nom -ErrorAction SilentlyContinue) }

# Le jeu tourne-t-il ? (mêmes noms de processus que leur lanceur, tools/launcher/Preflight.cs)
function Test-JeuLance { return (Get-Process -Name 'acr', 'acr-Win64-Shipping' -ErrorAction SilentlyContinue).Count -gt 0 }

# Version de construction du jeu, lue dans steamapps\appmanifest_3917090.acf (deux niveaux au-dessus du jeu).
function Get-BuildJeu([string]$Jeu) {
    $acf = Join-Path (Split-Path (Split-Path $Jeu)) 'appmanifest_3917090.acf'
    if (-not (Test-Path $acf)) { return $null }
    $m = Select-String -Path $acf -Pattern '"buildid"\s+"(\d+)"' | Select-Object -First 1
    if ($m) { return $m.Matches[0].Groups[1].Value } else { return $null }
}

function Get-Source([string]$Travail) { Join-Path $Travail 'acr-extrastages' }
function Get-Usmap([string]$Travail) { Join-Path $Travail "mappings\acr_$($script:BuildJeu).usmap" }
function Get-Paks([string]$Jeu) { Join-Path $Jeu 'acr\Content\Paks' }
# Chemin Unreal du niveau qui reçoit le décor : la cellule de Hafren South, ou la même cellule dans la copie (mode ajout).
function Get-NiveauDecor { if ($script:IdAjout) { "/Game/AcrXs/Stages/$($script:IdAjout)/$($script:IdAjout)/_Generated_/$($script:CelluleDecor)" }
                          else { "/Game/Levels/WalesS4HafrenSouth/_Generated_/$($script:CelluleDecor)" } }
# Noms des conteneurs (route physique, décor cuit) : ceux d'epreuve.json, dans les deux montages (aucun n'est partagé).
function Test-GrandCaunet { $false }                    # ce kit n'est jamais celui du Grand Caunet
function Get-NomRoute { $script:NomConteneur }
function Get-NomDecor { $script:NomDecor }
# Dossier de travail de la construction de la route (mode ajout : construction\ajout_<id>).
function Get-DossierRoute([string]$Travail) {
    if ($script:IdAjout) { Join-Path $Travail "construction\ajout_$($script:IdAjout.ToLower())" } else { Join-Path $Travail 'construction' }
}
# Dossier des spéciales ajoutées au menu commun du Grand Caunet (dans l'atelier DU GRAND CAUNET, lu par son
# 6_table_asphalte.ps1) : une spécification acr-additive par spéciale.
function Get-DossierAjouts([string]$Travail) { Join-Path $Travail 'construction\speciales_ajoutees' }

# Arrête le script si $Jeu n'est pas un dossier du jeu (chemin vide ou faux) : rien ne doit alors être créé ni supprimé.
function Assert-Jeu([string]$Jeu) {
    if (-not $Jeu -or -not (Test-Path -LiteralPath (Join-Path (Get-Paks $Jeu) 'global.utoc'))) {
        Echec "pas de jeu à « $Jeu » (acr\Content\Paks\global.utoc introuvable) : donner le bon chemin avec -Jeu `"...`""
    }
}
