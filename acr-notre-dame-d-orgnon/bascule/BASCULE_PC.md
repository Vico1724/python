# Passer du cloud au PC, étape par étape

Tout ce qui se fait hors du jeu est fini dans la branche `claude/notre-dame-d-orgnon`. Ce document dit comment le reprendre sur le PC, construire,
installer et essayer. Il a été **répété dans le cloud** : un projet recréé à neuf, plus le report ci-dessous, redonne exactement les mêmes fichiers.

Les PK du document sont ceux de la chaîne (« PK final »), sauf mention contraire. `REPRISE.md` donne la correspondance avec les autres échelles.

## 0. Avant de commencer
- Session en mode **Auto** ou **Bypass**, tâche planifiée comprise.
- Jeu fermé, Steam hors ligne, plus de 30 Go libres sur C:. Une seule session à la fois pour Unreal, le jeu, l'écran et la table du menu.
- Ne rien vider (cache Zen) et ne rien installer sans l'accord du directeur.

## 1. Récupérer la branche dans un dossier à part
Dans le dépôt du PC, sans toucher à la branche locale `skill/maj-decembre-2026` :
```powershell
git fetch origin claude/notre-dame-d-orgnon
git worktree add ..\cloud-orgnon origin/claude/notre-dame-d-orgnon
```
Le travail du cloud est alors dans `..\cloud-orgnon\acr-notre-dame-d-orgnon`. On ne modifie rien dans ce dossier. Ni commit, ni push.

## 2. Recréer le projet avec le skill du PC, puis reporter le travail
```powershell
python <skill>\scripts\creer_speciale.py ..\cloud-orgnon\acr-notre-dame-d-orgnon\speciale.json
python ..\cloud-orgnon\acr-notre-dame-d-orgnon\bascule\reporter.py .\acr-notre-dame-d-orgnon            # essai, n'écrit rien
python ..\cloud-orgnon\acr-notre-dame-d-orgnon\bascule\reporter.py .\acr-notre-dame-d-orgnon --ecrire   # le fait
```
- La création doit finir par « CRÉATION CONFORME ».
- `reporter.py` copie les données et les scripts nouveaux, puis repose les patches de `bascule/patches/`. Attendu : « tous les patches passent ».
- **Un patch refusé** : le skill du PC a changé ce script. Lire les lignes « Pourquoi » et « Vérifier » en tête du patch, refaire la même idée dans le script du PC, puis relancer `reporter.py` (il saute ce qui est déjà fait).
- `speciale.json` garde `hote` = Hafren South. Pas de Munster, pas de « GC ESSAI ».
- Les scripts du skill du PC qui font les images du menu sont plus récents que ceux du cloud : ils passent devant. Les images et les chiffres prêts sont décrits au § 6.

## 3. Relancer la chaîne et comparer
```powershell
python scripts\tout_lancer.py
```
Environ 40 minutes, dont le téléchargement IGN (300 Mo). Les données tirées des photos 360° et du laser brut sont déjà dans `data/reference/` : rien d'autre à télécharger.

| Contrôle | Attendu |
|---|---|
| Contrôle des données | « DONNÉES PRÊTES » |
| 07 largeur | 4,65 m en moyenne ; 90 % entre 4,0 et 5,7 m |
| `python scripts\outils\verifier_accord.py` (après la chaîne) | « Tout s'accorde. » : les relevés du dépôt vont bien avec la route recalculée sur le PC. Sinon, ne pas construire : chercher d'où vient l'écart |
| 08 terrain | aucune erreur ; moins de 0,5 % des points de roche cachés par le sol |
| 09 route physique | `erreurs: []` ; 799 portes, 0 sans sol ; 72 virages sur 72 dans le bon sens ; longueur 5 868 m |
| 10b végétation | environ 43 900 arbres réels, 56 500 feuillages, 60 000 buissons ; « plantes corrigées à la main : 171 » |
| 16 paquet | code 0, `erreurs: []` ; environ 615 maillages, 416 textures, 351 matières, 560 000 instances |
| `python pc\etape2_unreal\outils\essai_construire.py paquet_unreal\manifeste.json` | ESSAI RÉUSSI |

Un écart de quelques unités est normal. Un écart plus grand : chercher d'abord un patch oublié.

