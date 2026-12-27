#Requires -Version 7.2
<#
.SYNOPSIS
  Installe dans <jeu>\acr\Content\Paks\~mods l'une des versions du décor gardées dans Z:\acrxs\unreal\dist :
    sol_jeu_gomme_munster  version courante (20/11/2026, 1 h 12, docs/23 § 23.11 à 23.14) : le build 25 avec la seule
                         gomme de la ligne idéale (SkidIntensity) ramenée à celle de Munster et de Hafren Sud (0,17 à
                         0,60, médiane 0,24, au lieu de 0,54 à 0,93), retenue par défaut ; table du 19/11 à 13 h 12
                         (avec La Sainte Baume) ; vue en jeu le 20/11 (même comportement que le build 25)
    sol_jeu_densifie_A9  expérience A au pas de Munster (19/11/2026, 21 h 13) : chaussée découpée 81 fois plus fin
                         (2 624 238 triangles, arêtes médianes 0,33 m), forme identique ; table du 19/11 à 13 h 12
    sol_jeu_densifie_A   expérience A de docs/22 (19/11/2026, 20 h 25) : le build 25 avec la chaussée physique découpée
                         25 fois plus fin (809 950 triangles au lieu de 32 398), forme identique à 0,06 mm près ; table
                         commune du 19/11 à 13 h 12 (avec La Sainte Baume) ; jamais vue en jeu
    sol_jeu              build 25 (décor du 18/11/2026 à 14 h 28, route physique à 19 h 43), sur sa
                         propre copie de Hafren South : plaques de rallye sur la voiture, parapet du PK 6 091 sans bloc
                         de béton (bout en biseau), commissaires du STOP à leur place galloise, pieds au sol ; jamais
                         vue en jeu
    sol_jeu_copie_du_18_11  le build 24 sur sa propre copie de Hafren South (18/11/2026 à 10 h 39, AcrXsNotreDameDOrgnon,
                         docs/20 § 20.8), Hafren South aller et inverse rendus au jeu ; commissaire du STOP du départ
                         placé sur l'axe (il part du bord droit et finit au milieu) ; vue en jeu le 18/11 : tout
                         fonctionne
    sol_jeu_cycle24_du_18_11  vingt-quatrième version (18/11/2026 à 1 h 48), en place de Hafren South : foule de
                         l'arrivée retirée, officiels hors de la chaussée, mur et rampe de la zone de départ, logo
                         officiel du rallye ; vue en jeu le 18/11 (Hafren South inverse sous la carte)
    sol_jeu_cycle23_du_17_11  vingt-troisième version (17/11/2026 au soir) : la vingt-deuxième, avec la météo Alsace
                         (été) et 30 °C de température de référence
    sol_jeu_cycle22_du_17_11  vingt-deuxième version (17/11/2026 à 20 h 17) : rallye propre « Sainte Baume Rallye »
                         (logo du roadbook, drapeau français), météo MonteCarlo ; jamais vue en jeu
    sol_jeu_cycle21_du_17_11  vingt et unième version (17/11/2026 à 16 h 06) : arbres du build 18 hors de la zone de
                         départ ; jamais vue en jeu
    sol_jeu_cycle20_du_17_11  vingtième version (17/11/2026 à 13 h 10) : officiels chargés partout (grille), parc
                         d'assistance au milieu du parking, ligne idéale plus marquée, houppiers écartés de tous les
                         murs ; jamais vue en jeu
    sol_jeu_vu_le_17_11_bis  dix-neuvième version (17/11/2026 à 3 h 18), vue en jeu le 17/11 : tenue de route un peu
                         meilleure, officiels absents, parc à moitié sur le parking, branches à travers les murs
    sol_jeu_vu_le_17_11  dix-huitième version (16/11/2026 à 23 h 10), vue en jeu le 17/11 : effets au sol bons,
                         sous-virage persistant
    sol_jeu_vu_le_16_11  dix-septième version (15/11/2026 à 22 h 22), vue en jeu le 16/11 : trop de débris et de
                         feuilles, sous-virage par rapport à Munster (météo galloise, 4 °C)
    sol_jeu_vu_le_15_11_soir  seizième version (15/11/2026 à 18 h 15), vue en jeu le soir : décalques du jeu sur la chaussée,
                         feuilles mortes, feux des véhicules éteints ; jamais vue en jeu
    sol_jeu_cycle15_du_15_11  quinzième version (15/11/2026 à 3 h 29) : personnages sans étiquette de parc,
                         mur invisible du Lion d'Or supprimé, branche barrée, parapets ; jamais vue en jeu
    sol_jeu_vu_le_15_11_nuit  quatorzième version, vue en jeu le 15/11/2026 vers 0 h 45 (du 14/11/2026 à 22 h 41) : commissaires et public du jeu, zones
                         de départ et d'arrivée, parois posées sur le talus, zone de départ, véhicules ; jamais vue en jeu
    sol_jeu_vu_le_14_11_20h  treizième version, vue en jeu le 14/11/2026 vers 20 h (du 14/11/2026 à 19 h 32) : murs hauts redevenus parois, parapets
                         corrigés, ponts, zone de départ, décor de course, Lion d'Or ; jamais vue en jeu
    sol_jeu_vu_le_14_11_soir  douzième version, vue en jeu le 14/11/2026 vers 17 h 15 (du 14/11/2026 à 17 h 04) : relief lointain d'après le relevé laser
                         jusqu'à 2 km, falaises reprises, zone de départ texturée, portiques retirés ; jamais vue en jeu
    sol_jeu_vu_le_14_11_midi  onzième version, vue en jeu le 14/11/2026 à midi (installée à 11 h 54) : la dixième, sans les arbustes plantés dans
                         les bâtiments et sur les murs, douze objets replacés ; jamais vue en jeu
    sol_jeu_cycle10_du_14_11  dixième version (14/11/2026 à 9 h 46) : la neuvième, plus 39 corrections de position
                         relues sur la reconnaissance (murs, parapets, glissières, aires, clôtures) ; jamais vue en jeu
    sol_jeu_cycle9_du_14_11  neuvième version (14/11/2026 à 8 h 28) : la huitième, plus douze endroits corrigés
                         d'après la relecture de la reconnaissance (parapets, murs, poteaux, aires) ; jamais vue en jeu
    sol_jeu_cycle8_du_14_11  huitième version (14/11/2026 à 7 h 09) : zone de départ modélisée, route moins lissée,
                         touffes d'herbe couchées sur les talus, relief lointain et parois repris, parapets en pierre ;
                         jamais vue en jeu
    sol_jeu_vu_le_14_11  septième version, vue en jeu le 14/11/2026 à 2 h 35 : route trop lissée, touffes d'herbe à plat
                         sur les talus, relief lointain trop géométrique, parapets moussus
    sol_jeu_vu_le_13_11_soir  sixième version, vue en jeu le 13/11/2026 au soir : parois relues sur la reconnaissance,
                         rocaille en pierres du jeu, touffes noires, route par moments bosselée
    sol_jeu_cycle5_du_13_11  cinquième version : carrefour du Lion d'Or repris, versants boisés, roche sur les
                         falaises, spéciale classée en asphalte ; seul le menu (pneus asphalte) en a été vu en jeu
    sol_jeu_vu_le_13_11_ter  quatrième version, vue en jeu le 13/11/2026 au soir : lignes blanches rétablies, bords
                         d'enrobé nets, arbres du bord choisis d'après leur forme mesurée, roche à l'échelle du jeu
    sol_jeu_vu_le_13_11_bis  troisième version, vue en jeu le 13/11/2026 après-midi : parois rocheuses sur le relief,
                         versants lointains verts ; lignes blanches absentes, bords en zigzag, arbres qui débordent
    sol_jeu_cycle1_du_13_11  première version faite après l'essai du 13/11/2026 au matin ; jamais vue en jeu
    sol_jeu_vu_le_13_11  celle que le directeur a vue en jeu le 13/11/2026 : falaises du massif, rochers de bord de
                         route, panneaux routiers, lisses en bois, rubalises et panneaux du rallye (12/11/2026, nuit)
    sol_jeu_releve_reco  bords repris d'après la vidéo des reconnaissances (glissières, parapets, murs, parois
                         rocheuses, 96 poteaux relevés, arbres de bord ; 12/11/2026, 17 h) ; jamais vue en jeu
    sol_jeu_avant_releve_reco  la suivante, plus les poteaux estimés et leurs câbles, les panneaux du rallye, les
                         barrières, la haie et les murs de l'ancien relevé (12/11/2026, 16 h) ; jamais vue en jeu
    sol_jeu_sans_mobilier  chaussée corrigée aux ponts, parapets bas en pierre et en béton, sol éclairci, lointain
                         éclairci (12/11/2026, 15 h) ; jamais vue en jeu
    sol_jeu_vu_le_12_11  celle que le directeur a vue en jeu le 12/11/2026 au matin, avec ses défauts
    sol_photo_plus       la même que la précédente, mais avec l'ancien sol portant la photo aérienne
    sol_photo            sol en photo, nos glissières, pas d'herbes (décor vu en jeu le 11/11/2026, tracé régularisé)
  Sans -Decor : liste les versions disponibles et dit laquelle est installée. Chaque version est gardée avec le mod
  de l'étape 1 (route physique) qui va avec elle : le script installe les deux conteneurs ensemble, pour que route
  visible et route physique restent superposées. Jeu fermé obligatoirement.
  Plusieurs spéciales (docs/20_plusieurs_speciales.md) : une version d'une spéciale ajoutée contient sa route, son décor
  et la table commune du menu ; l'installer ne retire pas le Grand Caunet. Revenir ensuite à une ancienne version du
  Grand Caunet remettrait une table commune sans la spéciale ajoutée (elle disparaît du menu, rien ne casse).

