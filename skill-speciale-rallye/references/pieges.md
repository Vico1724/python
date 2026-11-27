# Pièges connus (à relire avant chaque construction)

Chaque ligne a coûté au moins une version au Grand Caunet. Référence entre parenthèses.

## Hôte gallois (Hafren South 1/2)

- **Humidité de base 0,1** de l'acteur météo du niveau : la remettre à 0 (`-HumiditeNiveau`, retouche 0006). (doc 14 § 16)
- **Ligne idéale** : acr-ref y recopiait l'axe avec un couloir fixe et une SkidIntensity nulle ; calculer la trajectoire (`ideal_line` de `stage.json`). Sous-virage signalé deux fois avant de le trouver. (doc 14 § 16)
- **Ligne de la table des variantes** : « Gravel / GravelOnly » et météo Wales ; la livrer en asphalte (Tarmac, TarmacSnow, MonteCarlo). (doc 14 § 6, § 15)
- **Registre tiers dans `Paks`** (pas dans `~mods`) : il masque toute table livrée moins bien classée. Notre table part de la sienne, dans un conteneur `_9_P`, et se refait s'il change. (doc 14 § 6)
- **Personnages du parc étiquetés `ServicePark`** : cachés pendant la spéciale ; neutraliser l'étiquette. (doc 14 § 13)
- **Parc d'assistance** : toujours caché pendant une spéciale, même dans le jeu d'origine ; il reste à sa place galloise si on ne le déplace pas. (doc 16)
- **Cellules World Partition « toujours chargées »** : le drapeau `bIsAlwaysLoaded` ne suffit pas, le jeu cuit charge par cases de grille (`MainGrid` : 350 m, portée 640 m). Une cellule à faire charger ailleurs (officiels du départ et de l'arrivée) doit être rangée dans la case unique du niveau 5, en échangeant sa référence avec une cellule du sens retour. (doc 14 § 17.1)
- **Adhérence de départ** : option de météo du joueur (« Starting Grip Level »), de Dirty 0,85 à Optimal 1,0 ; à mettre sur Optimale avant de juger la tenue de route. Hors trajectoire, l'adhérence perd un niveau. (doc 14 § 17.2)
- **Parc réduit** : le présentoir `BC_TiresRack_C` fait apparaître des pneus que le jeu ne cache pas pendant la spéciale ; l'enfoncer. Placer la tente au pôle d'inaccessibilité du parking, voitures garées exclues. (doc 14 § 17.3)
- **Arbres près des murs** : écarter le tronc ne suffit pas, le houppier traverse les murs ; appliquer la règle du houppier avec la distance au mur. (doc 14 § 17.4)
- **Portiques verts** d'acr-ref au départ et à l'arrivée : les enterrer ; **ne pas** passer d'option de visuels avec notre décor, sinon la zone rouge de départ disparaît aussi. (doc 14 § 10, § 12)
- **Murs de reprise** tracés 20 m au-delà du bout de chaque porte : des bouts très obliques les ramènent sur le terrain près de la route (mur invisible). (doc 14 § 13)
- **Menus** : avant le 18/11/2026, la spéciale remplaçait Hafren South, dont la variante 2/2 n'était plus jouable. Depuis, chaque spéciale a sa propre copie du niveau et sa propre variante, copiée par la retouche 0009 : le pays de Galles reste intact (docs/20 § 20.8). Ne jamais revenir à un conteneur qui réécrit `/Game/Levels/WalesS4HafrenSouth/`.
- **Revenir à une ancienne version du Grand Caunet** avec `choisir_decor.ps1` remet une table sans les spéciales ajoutées : elles disparaissent du menu. Réinstaller ensuite la dernière version de chacune les remet. (docs/20)

## Unreal et cuisson

- `construire_niveau.py` exige l'éditeur complet (`UnrealEditor.exe … -ExecutePythonScript=…`), pas `-Cmd`.
- **Cuire avec versions** (`-Versionne`) dès qu'il y a un niveau.
- **Parent = une variante du jeu** qui a déjà les bons static switch, jamais un maître (`M_Simple` resterait uni).
- Nanite désactivé dans le jeu : ne pas cuire de maillage Nanite.
- L'import **ne remplace pas** un élément existant : supprimer les dossiers concernés avant de réimporter.
- Chemins passés à l'éditeur avec des `/`, jamais des `\`.
- Code de sortie −1073741819 à la fermeture de l'éditeur : sans effet si le rapport JSON est complet.
- Coordonnées Lambert-93 dans les UV : au-delà de ce que le moteur stocke (branche noire au Lion d'Or). Toujours des UV locales.
- Les cubes factices doivent porter les dimensions des vrais maillages (bornes et tri des instances).
- Véhicules du jeu : leurs matériaux refusent les instances ; acteurs individuels.

## Matières et éléments du jeu

- **Couleur de sommet des murs du jeu : blanc = mousse, noir = pierre.** (deux versions perdues)
- Herbes à `UseRVTBaseColor` (plantain, herbe sauvage) et feuilles mortes, plantes rampantes : rendues en noir.
- Arbre à perruque : mauve ; Blackmaple : jaune ; Olivetree : pâle ; Boxthorn : vert sombre dense. Toujours regarder l'image d'ensemble (`T_<Arbre>NNBillboard_B`) avant de choisir.
- Trois « arbres » du jeu sont des souches ou des plants (0,25 à 0,87 m) : choisir le maillage d'après sa hauteur relevée.
- Pierres et rochers du jeu : beige rosé assombri, non réglables.
- Le décalque de marquage du jeu ne s'affiche pas sur nos maillages.
- Le paillis de fond de Bollène est presque noir (52, 43, 27) : remplacer la couche 1 du terrain.
- Une photo aérienne vue du ciel ne montre ni falaise ni sous-bois : ne jamais la poser telle quelle sur le relief lointain.

## Données et vidéos

- Coordonnées imprimées d'un roadbook : indicatives ; les PK font foi.
- Une vidéo surestime la largeur là où un accotement plat longe l'enrobé ; elle la sous-estime sur les ponts interpolés.
- Altitude des bords aux ponts : lue dans le vide si l'on ne vérifie pas le MNS (plis et marches en jeu).
- Ponceaux IGN décalés : le LiDAR montre le vrai vide (26 m d'écart au PK 3 450).
- Le calage de la vidéo de course par les virages échoue souvent ; celui d'une vidéo du jeu part de t = 0 alors que la voiture attend le départ.
- Le tangage de la caméra ne mesure pas le profil en long.

## Contrôles et méthode (conversations du 11 au 15/11)

- **Un contrôle hors jeu prouve la présence, pas la visibilité** : « 10 personnages sur 10 à leur place » alors qu'aucun ne s'affichait (étiquette `ServicePark`). Pour un nouvel acteur, comparer tous ses réglages à ceux d'un acteur du jeu qu'on sait visible.
- **Ne pas conclure « impossible » sans avoir regardé les spéciales du studio** (commissaires le 14/11, faisabilité le 10/11).
- **Demander l'endroit exact d'un défaut** (capture, PK, côté) avant d'en chercher la cause : le mur invisible du Lion d'Or a d'abord été attribué à tort aux parois.
- **Véhicules garés** : variante « feux éteints » imposée à chacun (les monospaces du jeu ont leurs feux de détresse allumés par défaut).
- **Parc d'assistance** : l'écran n'apparaît ni avec « Recommencer » ni en week-end de rallye ; essayer depuis le menu principal, en essais libres.
- **Ne pas empiler plusieurs versions sans essai** quand des relectures d'agents se succèdent : elles peuvent se contredire (pont du PK 2602, v8).

## Placement et construction

- Ordre : route physique → `relever_placement.py` → pose du décor. Après toute modification du tracé, le placement bouge (6,8 cm la première fois).
- Ne pas ouvrir le jeu pendant `7_tout_refaire.ps1` : la route physique est sautée.
- Toute nouvelle règle de placement mérite un contrôle chiffré (degrés comparés à des mètres jusqu'à la v12 ; arbustes dans les bâtiments jusqu'à la v11).
- Avant de supprimer un objet relevé, relire la vidéo : le mur de l'épingle du km 4,08 retiré à tort en v7.
- Une correction locale (zone de départ) ne doit pas changer le reste de la spéciale. Deux pièges : une règle écrite sur « tous les murs » s'applique partout, et tout tirage au sort fait après un filtre (sous-bois, fourré, lacets) se décale sur toute la spéciale dès qu'une seule place change. Le cas s'est produit aux builds 19 et 20, avec un sous-bois différent jusqu'au PK 7 214. Pour figer l'ancien état, tirer la végétation deux fois (anciennes règles, nouvelles) et assembler par PK, puis comparer au code repris de git.
- Adhérence sur asphalte (docs/18 du Grand Caunet) :
  - Le niveau d'adhérence de départ (option du joueur) pèse jusqu'à 12 %, et la spéciale ne peut pas l'imposer en essai libre.
  - La configuration météo de la variante fixe les températures. MonteCarlo est une météo d'hiver (jusqu'à −10 °C, neige tirée 35 % du temps), Alsace une météo d'été.
  - Le jeu n'a qu'une matière d'asphalte.
- Rallye propre (docs/19) :
  - Une variante hôte reste dans le lieu de l'hôte.
  - Pour lui donner son lieu, livrer DT_Tracks, DT_TracksLocations, les logos et les fonds avec des lignes ajoutées (`acr-ref rally-tables`), en partant des tables d'un mod « registre » s'il en existe un.
  - Les images se cuisent avec le décor.

## Première spéciale faite avec le skill : La Sainte Baume (18/11/2026)

Oublis du créateur, corrigés par une règle de `creer_speciale.py` (le gabarit du Grand Caunet reste identique) :
- `07_chaussee_precise.py` : `PK_MAX = 7460` (Grand Caunet) restait en dur ; la zone « sortie » était vide (IndexError). Règle : point stop (`pk_stop_m`, sinon arrivée + 527 m) + 197 m.
- `11_route_ouvrages.py` : `min()` sur la liste « ouvrages » vide du squelette (ValueError) ; bilan des rendus qui suppose un pont sur chaque route (TypeError).
- `09_export_stage_ir.py` : le contrôle « sens des notes » comparait l'entrée et la sortie du virage, faux au-delà de 180° (épingles de 185 à 267° : 11 refus). Règle : rotation cumulée porte à porte.
- Renseigner `routes_ouvrages` (avec `pk_limite_m`) dès qu'il y a deux routes : sans lui, tous les ouvrages sont comptés sur la première.

Autres pièges rencontrés :
- `11_route_ouvrages.py` plante si `marquage_route.json` n'a aucun tronçon : remplir le marquage (au besoin provisoire, T1 / T2) avant de lancer la chaîne.
- `07` sur Windows : un ancien `ortho_irc_20cm.tif` empêche le renommage du nouveau quand l'emprise change (FileExistsError) : le supprimer.
- Lancer les scripts hors de `tout_lancer.py` avec `PYTHONIOENCODING=utf-8` (caractères σ, ≈ dans les journaux).
- Roadbook dont le compteur dérive (0,8 % court sur 16,8 km) alors que les coordonnées imprimées sont justes : l'écart-type des PK dépasse 15 m sans mauvais accrochage. Vérifier les routes suivies (`troncons_es.csv`), caler le départ localement sur les premiers postes et l'arrivée sur ses coordonnées.
- Un PK imprimé peut être faux (poste 9 : 12,615 dans les cases, 12,915 sur la carte) : un résidu isolé de plusieurs centaines de mètres le montre.
- MNT LiDAR : trous ponctuels de 25 à 70 cm sur la chaussée (2,3 g d'à-coup) ; retouche par médiane 5×5 dans un rectangle autour de l'axe, original gardé.
- 07b refuse un faux virage né d'une aire de gravier ou d'un bord gonflé sous les arbres : numériser les bords (zone de `chaussee_corrections.json`) à partir du bord net, jamais par un polynôme global sur des PK non centrés (aplatit le virage).
- Vidéo de course seule (pas de reconnaissance) : `19_calage_video.py` ne retrouve pas les épingles (caméra trop près du volant) ; dater des repères (épingles, postes, départ) sur des planches d'une image par seconde et caler avec `--reperes`.
- Seuil de 9 km : c'est celui de `acr-ref stage-fit` (tri du lanceur), pas une limite de `stage-build` ; vérifier la boîte du monde avec `stage-fit --max-length 20000`.
- `10_semis_arbres.py` compressait `arbres.csv` au-delà de 8 Mo, alors que 09, 14 et la chaîne Unreal le lisent en clair : sur 17 km, boucle infinie des processus de 14 (journal de 21 Mo) et troncs absents de la physique sans erreur (09 l'annonce seulement). Règle : format fixé par le nom du fichier.
- Une spéciale longue fait apparaître des seuils de taille réglés sans le savoir sur le Grand Caunet : lire les bilans de chaque étape, pas seulement le code de sortie.
- Squelettes de données : chemins des maillages du projet (`/Game/Environments/GrandCaunet/`, `SM_GrandCaunet…`) gardés du Grand Caunet ; règle ajoutée, et relancer `pierres_calcaires.py --types` après le report du mobilier.
- `ouvrages_parapets.json` : un pont à PK négatif (approche) s'écrit `"bdtopo_pk": "-67--57"`, que `regles_arbres.py` ne sait pas lire (ValueError dans 16) : donner `pk_debut_m` / `pk_fin_m` par côté.
- Personnages demandés (défaut) : la liste `commissaires_et_public_non_poses.liste` du squelette est vide (ou garde les places du Grand Caunet) ; sans places, `4_construire.ps1 -Personnages` échoue (« pas de rubrique characters ») et toute la route physique manque à la construction. Contrôlé désormais par `creer_speciale.py --controle`.
- `11_route_ouvrages.py` pose d'office les murs de soutènement BD TOPO à moins de 15 m de l'axe, à 1,3 m au moins au-dessus de leur pied : sur une route de montagne, ce sont souvent des murs sous la chaussée ou des parapets bas. Règle : liste `murs_bdtopo_ignores` (cleabs) dans `ouvrages_parapets.json`, à remplir après la revue de finition.

### Pièges de la fin du parcours (La Sainte Baume, 19/11/2026)

**Disque C: plein et mémoire insuffisante.**

- Le cache partagé d'Unreal (`%LOCALAPPDATA%\UnrealEngine\Common\Zen\Data`) grossit à chaque cuisson. Il atteignait 65 Go.
- Quand C: est plein, le fichier d'échange de Windows ne peut plus grandir. L'éditeur s'arrête alors avec « Ran out of memory » (code 3) et `chaine_decor.ps1` écrit « PAS DE RAPPORT DE CONSTRUCTION ».
- **Avant une construction** : vérifier qu'il reste plus de 30 Go libres sur C:.
- Vider `Zen\Data` est sans risque quand aucun éditeur ne tourne. La cuisson suivante est seulement plus longue : 98 minutes au lieu de 75.
- Ce dossier est hors des dossiers de la spéciale : en mode autonome, c'est au directeur de décider de le vider.

**Passer plusieurs journaux à `installer_auto.ps1`.**

- Avec `pwsh -File`, la liste « a,b,c » de `-Journal` arrive comme une seule chaîne, et l'installateur répond « journal introuvable ».
- Appeler plutôt le script avec `&` et un tableau : `& installer_auto.ps1 -Journal @(a,b,c)`.

**Message trompeur à l'installation en mode ajout.**

- L'installateur affiche « aucun décor n'est installé » alors que le Grand Caunet est bien en place : le message ne regarde que les décors de ses propres versions rangées.
- Vérifier directement le contenu de `Paks\~mods`.

**Code de sortie de l'éditeur.**

- L'éditeur Unreal se ferme souvent avec le code -1073741819 après avoir écrit le niveau. Ce n'est pas un échec si le rapport de construction existe et si la relecture finit par « RELECTURE CONFORME ».


**Niveau trop gros pour la relecture (Sainte Baume, 23/11/2026).**

- Au-delà d'environ 1,1 million d'instances, `acr-ref export-many` ne sait plus écrire le niveau cuit en JSON (`OutOfMemoryException`, limite de 1 Go d'une chaîne .NET), et `relire_decor.py` plantait sans afficher de verdict.
- Le `relire_decor.py` de la Sainte Baume signale maintenant ce cas, saute les contrôles qui dépendent du niveau et finit par « RELECTURE CONFORME HORS NIVEAU ». Les nombres posés se vérifient alors dans `Saved\<Lieu>\construire_niveau_complet.json` (instances et acteurs égaux au manifeste, aucune alerte).
- À reporter dans les autres projets avant d'y dépasser ce volume.

**Faces de roche à l'envers (Sainte Baume, cycle 4).**

- Ne jamais retourner les faces d'un maillage de roche une par une selon leur normale : sur une paroi en surplomb ou en creux, on obtient des faces vues de dos, que le jeu ne dessine pas.
- Orienter chaque paroi d'un seul bloc, d'après la somme des produits scalaires pondérés par l'aire, et poser la texture face par face (projection plane sur 8 directions).
- Contrôle : `scripts/outils/controle_visibilite_roche.py` (part de pixels de roche vus de dos depuis l'œil du pilote).

**`installer_auto.ps1` en mode ajout.** Passer `-GrandCaunet <chemin de acr-grand-caunet>` : la valeur par défaut, relative au dossier du skill, n'existe pas.

**Roche choisie face par face (Sainte Baume, cycle 5).** Une face raide isolée devient un triangle gris posé sur la pente. Ne garder que des plaques d'un seul tenant : composantes connexes par arêtes, au moins 2 voisines par face, 30 m² au moins sur les talus et 400 m² au moins pour les falaises lointaines (`grandes_plaques`, `16_paquet_unreal.py`).

**Bancs rocheux en feuilles.** Si le dessus d'un banc redescend au terrain derrière l'arête, chaque arête devient une lame mince devant un creux noir. Tenir le replat au niveau de l'arête jusqu'au talus, et empêcher le pied du banc suivant de replonger sous ce replat.

**Dents de scie devant les parapets.** Le trou de la route dans le terrain s'étend à 0,5 m du bord. Sans points du terrain entre ce trou et la grille, le maillage remonte en longs triangles devant le pied des murs. Ajouter des points plats le long de chaque parapet, à 3 cm sous le bord de chaussée (`PARAPET_POINTS_M`, `08_modele_3d.py`).

**Garrigue clairsemée.** Des buissons espacés de 3 m et loin de la route donnent des « buissons ponctuels sur une photo ». La garrigue est un tapis : les semer dès environ 12 m de la route, tous les 1,7 à 2,6 m, avec une hauteur plancher de 0,9 m.

**Automne et taches.** Des feuillus d'automne semés au hasard donnent des versants tachetés d'orange : ne pas en mettre sans référence photo de la saison de l'épreuve.

**Priorité haute sous Windows.** La classe de priorité ne passe pas aux processus enfants. Pour une construction « au maximum des ressources », un surveillant doit relever tout l'arbre de processus en « High » toutes les 30 s.

**Panneaux Willow noirs (Sainte Baume, cycle 6).** Les maillages GroundCover/Willow du jeu sont des panneaux (`Billboard_2K_Mat`, 31 à 58 triangles, un seul LOD) que le jeu rend presque noirs. Un tapis de garrigue fait de ces panneaux donne des pois noirs. Il faut plutôt prendre des arbustes Boxthorn01/02/03 aplatis : échelle horizontale et verticale distinctes, colonne `echelle_z` lue par `construire_niveau.py`. Leurs LOD 2 et 3 n'ont que 8 à 10 triangles (relevé `acr-ref export`), donc on peut en poser des millions.

**Tapis jointif.** Une largeur de touffe égale à 1,25 à 1,55 fois le pas de semis donne un tapis continu. Avec 9 millions de touffes, poser chaque table dès sa lecture dans l'éditeur (`poser_aussitot`), sinon la mémoire de l'éditeur gonfle. Grouper les points avec des clés entières (argsort et split), pas avec des chaînes.

**Murs d'« ouvrages » non aplanis.** Les murs du départ et des entrées de pont rangés dans `ouvrages` doivent aussi recevoir des points plats à leur pied. Un point plat tous les 1 m ne suffit pas : en prendre tous les 25 cm, sur plusieurs rangs, entre le bord et l'arrière du mur.

**Seuil de couvert dans l'image lointaine.** Basculer entre la photo du sol et une couleur de forêt selon un seuil de couvert donne des plaques à bord net. Sous la végétation vue par le LiDAR, poser une seule teinte de sous-bois bruitée, et ne pas mettre de teinte calcaire sur les pentes raides boisées.

**Aperçu hors jeu périmé.** `21_apercu_conducteur.py` lit `terrain_sol.glb`, qui est écrit par l'étape 14 et non par la 08. Pour vérifier une correction de la 08 sans tout refaire : `APERCU_TERRAIN=terrain.glb`.

**Plantes qui s'effacent près de la voiture (Sainte Baume, cycle 7).** Les feuillages SpeedTree du jeu (`M_SpeedTree`, static switch `CameraFadeEnable`) s'effacent entre 6 m et 2 m de la caméra. C'est le cas des pins d'Alep, des érables, des oliviers et des Boxthorn, mais pas des pins noirs, des cyprès ni des herbes. Des plantes au ras de la route disparaissent donc au passage. Le remède est une variante fille du feuillage du jeu qui ne règle que « Camera Fade Start » et « Camera Fade End » (30 et 80 cm), posée sur l'emplacement du feuillage du niveau de détail 0. Le factice du maillage doit avoir les vrais emplacements, et il faut des factices pour `M_SpeedTree` et pour le feuillage. Relevé : `outils/relever_vegetation_jeu.py`.

**Factices des arbres décentrés.** Les arbres SpeedTree ne sont pas centrés sur leur pied : un factice taillé sur (hauteur, largeur) est trop court de 0,5 à 2 m d'un côté. Il faut lui donner les vraies bornes (ExtendedBounds, relevées par acr-ref).

**Distances des niveaux de détail des plantes.** En Ultra, le jeu double les distances des niveaux de détail des plantes (`TreeModelQuality@2`, `foliage.LODDistanceScaleOverride=2`). Un tapis dense reste alors en pleine géométrie jusqu'à environ 90 m. Pour un tapis, régler `InstanceLODDistanceScale` à environ 0,5 : on garde le nombre de touffes, et l'imposteur prend le relais plus tôt.

**Composants d'instances géants.** Un composant d'instances pour toute la spéciale empêche le jeu d'écarter ce qui est hors du champ ou caché derrière le relief (`r.DMOcclusion`). Il faut découper par cases d'environ 500 m à 4 km, en gardant 1 500 instances au moins par composant : sinon on obtient des milliers de petits composants.

**Configuration du jeu.** `acr-ref raw acr/Config/DefaultEngine.ini --out <dossier>` (et `DefaultScalability.ini`) donne les réglages réels : pas de Nanite, de Lumen, de lancer de rayons ni d'ombres virtuelles. Il faut les lire avant de chercher où va le temps d'affichage.

**Ne jamais aplatir une plante du jeu (Sainte Baume, cycle 8).** L'imposteur des arbres et arbustes du jeu (`M_Impostor`, taille tirée d'`ObjectScale`) suppose une échelle uniforme. Une touffe aplatie (échelle verticale plus petite que l'horizontale) est dessinée aplatie de près, mais elle redevient un buisson rond et haut de loin : le versant paraît couvert de loin et se dégarnit en s'approchant. Il faut une échelle uniforme, et choisir le maillage d'après la forme voulue (Boxthorn03, large et bas, rapport hauteur / largeur de 0,51 ; Boxthorn01 et 02, ronds, de 0,9 à 1).

**Durée de la chaîne du décor (Sainte Baume, 26/11/2026).** Vider les dossiers du décor et tout réimporter coûte des heures dès que le décor est riche. Pour la Sainte Baume, il faut 3 h 10 d'éditeur, dont 1 h 43 pour 131 parois, contre 4 min 30 pour 10 M d'instances. La pose doit être incrémentale : garder un maillage ou une texture dont la source a le même SHA-1 et les mêmes réglages d'import (`construire_niveau.py --incremental` de la Sainte Baume, à reporter dans les autres projets). Il faut aussi éviter de reposer un matériau identique sur un maillage gardé : cela le reconstruit.

**Champs de distance inutiles (Sainte Baume, 27/11/2026).** ACR désactive les champs de distance (`r.DistanceFields=0`), mais le projet Unreal en fabrique pour tout maillage importé. Il faut régler `distance_field_resolution_scale` à 0 sur le niveau de détail 0 de nos maillages (StaticMeshEditorSubsystem `get_lod_build_settings` / `set_lod_build_settings`). Pour la Sainte Baume, le paquet du décor a perdu 1,37 Go (8,31 -> 6,94 Go), sans aucun changement à l'écran.