## 4. Points douteux à regarder dans Street View
La clé Google est sur le PC. Les 15 points sont dans `docs/releve/points_a_verifier_street_view.md`, avec ce qu'il faut regarder. `scripts/outils/controle_parapets_sv.py` met côte à côte les captures Street View et nos relevés pour les ponts, les murets et ces points (mode d'emploi en tête du script). Corriger dans `data/reference/`, puis relancer à partir de l'étape indiquée.

## 5. Construire
**Piège déjà vécu sur La Sainte Baume.** Le placement du décor écrit dans le cloud (`pc/etape2_unreal/releves/placement_etape1.json`) est PROVISOIRE. La route physique construite sur le PC en donne un autre. Il faut donc :
1. construire la **route physique** d'abord (`pc\scripts\4_construire.ps1`), avec les caméras : `data/processed/cameras_replay.json` est prêt ;
2. relever le nouveau placement (`relever_placement.py`, appelé par la chaîne) ;
3. **refaire les étapes 150 et 16 avec lui** : `python scripts\tout_lancer.py --seulement 150`, puis `--seulement 16` ;
4. seulement ensuite lancer le décor (`pc\etape2_unreal\scripts_pc\chaine_decor.ps1`). Sans cela, le paquet est refusé.

`7_tout_refaire.ps1` enchaîne tout : le lancer une fois pour la route et le placement, vérifier que 150 et 16 ont bien été refaites après, puis continuer.

Contrôles de fin : aucune ligne `FAIL` ; « RELECTURE CONFORME » ; décalage route / décor de 0,0 cm.

À regarder de près, car jamais vu en jeu :
- les trois décalques de fissures `MI_AsphaltDecalCracks_01`, `_02`, `CracksLong_01` : si l'un sort noir, vider sa ligne dans `scripts/usure_reelle.py` ;
- la fluidité au milieu de la spéciale : il y a trois fois plus d'herbe qu'au Grand Caunet. Réglage : `HERBES["candidats_par_metre"]` (120) et `HERBES["disparition_cm"]` dans `scripts/16_paquet_unreal.py` ;
- la couleur du sol et des feuillages : c'est le premier réglage à faire. `docs/releve/couleurs_de_reference.md` donne, pour chaque matière, sa clarté mesurée sur les photos par rapport à l'enrobé, et la façon de la comparer à une capture du jeu ;
- la clarté des parois (textures `roche_photo_*`) : réglage `np.log(0.45)` (clarté la plus forte admise) dans `scripts/roche_photos.py` ; sans les photos, éclaircir ou assombrir les images elles-mêmes.

## 6. Menu
Prêt dans `pc/etape2_unreal/ui/` et `data/reference/menu.json` :
- `T_NotreDameDOrgnonLogo`, `Fond`, `PlaqueRonde`, `PlaqueLarge` : comme les autres spéciales ;
- `T_NotreDameDOrgnonCarte.jpg` : photo aérienne de toute la spéciale, nord en haut, **sans tracé** (le jeu le dessine). `menu.json` donne son cadrage (Lambert-93, latitude et longitude des coins, mètres par pixel) et le vrai tracé en pixels, pour caler celui du jeu ;
- `T_NotreDameDOrgnonChargement.jpg` : écran de chargement, vraie route au PK 2744. À remplacer par une belle capture du jeu au même endroit si elle est meilleure ;
- `menu.json` : profil tous les 50 m, altitudes (302 m → 580 m), largeur 4,7 m, longueur 5,879 km, difficulté 4 sur 5, temps officiels (vainqueur 3 min 46,3 s, meilleurs temps par classe).

## 7. Installer
- Refaire la table du menu avec le `6_table_asphalte.ps1` **actuel du Grand Caunet**, puis vérifier qu'elle garde GrandCaunet, LesCretes, MazauguesRougiers, SainteBaume et SainteBaumeMunster.
- Installer avec `installer_auto.ps1`, lancé avec `&` :
```powershell
& <skill>\scripts\installer_auto.ps1 -Projet <projet> -Journal @('<j>.log','<j>.sortie.log') -Depuis <heure de début> -Version notre_dame_d_orgnon_v1 -GrandCaunet <dossier du Grand Caunet>
```
- Le directeur fait l'essai en jeu. La liste des PK à regarder est à la fin de `RAPPORT.md`.

## 8. Après l'essai
Retirer la copie du cloud quand tout est repris : `git worktree remove ..\cloud-orgnon`. Écrire les retours dans `REPRISE.md`.
