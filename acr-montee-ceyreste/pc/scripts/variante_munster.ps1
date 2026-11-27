#Requires -Version 7.2
<#
.SYNOPSIS
  FACULTATIF, ESSAI, JAMAIS VU EN JEU : variante « Munster » de la montée (greffe sur une copie du niveau Munster du jeu,
  kit du skill speciale-rallye du 25/11/2026, copié tel quel dans pc\hote_munster\). La route et le décor restent ceux
  de la version Hafren (même route physique octet pour octet, même conteneur de décor) ; seuls le ciel, la lumière, les
  gestionnaires du niveau (traces de pneus, surface) et la foule deviennent ceux d'Alsace. Hors de la chaîne par défaut,
  hors du paquet du testeur. ÉCRIT LE 27/11/2026, JAMAIS EXÉCUTÉ.

  Pourquoi ce n'est pas l'hôte par défaut (constats des sessions des 25-27/11/2026) : la greffe n'a jamais été vue en
  jeu (chargement incertain), le parc d'assistance de Munster y est caché (Essai libre seulement), et l'hôte n'a aucun
  effet mesuré sur le pneu ni le retour de force (acr-grand-caunet docs/24 § 24.14). La spéciale la plus récente
  (Mazaugues) est restée sur Hafren.

  Prérequis : la montée construite (4_construire.ps1) et son décor cuit (chaine_decor.ps1), puis une fois les outils :
      pwsh -File pc\hote_munster\installer_outils_munster.ps1 -Travail <atelier> -RemplacerAcrAdditive
  Menu : la spécification écrite par la greffe range la variante dans le lieu commun du Grand Caunet (« Sainte Baume
  Rallye ») : elle ne s'inscrit que dans la TABLE COMMUNE (5_installer.ps1 -Table Commune, sur un PC qui a le Grand
  Caunet ; copier aussi <dist>\ceyrestemunster.json dans speciales_ajoutees). La table autonome ne la connaît pas.

.EXAMPLE
  pwsh -NoProfile -ExecutionPolicy Bypass -File pc\scripts\variante_munster.ps1
#>
param([string]$Jeu, [string]$Travail)
. "$PSScriptRoot\commun.ps1"
$ErrorActionPreference = 'Stop'
if (-not $Jeu) { $Jeu = $script:JeuParDefaut }
if (-not $Travail) { $Travail = $script:TravailParDefaut }
if (-not $script:IdAjout) { Echec "mode ajout requis (pc.id_ajout)" }
$decor = Join-Path $Travail "unreal\dist\$(Get-NomDecor).utoc"
if (-not (Test-Path $decor)) { Echec "décor cuit absent ($decor) : lancer d'abord chaine_decor.ps1" }
$id = "$($script:IdAjout)Munster"
$dist = Join-Path $Travail "construction\greffe_$($id.ToLower())\dist"
& (Join-Path $script:Projet 'pc\hote_munster\greffe_munster.ps1') -Construction (Get-DossierRoute $Travail) -Id $id `
    -NomMenu "$($script:NomMenu) (Munster)" -NiveauDecor (Get-NiveauDecor) -ConteneurDecor $decor -Dist $dist -Jeu $Jeu -Travail $Travail
Write-Host "variante Munster : $dist (conteneur zz_acrxs_$($id.ToLower())_P et spécification $($id.ToLower()).json) ; voir l'en-tête pour le menu"
