# Hôte Munster : des spéciales posées sur le niveau Munster du jeu

*25/11/2026. Ce dossier contient le kit qui pose une spéciale sur le niveau **Munster** du jeu (Rallye d'Alsace, asphalte), au lieu du niveau gallois **Hafren South** utilisé jusqu'ici.*

## 1. Le principe : une greffe

Munster ne peut pas servir d'hôte comme Hafren, parce que sa spéciale de jeu est répartie sur cinq cellules partagées entre six variantes (étude `acr-grand-caunet/docs/21_etude_hote_munster.md`). On ne construit donc pas la spéciale « dans » Munster : on la **greffe** sur Munster.

1. La spéciale est construite exactement comme avant, avec la chaîne éprouvée sur Hafren South :
   - route physique, cellule de jeu, officiels et notes, par `stage-build` et ses contrôles ;
   - décor cuit par Unreal dans la cellule `1LS8…`.
2. `greffe_munster.ps1` prend ce résultat et le pose dans une copie de Munster rangée sous `/Game/AcrXs/Stages/<Id>/<Id>`. Il procède ainsi :
   - il garde le niveau persistant de Munster : ciel et soleil d'Alsace, météo sans humidité de base, gestionnaires de surface, de traces de pneus et de rubalises, foule d'Alsace, replays ;
   - il cache tout ce que Munster affiche en permanence (`acr-ref host-dress`, retouche 0011) : les 115 tuiles de relief lointain, les 254 HLOD, les lisières, le parc d'assistance, les bâtiments, les arbres isolés et les décalques. Les 421 cellules de Munster qui se chargeraient à l'aller n'ont plus que des calques du retour ;
   - il met nos paquets à la place de quatre cellules du dernier niveau de la grille, toujours à portée :

     | Cellule de Munster | Ce qu'elle reçoit |
     |---|---|
     | `D2JQ…` | la cellule de jeu (`22VG…` de Hafren) |
     | `69JP…` | les officiels du départ (`A0I1…`) |
     | `0N8A…` | les officiels de l'arrivée (`0QY7…`) |
     | `AE9Y…` | elle pointe vers le paquet du décor cuit |

   - la boîte physique de Munster devient celle de la construction ;
   - les calques de la physique (BakedData) passent à ceux de Munster ;
   - au menu, la variante est copiée de celle du Grand Caunet (asphalte, pneus, météo Alsace, 30 °C), avec les calques de données de la variante aller de Munster (`DataLayersFrom`).
3. Le contrôle d'ACR Extra Stages (`acr-additive verify`) relit la copie. Deux lignes y sont admises, et seulement si elles ne portent que sur la cellule du décor : c'est un niveau cuit par Unreal, sans renvoi vers le persistant, exactement comme sur la copie de Hafren qui tourne en jeu.

Le décor n'est **pas recuit** : la cellule `AE9Y…` pointe vers son paquet. Une spéciale déjà installée sur Hafren peut donc avoir sa variante Munster en quelques minutes, et les deux variantes partagent le même conteneur de décor.

## 2. Ce que la greffe change, ce qu'elle ne change pas

| | Copie de Hafren | Greffe sur Munster |
|---|---|---|
| Route physique, ligne idéale, chrono, notes, officiels | identiques (mêmes paquets) | identiques |
| Décor | le nôtre | le même conteneur |
| Ciel, soleil, lumière | ciel de Hafren réglé à la latitude de la Provence (`-Ciel`) | ciel d'Alsace de Munster (latitude 48°, départ à 13 h) |
| Humidité de base du niveau | 0,1 remise à 0 par retouche | aucune (Munster n'en a pas) |
| Gestionnaires du niveau | ceux d'une spéciale en terre | ceux d'une spéciale en asphalte (traces de pneus, surface dynamique) |
| Foule | galloise | alsacienne |
| Personnages déplacés du persistant (`-Personnages`), parc d'assistance déplacé | possibles | non : ceux de Munster sont cachés |
| Ombres précalculées du soleil | celles du relief gallois | coupées (`[desactiver]` : celles de Munster sont cuites sur le relief vosgien) ; ombres en temps réel gardées |
| Élimination d'instances le long de la spline (TrackAvatar) | non réglée | coupée, comme sur Hafren |
| Parc d'assistance | celui de Hafren, gardé | celui de Munster, caché (spéciale en Essai libre seulement) |
| Taille du conteneur de route | environ 420 Mo | 577 Mo (512 cellules, dont 4 chargées) |

Ce qui ne se tranche qu'en jeu :
- la lumière et les reflets d'Alsace sur notre décor ;
- les textures d'éclairage précalculé de Munster (`AlsaceS2MunsterBakedOcclusionTextures`), qui restent celles du jeu et pourraient assombrir ou éclaircir des zones. Hafren a le même mécanisme ;
- la fluidité, avec 512 cellules au lieu de 163, dont seules 4 se chargent.

## 2 bis. Premier essai : « La Sainte Baume (Munster) » (installée le 25/11/2026, pas encore vue en jeu)

La Sainte Baume telle qu'elle est installée (route du 25/11, 0 h 03 ; décor v6) a été greffée sur Munster, sous l'identifiant `SainteBaumeMunster`. Elle se trouve dans Essai libre, rallye « Sainte Baume Rallye », à côté de « La Sainte Baume » sur Hafren : les deux variantes ont la même route et le même décor.

- **Conteneur** : `zz_acrxs_saintebaumemunster_P` (577 Mo). Il partage le décor `zz_gc_saintebaume_P`. Si La Sainte Baume est recuite, la variante Munster prend le nouveau décor ; il faut alors la regreffer avec la route correspondante.
- **Version rangée** : `Z:\acrxs\unreal\dist\sainte_baume_munster_v1`. La table du menu d'avant est dans `Z:\acrxs\unreal\dist\table_avant_munster_20261125`.
- **Contrôles hors jeu** : `host-dress` ALL PASS ; `acr-additive verify` passe sur la copie et sur le jeu tel qu'il est installé, sauf les lignes connues sur la cellule du décor et sur la table commune. Ce sont les mêmes que pour La Sainte Baume sur Hafren. La relecture CUE4Parse du persistant final donne :
  - le soleil sans ombres précalculées ;
  - le TrackAvatar qui pointe vers notre BakedData ;
  - la boîte physique à la taille de la construction ;
  - 254 HLOD cachés.

**À regarder à l'essai :**
1. La spéciale se charge, et la voiture est sur la ligne de départ. Sinon, ce sont les calques de données ou la cellule de jeu.
2. Le chrono part, les intermédiaires et l'arrivée sont pris, les notes du copilote sont dites.
3. Tout le décor est là dès le départ (arbres, garrigue, parois, relief lointain), comme sur la version Hafren.
4. Aucun reste de Munster : sapins, prairies, relief vosgien, tentes du parc au loin, panneaux, rubalises ou spectateurs de Munster.
5. La lumière et les ombres : soleil d'Alsace, ombres des arbres, absence de grandes taches sombres. Comparer à la même portion sur la version Hafren.
6. Le comportement de la voiture, à pneus à même température : la route physique est la même octet pour octet ; seuls les gestionnaires du niveau changent.
7. La fluidité, à comparer à la version Hafren.

## 3. Installer les outils (une fois)

```powershell
pwsh -File installer_outils_munster.ps1 -RemplacerAcrAdditive
```

Ce script :
- applique la retouche `0011-hote-munster.patch` à `Z:\acrxs\acr-extrastages` ;
- construit `Z:\acrxs\bin\acr-ref-munster` (commande `host-dress`) et `Z:\acrxs\bin\acr-additive-munster` (option `DataLayersFrom`) ;
- avec `-RemplacerAcrAdditive`, met aussi à jour `Z:\acrxs\bin\acr-additive`, dont se sert la table commune du menu. L'ancien binaire est sauvegardé dans `acr-additive.avant_0011`. La retouche n'ajoute que des choses : les chaînes existantes donnent les mêmes résultats.

État au 25/11/2026 : déjà fait sur ce PC.

## 4. Utiliser

**Nouvelle spéciale sur Munster** : mettre `"hote": "munster"` dans `speciale.json`, puis suivre le skill comme d'habitude (`creer_speciale.py`, `tout_lancer.py`, `7_tout_refaire.ps1`, `installer_auto.ps1`). `4_construire.ps1` appelle alors `greffe_munster.ps1` au lieu de `ajout_copie.ps1`, et dépose le conteneur `zz_acrxs_<id>_P` et la spécification `<id>.json` à l'endroit habituel (`construction\ajout_<id>\dist`).

**Variante Munster d'une spéciale déjà construite sur Hafren** (exemple de La Sainte Baume) :

```powershell
pwsh -File greffe_munster.ps1 -Construction Z:\acrxs\construction\ajout_saintebaume -Id SainteBaumeMunster -NomMenu 'La Sainte Baume (Munster)' -NiveauDecor /Game/AcrXs/Stages/SainteBaume/SainteBaume/_Generated_/1LS8FPM8JIMX697U3QIPKC01K -ConteneurDecor 'Z:\Steamlibrary\steamapps\common\Assetto Corsa Rally\acr\Content\Paks\~mods\zz_gc_saintebaume_P.utoc'
```

Ensuite :
1. copier `greffe_<id>\dist\<id>.json` dans `Z:\acrxs\construction\speciales_ajoutees` ;
2. refaire la table commune avec `6_table_asphalte.ps1` du Grand Caunet ;
3. jeu fermé, copier dans `Paks\~mods` le conteneur `zz_acrxs_<id>_P` et la table `zz_acrxs_grandcaunet_table_9_P`. Le conteneur de décor est celui de la spéciale d'origine, déjà installé.

## 5. Fichiers

| Fichier | Rôle |
|---|---|
| `greffe_munster.ps1` | la greffe (en-tête détaillé, paramètres) |
| `hote_munster.toml` | cellules, calques, acteurs cachés et boîte physique de Munster, relevés sur le jeu 25170642 |
| `0011-hote-munster.patch` | retouche d'acr-ref (`host-dress`, hôte paramétrable dans `Scenery.cs` et `Bounds.cs`) et d'acr-additive (`DataLayersFrom`) |
| `installer_outils_munster.ps1` | application de la retouche et construction des outils |

Après une mise à jour du jeu, `greffe_munster.ps1` s'arrête si Munster n'a plus 512 cellules. Les noms de cellules et de calques de `hote_munster.toml` sont alors à relever à nouveau, en suivant `acr-grand-caunet/docs/21_etude_hote_munster.md` § 21.11.