.EXAMPLE
  pwsh -ExecutionPolicy Bypass -File pc\etape2_unreal\scripts_pc\choisir_decor.ps1
  pwsh -ExecutionPolicy Bypass -File pc\etape2_unreal\scripts_pc\choisir_decor.ps1 -Decor sol_photo
#>
param([string]$Decor, [string]$Jeu, [string]$Dist = 'Z:\acrxs\unreal\dist', [string]$Nom, [switch]$Oui)
. "$PSScriptRoot\..\..\scripts\commun.ps1"
if (-not $Nom) { $Nom = Get-NomDecor }      # zz_gc_gc_P, ou zz_gc_<id>_P en mode ajout (docs/20_plusieurs_speciales.md)
$ErrorActionPreference = 'Stop'
if (-not $Jeu) { $Jeu = $script:JeuParDefaut }
Assert-Jeu $Jeu
$mods = Join-Path (Get-Paks $Jeu) '~mods'

$versions = @(Get-ChildItem $Dist -Directory | Where-Object { @(Get-ChildItem $_.FullName "$Nom.*").Count -eq 3 })
$installe = Get-Item (Join-Path $mods "$Nom.ucas") -ErrorAction SilentlyContinue
Etape "Versions du décor disponibles dans $Dist"
foreach ($v in $versions) {
    $u = Get-Item (Join-Path $v.FullName "$Nom.ucas")
    $ici = $installe -and $installe.Length -eq $u.Length -and $installe.LastWriteTime -eq $u.LastWriteTime
    Write-Host ("  {0,-10} {1,6:N0} Mo, du {2:dd/MM/yyyy HH:mm}{3}" -f $v.Name, ($u.Length / 1MB), $u.LastWriteTime, $(if ($ici) { '   <- installée' } else { '' }))
}
if (-not $installe) { Write-Host "  aucun décor n'est installé dans $mods" }
if (-not $Decor) { return }

$choix = $versions | Where-Object Name -eq $Decor
if (-not $choix) { Echec "version inconnue : $Decor (disponibles : $($versions.Name -join ', '))" }
if (Test-JeuLance) { Echec "fermer le jeu d'abord" }
if (-not (Confirmer "Installer le décor « $Decor » dans $mods ?" -Oui:$Oui)) { Echec "abandon à la demande" }
New-Item -ItemType Directory -Force $mods | Out-Null
$lot = @(Get-ChildItem $choix.FullName 'zz_*_P.*')          # le décor et, s'il est rangé avec lui, le mod de l'étape 1
foreach ($f in $lot) { Copy-Item $f.FullName (Join-Path $mods $f.Name) -Force }
if (-not ($lot.Name -like 'zz_acrxs_*')) { Attention "cette version n'a pas de mod de l'étape 1 rangé avec elle : celui en place est gardé" }
Ok "décor « $Decor » installé ($($lot.Count) fichiers). Lancer le jeu (Steam hors ligne), Free Practice, rallye « Sainte Baume Rallye » > Le Grand Caunet (avant le build 22 : Pays de Galles > Hafren South)."
