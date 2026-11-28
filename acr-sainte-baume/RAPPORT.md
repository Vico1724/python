# Rapport : La Sainte Baume (ES 8, Sainte-Baume Rallye 2026)

## Où la trouver

Dans le jeu : **Essai libre → rallye « Sainte Baume Rallye » → La Sainte Baume (16,802 km)**, à côté du Grand Caunet.

**Version installée : `sainte_baume_v1`** (19/11/2026, 13 h 13 ; `INSTALLATION.json` : installé).

- Elle sort de la construction de finition v4 : données, route physique avec 0 FAIL, et décor refait après le vidage du cache Zen.
- Le contrôle du décor est conforme : aucune alerte, décalage entre route et décor de 0,0 cm.
- Le dossier `Paks\~mods` contient maintenant les fichiers du Grand Caunet, ceux de la Sainte Baume et la table commune du menu.
- Le cache Zen d'Unreal a été vidé à votre demande (65,6 Go). La construction suivante a pris 98 minutes au lieu d'environ 75, le temps pour Unreal de le reconstruire.

- Pour revenir en arrière : les versions précédentes restent dans `Z:\acrxs\unreal\dist\`, et `choisir_decor.ps1` sait y revenir.
- Le Grand Caunet, Hafren South (aller et inverse) et BioBio restent installés : rien n'a été retiré.

## Ce qui est fait

La spéciale est **d'un seul tenant**, comme vous l'avez demandé : 16,802 km du départ (D2, côté Gémenos) à l'arrivée (D45A), puis le point stop au PK 17,179.

- **Route physique** :
  - axe, bords et dévers au mètre, d'après le LiDAR HD et BD TOPO ;
  - chaussée en asphalte, pneus asphalte, humidité nulle, ligne idéale calculée.
- **Chronométrage** :
  - départ ;
  - deux intermédiaires : poste 4 au PK 5,180 et poste 8, au carrefour D2 / D45A, au PK 11,461 ;
  - arrivée et point stop ;
  - notes du copilote calculées sur tout le parcours.
- **Décor cuit par Unreal** :
  - sol aux matières du jeu, herbes, buissons ;
  - arbres relevés au LiDAR, en automne (d'après la vidéo de course) ;
  - relief lointain jusqu'à 30 km, falaises et 89 parois rocheuses ;
  - parapets, glissières, poteaux et câbles ;
  - panneaux et rubalises du rallye, marquage au sol ;
  - carrefour D2 / D45A fermé, avec la D2 vers Plan d'Aups prolongée de 140 m.
- **Personnages** : 10 personnages du jeu, placés d'après la vidéo de course :
  - un officiel au départ ;
  - des commissaires aux postes 1 et 8 ;
  - des spectateurs après la première épingle, au parking du col et à l'arrivée.
- **Contrôles hors jeu passés** :
  - `stage-verify` sans FAIL ;
  - chaussée régulière : 0,087 g en moyenne et 0,48 g au plus d'à-coup vertical. C'est proche du Grand Caunet (0,079 / 0,42).
  - comparaison physique conforme ;
  - relecture du décor conforme, aucune alerte de placement ;
  - revue de finition sur 85 paires aperçu / Street View, et ses corrections.

## Choix pris sans vous (détail dans `DECISIONS.md`, 27 entrées)

1. **Une seule spéciale de 16,8 km.** L'ancien découpage en deux (`acr-sainte-baume-1`) est abandonné : il n'a rien installé.
   - La limite de 9 km du skill n'est qu'un seuil du lanceur.
   - Le contrôle de l'hôte (`stage-fit`) passe, sans alerte, sur les 16,97 km.
2. **PK officiels contre longueur réelle.**
   - Le compteur de l'organisateur mesure environ 0,8 % court. La distance réelle entre les lignes est de 16 933 m, mais le menu affiche 16,802 km, la valeur officielle.
   - Le départ est calé localement sur les postes 1 à 3. L'arrivée est posée à ses coordonnées imprimées.
3. **Erreurs du roadbook tranchées** :
   - **CH** : longitude 5.65712 retenue. La carte imprime 5.64712, 900 m à l'ouest, hors de la route.
   - **Poste 9** : PK 12,915 retenu, celui de la carte.
   - **Poste 10** : latitude de la carte retenue.
4. **Pas de vidéo de reconnaissance.** Le décor fixe (murs, parois, glissières) vient de la vidéo de course, du LiDAR et de Street View. Sa confiance est donc au plus « moyenne ».
5. **Défauts du LiDAR corrigés** :
   - Trous ponctuels du relevé aux PK 4 150 et 7 380, qui donnaient 2,3 g d'à-coup, lissés. L'original est gardé.
   - Bords de la chaussée dessinés à la main au poste 2 (PK 2 510-2 600), où le calcul suivait une aire de gravier.
6. **Marquage** :
   - D2 : axiale gardée partout, comme dans la vidéo de course 2026. Les photos Street View 2025 sans axiale précèdent un repeint.
   - D45A : pas d'axiale.
7. **Options par défaut** : personnages et officiels oui, parc d'assistance non. Le lieu est celui du Grand Caunet : météo Alsace, 30 °C de référence et plaque du rallye.

## Écarts connus et risques

- **Fluidité.** Le décor compte environ 955 000 objets (Grand Caunet : 582 000), soit moins au kilomètre, plus 7,5 millions de triangles de parois rocheuses. C'est le premier point à surveiller.
- **Ligne idéale et traces de gomme plus marquées qu'au Grand Caunet** (écart médian à l'axe de 0,62 m contre 0,4 m). Cela vient des nombreuses épingles. C'est gardé tel quel ; dites-moi si les traces paraissent trop fortes.
- **Décor fixe des PK 12 700 à 14 100.** La vidéo n'y avait aucun repère sûr : les objets y sont recalés au mieux, à ±30 m environ.
- **Quatre écarts de chaussée de la revue de finition ont été écartés volontairement.** Pour trois d'entre eux, les photos 2025 montrent une route sans axiale alors que la vidéo de course 2026 en montre une. Le quatrième est un virage confirmé par l'orthophoto.
- **Plantage de l'éditeur Unreal à la fermeture** (code -1073741819). Il est arrivé en v1 et en v3, chaque fois après l'écriture complète du niveau. La relecture du conteneur cuit est conforme. C'est sans effet connu, mais je le note.

## Essai en jeu : ce que je vous demande

Essai libre avec une voiture et des réglages connus, Steam hors ligne. Mettez **« Adhérence de départ » sur Optimale**.

**Enregistrez une vidéo de tout le parcours**, départ arrêté compris. Si possible, faites aussi un tronçon de Bollène ou de Munster pour comparer le ressenti.

| # | À regarder | Réponse attendue |
|---|---|---|
| 1 | Chargement, voiture posée dans le bon sens, nom au menu, longueur (16,802 km) | oui / non |
| 2 | Pneus asphalte proposés, température et météo plausibles | oui / non |
| 3 | Zone rouge de départ, officiels animés au départ et à l'arrivée | oui / non |
| 4 | Chrono : départ, intermédiaires (PK 5,2 et 11,5), arrivée, arrêt au point stop | oui / non |
| 5 | Notes du copilote au bon moment et dans le bon sens, surtout dans les épingles | PK des notes fausses |
| 6 | Adhérence et ressenti de la route (bosses irréelles, route trop lisse) comparés à Bollène ou Munster | appréciation |
| 7 | Murs invisibles, trous, sorties de route mal replacées | PK |
| 8 | Relief lointain, falaises, parois proches (montée vers le col, épingles) | appréciation + captures |
| 9 | Sol, herbe, débris et traces sur la chaussée | appréciation |
| 10 | Arbres ou objets sur la chaussée, objets flottants ou enterrés | PK + captures |
| 11 | Zone de départ, carrefour D2 / D45A, arrivée comparés à la réalité | captures |
| 12 | Fluidité, surtout dans les zones de parois | oui / non |

Vos retours ouvriront un nouveau cycle : calage de votre vidéo, relevé par agents, puis une construction de retouche.

## Le skill, essayé pour la première fois

Cette spéciale est la première faite avec le skill `speciale-rallye`. Neuf oublis du créateur de projet ont été corrigés dans `creer_speciale.py`, sans toucher au Grand Caunet :

- longueur et PK de fin de la chaussée ;
- liste vide d'ouvrages ;
- sens des notes dans les épingles de plus de 180° ;
- boucle sans fin à la lecture des arbres ;
- chemins des maillages ;
- murs BD TOPO à écarter ;
- contrôle de la présence des personnages ;
- et d'autres.

Le gabarit du Grand Caunet ressort toujours à l'identique. Le détail est dans `skill-speciale-rallye/references/pieges.md`, section « Première spéciale faite avec le skill ».

Deux remarques :

- **L'installation automatique (`installer_auto.ps1`) a servi ici pour la première fois** (résultat ci-dessus).
- **La tâche planifiée de reprise n'a pas gardé le mode de permissions de la session.** Pour une prochaine spéciale, vérifiez ce mode avant de partir.

Coût en constructions : quatre au lieu de trois, plus deux relances du décor de la v4. La première a échoué faute de mémoire, avec le disque C: plein. La seconde a réussi après le vidage du cache Zen.

- **v1** : échec de la route physique, faute de personnages placés.
- **v2** : décor découpé avec un ancien placement, non installée.
- **v3** : conforme, gardée en secours.
- **v4** : finition. Le décor a manqué deux fois de mémoire, avec C: plein, puis a réussi. C'est la version installée.

---

# Cycle 2 : retours de l'essai du 20/11/2026

**Version installée : `sainte_baume_v2`** (20/11/2026, 5 h 17 ; construction v5 : route physique sans FAIL, décalage du décor 0,0 cm, aucune alerte, relecture conforme, 1 040 075 objets de décor). La v1 reste rangée dans `Z:\acrxs\unreal\dist\sainte_baume_v1` (`choisir_decor.ps1` pour y revenir).

## Comment j'ai comparé

- **Calage** : votre vidéo est calée sur la barre de progression du jeu, du PK 0 au PK 16 933.
- **Planches** : 173 planches, une tous les 100 m, mettent côte à côte votre essai, la vidéo de course et les images Street View les plus proches (avant, et côté quand il y en a). Elles sont dans `figures/compare_essai1/`.
- **Relevé** : trois agents ont lu toutes les planches et relevé 309 écarts (`data/reference/releve_essai_20261120_v1/`).
- **Mesures** : en plus, j'ai mesuré sur le LiDAR tous les talus raides du bord de route et rendu le relief hors jeu, avec le champ de vision de Street View.

## Parois rocheuses

Le défaut ne vient pas d'un manque de polygones : les parois sont déjà découpées tous les 12,5 cm. Le problème, c'est qu'**il n'y avait pas de roche là où vous voyiez des plans lisses**.

- **Ce qui n'allait pas** :
  - Le LiDAR voit 8,7 km de fronts raides de 2,5 à 36 m de haut le long de la route. 2,6 km n'avaient aucune paroi.
  - Là où il y avait une paroi, elle s'arrêtait à la hauteur relevée sur la vidéo, 1 à 5 m.
  - Au-dessus, on voyait le terrain : une surface lisse couverte de « cailloux » plaqués d'en haut, donc étirés. C'est le plan gris lisse de votre vidéo, par exemple aux PK 1 700, 7 200 et 11 300.
  - Les talus couverts de garrigue recevaient la même matière grise.
- **Ce qui change dans la v2** :
  - Un **masque de roche nue** est calculé au demi-mètre. Il combine la pente du LiDAR, l'infrarouge de la photo aérienne (pas de chlorophylle) et l'absence d'arbres.
  - La roche **monte sur tout le front tant que le calcaire est nu**, jusqu'à 30 m. Au-dessus, la garrigue reprend.
  - **40 parois sont ajoutées** (1,8 km) sur les talus raides qui n'en avaient pas. Il y a maintenant 131 parois sur 10,4 km, pour 10,8 millions de triangles au lieu de 7,6.
  - Sur les **talus végétalisés**, le sol devient terre, herbe sèche et litière au lieu de cailloux gris.
- **Pas encore changé** : la teinte (gris foncé au lieu du calcaire blanc-crème) et les strates horizontales viennent de la matière du jeu. Ce sera le prochain levier si la forme vous convient.

## Relief lointain

- **Sa forme et sa hauteur sont justes.** Rendu hors jeu avec le champ de vision de Street View (90°), il a la même taille et le même profil que les images réelles.
  - S'il paraît plus grand en jeu, c'est que la caméra du jeu est plus étroite (environ 62°), alors que Street View et surtout la GoPro de la course sont très grand angle.
  - Les relevés « trop haut » sont donc un effet d'optique, pas une erreur.
- **Son aspect était faux** : les « aiguilles », les « canyons » et les versants « bruns et nus » venaient de ce que toute face de plus de 48° à moins de 2 km recevait la roche du jeu, même sous la forêt.
- **Correction** : une face raide n'est plus de la roche que là où la photo montre du calcaire clair. 55 % des faces raides (220 000) retrouvent la photo, donc leur végétation.

## La végétation des reliefs lointains est-elle fidèle ?

**Non, pas dans la v1.** Les trois relevés concordent : versants beiges et désertiques, arbustes isolés « à pois » sur un sol ocre, là où la réalité montre une garrigue continue.

- **Pourquoi** : au-delà de 650 m, la végétation est la photo aérienne plaquée sur le relief. Sur le calcaire de la Sainte-Baume, la garrigue vue du ciel est claire, car on voit le sol blanc entre les touffes. Le traitement qui imite la vue depuis la route la prenait pour du sol nu.
- **Ce qui change** :
  - Ce traitement est recalé pour cette garrigue claire.
  - Les buissons 3D des versants vont jusqu'à 450 m au lieu de 380, plus serrés : 225 000 au lieu de 151 000. Les arbres 3D restent jusqu'à 650 m.
  - Le décor passe de 955 000 à 1,04 million d'objets. Le jeu était fluide, mais c'est à revérifier.
- **Limite** : au-delà de 650 m, la végétation reste une image, sans volume.

## Non traité dans ce cycle

Noté dans `DECISIONS.md` (37) :
- parapets trop sombres et un peu hauts (le réel : blancs, environ 50 cm) ;
- filet anti-éboulement du PK 16 600-16 800 ;
- bornes blanches (PK 13 000, 13 600) et glissière bois (PK 14 300) ;
- quelques murets en trop ou manquants ;
- feuillus orangés de novembre.

## À regarder à l'essai de la v2

| # | À regarder | Réponse attendue |
|---|---|---|
| 1 | Parois des PK 1 700, 7 200, 9 300, 11 300, 14 000, 16 300 : roche sur le front nu, garrigue au-dessus ; plus de plan gris lisse | oui / non + PK |
| 2 | Roche apparue à tort sur une pente boisée | PK |
| 3 | Relief lointain : plus d'aiguilles ni de canyons bruns, barres calcaires claires gardées (PK 4 000, 6 600, 10 300) | appréciation |
| 4 | Versants moyens et lointains : garrigue continue plutôt que sol beige à pois | appréciation |
| 5 | Fluidité, avec 9 % d'objets en plus | oui / non |

---

# Cycle 3 : vos captures du 20/11/2026 (reliefs lointains, parois grossières)

**Version installée : `sainte_baume_v3`** (20/11/2026, 21 h 19 ; construction v6). Contrôles hors jeu : route physique sans FAIL, décor bien posé sur la route (décalage 0,0 cm), aucune alerte, relecture conforme. Les versions v1 et v2 restent rangées dans `Z:\acrxs\unreal\dist\`.

## Ce que montraient vos captures

1. **Grandes falaises lointaines** (PK 3,4 et 6,5) : leurs faces étaient une photo aérienne étirée en traînées verticales, avec seulement des « dents » de roche claire sur la crête.
   - C'était en partie ma faute : en v2, j'avais gardé la roche seulement sur les faces claires de la photo. Or une falaise tournée vers le nord est dans l'ombre, donc sombre sur la photo.
2. **Talus et versants près de la route** (PK 6,2 et 9,9) : grossiers et striés.
   - Le terrain n'avait que 2 à 4 m de maille au-delà de 15 m de la route.
   - Sa matière est projetée d'en haut, ce qui l'étire sur les pentes.
3. **Pentes boisées devenues beige sable**, à cause de la terre que j'y avais ajoutée en v2.

## Ce qui change dans la v3

- **Roche fine sur les talus nus du couloir.** Les faces de terrain de plus de 40° que le LiDAR et la photo infrarouge disent nues, à plus de 6 m de la route, sont refaites en roche :
  - facettes de 30 à 50 cm, altitude relue sur le LiDAR à 50 cm ;
  - bancs horizontaux, joints creusés et blocs en relief ;
  - texture de roche posée sur la face, et non plus plaquée d'en haut ;
  - au total, 737 000 triangles en plus des parois du bord de route (10,8 millions).
- **Terrain du couloir plus fin** : 1,5 m de maille jusqu'à 60 m de la route, puis 2 m (2, puis 4 m auparavant).
- **Relief lointain plus précis** :
  - le LiDAR à 2 m va maintenant jusqu'à 4,5 km de la route (2,2 km auparavant) ;
  - maillage de 4 m jusqu'à 400 m, 8 m jusqu'à 2 km, 16 m jusqu'à 4,5 km ;
  - 4,85 millions de triangles au lieu de 3,3.
- **Falaises lointaines en roche jusqu'à 4,5 km, sauf là où c'est boisé.**
  - Le boisé est reconnu à la hauteur de végétation du LiDAR ou à une photo nettement verte, et non plus à la clarté.
  - 501 000 faces raides sont en roche, et 87 000 faces boisées gardent la photo.
- **Pentes boisées** : litière, herbe sèche et herbe verte au lieu de terre beige.

## Limites et point à surveiller

- **Teinte de la roche** : rien n'a changé ici. Elle reste celle de la matière du jeu (Bollène), plus grise et plus foncée que le calcaire blanc-crème de la Sainte-Baume. Si les formes vous conviennent maintenant, c'est le prochain levier.
- **Contrôle visuel** : je n'ai pu vérifier qu'hors jeu les formes et le fait que la construction tourne. L'outil d'aperçu ne rend pas les matières du jeu, donc le rendu final reste à voir en jeu.
- **Fluidité** : il y a environ 2,8 millions de triangles en plus au total, dont 1,5 million pour le relief lointain et 0,5 million pour le terrain du couloir. Le nombre d'objets de décor ne change pas (1,04 million). La fluidité est à revérifier.

## À regarder à l'essai de la v3

| # | À regarder | Réponse attendue |
|---|---|---|
| 1 | Grande barre lointaine (PK 3,4 et 6,5) : roche sur toute la face, plus de traînées de photo ni de « dents » isolées | oui / non + capture |
| 2 | Talus du couloir (PK 6,2, 9,9, 1,7, 9,3) : roche en bancs fins là où c'est nu, plus de facettes ni de stries | oui / non + capture |
| 3 | Roche apparue à tort sur une pente boisée, au loin ou près | PK + capture |
| 4 | Pentes boisées : plus de beige sable | appréciation |
| 5 | Fluidité | oui / non |

# Cycle 4 : essai de la v3 du 22/11/2026 (roche creuse, parapets, versants)

**Version installée : `sainte_baume_v4`** (23/11/2026, 2 h 48 ; construction v7, 181 min). Les cycles 4 et 5 de `STRATEGIE_RENDU.md` ont été fusionnés, à votre demande. Les versions v1 à v3 restent rangées dans `Z:\acrxs\unreal\dist\`.

Contrôles hors jeu :
- route physique sans FAIL ;
- décor bien posé sur la route (décalage 0,0 cm) ;
- aucune alerte de construction : l'éditeur a posé 1 757 534 instances et 1 025 acteurs, autant que le manifeste ;
- relecture conforme hors niveau (voir « Limites » plus bas).

## Causes trouvées

Vos captures n'étaient pas exhaustives : j'ai donc cherché des causes générales et corrigé partout, pas seulement aux PK photographiés.

1. **Roche creuse, trous blancs.** Une partie des faces de roche était tournée à l'envers : le jeu ne dessine pas l'envers d'une face, il montre ce qu'il y a derrière.
   - En cause, le retournement face par face des parois et des talus.
   - Mesure depuis l'œil du pilote : 13,9 % des pixels de roche vus de dos au PK 2,7 et 8,8 % au PK 8,7.
2. **Artefacts, traînées sur les parois.** La texture était projetée par sommet, ce qui l'étirait de 3 à 6 fois sur les côtés des blocs.
3. **Parapets séparés de la route par un fossé.**
   - 23 parapets étaient posés de 0,4 à 1,5 m en retrait du bord, d'après mon relevé : c'est trop.
   - Le terrain entre le bord et le parapet suivait le LiDAR, qui y voit une rigole.
4. **Collines nues ou à lisière géométrique.**
   - Les arbres 3D s'arrêtaient à 900 m, sans raison de données (prudence sur la fluidité, héritée du Grand Caunet).
   - Au-delà, l'image lointaine passait du boisé au nu sur un seuil net, et peignait la garrigue en vert gazon.
5. **Végétation d'automne absente.** Vos photos de la Sainte-Baume montrent des feuillus roux et jaunes dans les chênaies, et la v3 était entièrement verte.

## Ce qui change dans la v4

- **Roche** :
  - chaque paroi est orientée d'un bloc vers la route, et les talus ne sont plus retournés face par face ;
  - la texture est posée selon 8 directions verticales et une direction de dessus ;
  - la matière est plus claire et plus crème (calcaire de la Sainte-Baume) ;
  - les falaises lointaines ont des cannelures et des coulures verticales.
- **Parapets** :
  - reculs ramenés à 0,3 m au plus (relevés d'origine gardés dans `ouvrages_parapets.json`) ;
  - terrain posé à 3 cm sous le bord de chaussée jusqu'à 0,9 m derrière le parapet.
- **Arbres 3D jusqu'à 4,3 km** de la route, avec une frange jusqu'à 4,5 km, visibles jusqu'à environ 5 km :
  - 434 000 arbres sur les versants, dont 222 000 pins et 92 000 feuillus d'automne ;
  - 638 000 buissons de garrigue jusqu'à 1 km.
  - La présence suit la hauteur de végétation du LiDAR de façon progressive, sans seuil net.
- **Automne** : part de feuillus caducs prise pour chaque peuplement de la BD Forêt (85 % dans les chênaies pubescentes, 4 % dans les pinèdes). Elle s'applique aux arbres 3D comme aux images lointaines.
- **Images lointaines** :
  - lisières bruitées ;
  - calcaire nu en gris clair, et non plus en garrigue verte ;
  - voile bleu-gris au-delà de 3,5 km.
- **Sol du couloir** : la garrigue passe à l'herbe sèche, au cailloutis et à la litière ; l'herbe verte rase ne reste qu'à l'accotement.

Contrôles hors jeu de la roche, avec le même test sur l'ancien et le nouveau code (`scripts/outils/controle_visibilite_roche.py`, `controle_roche.py`) :

| | v3 | v4 |
|---|---|---|
| Pixels de roche vus de dos, PK 2,7 | 13,9 % | 0 % |
| Pixels de roche vus de dos, PK 8,7 | 8,8 % | 0,01 % |
| Pixels de roche vus de dos, autres PK testés | | 0 à 0,02 % |
| Étirement médian de la texture des parois | 3 à 6 sur les côtés | 1,02 |
| Étirement médian de la texture des talus | 3 à 6 sur les côtés | 1,25 |
| Faces étirées de plus de 2 fois | | 0 |

## Y a-t-il une trajectoire idéale pour l'adhérence ?

Oui, depuis la première version :
- la route physique porte une trajectoire de courbure minimale, calculée jusqu'à 1,2 m du bord (`09_export_stage_ir.py`) ;
- l'adhérence est pleine sur la trajectoire (1,0) et baisse à 0,92 en dehors ;
- la trace de gomme va de 0,5 en ligne droite à 1,0 dans les épingles ;
- des gravillons sont poussés hors de la trajectoire.

Pour la sentir, choisissez **« Adhérence de départ : Optimale »** dans le menu.

## Limites

- **Le niveau cuit n'a pas pu être relu.** L'outil de relecture (`acr-ref`) ne sait plus écrire en JSON un niveau de 1,76 million d'instances : il manque de mémoire, avec une chaîne .NET limitée à 1 Go. Le reste de la relecture est conforme : matières, réglages du jeu, masques de sol, couleurs de sommet.
  - Les nombres d'objets viennent du rapport de l'éditeur, qui a posé le niveau juste avant la cuisson.
  - Les distances de disparition des arbres n'ont donc pas été relues après la cuisson.
  - Si des arbres lointains ne s'effacent pas, ou disparaissent trop tôt, dites-le moi.
- **Rendu** : je n'ai vu les matières du jeu qu'en jeu, jamais hors jeu. La teinte de la roche et l'automne restent à juger chez vous.
- **Fluidité** : il y a 1,76 million d'objets de décor contre 1,04 million en v3. Vous avez dit que la fluidité n'était pas un problème, mais un chiffre m'aiderait.

## À regarder à l'essai de la v4

| # | À regarder | Réponse attendue |
|---|---|---|
| 1 | Roche du bord de route et des talus : plus de trous blancs, de roche « creuse » ni de traînées | oui / non + PK + capture |
| 2 | Teinte de la roche : calcaire clair, plus proche de vos photos | appréciation |
| 3 | Parapets collés à la chaussée, sans fossé | oui / non + PK |
| 4 | Versants lointains : boisés jusqu'au loin, lisières naturelles, plus de collines nues à tort | appréciation + capture |
| 5 | Feuillus d'automne : taches rousses et jaunes crédibles, ni trop ni trop peu | appréciation |
| 6 | Voile au loin : profondeur sans brouillard excessif | appréciation |
| 7 | Arbres lointains qui apparaissent ou disparaissent brusquement | PK + capture |
| 8 | Trajectoire idéale sensible avec « Adhérence de départ : Optimale » | oui / non |
| 9 | Fluidité (images par seconde si possible) | chiffre ou appréciation |

Une vidéo embarquée de l'essai, même courte, m'aiderait autant que des captures : elle montre tout le parcours.

# Cycle 5 : essai de la v4 du 23/11/2026 (versants tachetés, roche en feuilles, garrigue, parapets)

**Version installée : `sainte_baume_v5`** (23/11/2026, 23 h 37 ; construction v8, 171 min). Les versions v1 à v4 restent rangées dans `Z:\acrxs\unreal\dist\`.

Contrôles hors jeu :
- route physique sans FAIL ;
- décor posé sur la route au même endroit (décalage 0,0 cm) ;
- 0 alerte de construction : 3 421 484 instances et 958 acteurs posés, autant que le manifeste ;
- relecture conforme hors niveau.

## Street View dans les 4 directions ?

Avant ce cycle, non : il n'y avait qu'une vue vers l'avant tous les 100 m. Depuis ce cycle, oui : avant, arrière, gauche et droite tous les 100 m, soit 761 vues et 68 planches. Ce sont des références de comparaison seulement, jamais des textures. Il n'y a pas de vue là où Google n'est pas passé.

## Causes trouvées (vidéo, captures et annotations en bleu)

1. **Couleurs tachetées sur les versants**, trois causes :
   - l'automne de la v4 peignait des points orange sur la moitié du massif ;
   - la végétation lointaine sortait gris-bleu en jeu (couleur médiane 95, 97, 77), contre un vert-jaune franc sur Street View (103, 112, 69) ;
   - les arbres 3D lointains, presque noirs, faisaient des pois réguliers.
2. **Roche grossière, impression de vide** :
   - derrière chaque arête de banc, le dessus redescendait jusqu'au terrain ; chaque arête était une lame mince devant un creux noir ;
   - les décrochements et les joints creusaient des fentes d'ombre.
3. **Arêtes rocheuses géométriques** : la roche était choisie face par face. Une face raide isolée devenait un triangle gris posé sur la pente, aussi bien sur les talus que sur les falaises lointaines.
4. **Garrigue en buissons ponctuels sur une photo** :
   - les buissons ne commençaient qu'à 135 m de la route, avec un pas de 3,2 m ;
   - près de la route, il n'y avait donc que l'image du sol.
5. **Bug de terrain entre route et parapet** : entre le trou de la route (0,5 m au-delà du bord) et la grille du terrain, de longs triangles en dents de scie remontaient devant le pied des murs.
6. **Roche trop beige** : Street View montre un calcaire presque blanc (PK 1,3, à gauche).

## Ce qui change dans la v5

- **Plus d'automne** : ni points orange, ni érables jaunes.
- **Versants** :
  - image lointaine plus verte et plus jaune, sans gris-bleu ;
  - voile au loin plus léger (à partir de 4,5 km, 45 % au plus, moins bleu) ;
  - au-delà de 1,25 km, les arbres 3D ne restent que dans les vrais bois, et la garrigue y est rendue par l'image.
  - 45 % de pins au lieu de 65 %.
- **Tapis de garrigue** :
  - 2,42 millions de buissons dès 12 m de la route, tous les 1,7 m jusqu'à 500 m puis tous les 2,6 m jusqu'à 1 km ;
  - au moins 0,9 à 1,5 m de haut, là où le LiDAR voit de la végétation basse ;
  - pas sur la roche nue, le bâti ni les murs.
  - En v4, il y en avait 638 000, à partir de 135 m.
- **Roche** :
  - seules les plaques d'un seul tenant sont habillées : 30 m² au moins sur les talus, 400 m² au moins pour les falaises lointaines ;
  - 23 306 faces isolées des talus sont rendues au terrain ;
  - les faces de falaise passent de 379 779 à 209 498 ;
  - le dessus des bancs reste plein jusqu'au talus, sans creux derrière les arêtes ;
  - décrochements et joints réduits ;
  - matière moins saturée et plus blanche.
- **Parapets** : environ 8 600 points plats ajoutés au terrain le long des murs, entre le bord de la chaussée et l'arrière du mur.

Contrôle de la roche vue depuis l'œil du pilote, aux PK 1,3 ; 1,25 ; 0,4 ; 2,7 et 8,7 : de 0 à 0,04 % des pixels de roche sont vus de dos.

## Limites

- Je n'ai pas vu le rendu en jeu : la teinte des versants et l'épaisseur du tapis de garrigue restent à juger chez vous.
- Le nombre d'objets de décor double (3,42 millions contre 1,76 million). Si la fluidité baisse trop, je peux espacer le tapis entre 500 m et 1 km.
- Pistes pas encore traitées : fond de vallée un peu flou, sol du couloir qui fait encore « pelouse » par endroits, trous sombres sur certains rochers lointains.
- Le niveau cuit est toujours trop gros pour être relu en JSON. Les nombres viennent du rapport de l'éditeur.

## À regarder à l'essai de la v5

| # | À regarder | Réponse attendue |
|---|---|---|
| 1 | Jonction route-parapet : plus de terrain qui remonte en dents de scie devant le mur | oui / non + PK |
| 2 | Couleur des versants : plus de taches orange ni de pois sombres, vert crédible | appréciation + capture |
| 3 | Garrigue : tapis végétal continu et épais, plus de buissons isolés sur une photo | appréciation + capture |
| 4 | Roche : plus de lames creuses ni de triangles gris, arêtes naturelles, calcaire clair | oui / non + PK + capture |
| 5 | Collines : plus de cassure nette de la végétation | appréciation |
| 6 | Fluidité (images par seconde si possible) | chiffre ou appréciation |

Comme pour la v4, une vidéo de l'essai avec vos annotations sur les captures est ce qui m'aide le plus.

# Cycle 6 : essai de la v5 du 23/11/2026 (végétation des reliefs, raccords, parois en escalier, parapets du départ)

**Version installée : `sainte_baume_v6`** (24/11/2026, 4 h 42 ; construction v9, 215 min). Les versions v1 à v5 restent rangées dans `Z:\acrxs\unreal\dist\`.

Contrôles hors jeu :
- route physique sans FAIL ;
- décor posé sur la route au même endroit (décalage 0,0 cm) ;
- 0 alerte de construction : 10 387 438 instances et 969 acteurs posés, autant que le manifeste ;
- relecture conforme hors niveau ;
- paquet de 6,6 Go (4,6 Go pour la v5).

## Causes trouvées (captures de `test2`, vidéos, Street View)

1. **Garrigue en pois noirs, même au loin** : les buissons du tapis de la v5 étaient des panneaux plats (Willow, `Billboard_2K_Mat`) que le jeu rend presque noirs. Ils disparaissaient à 1,25 km.
2. **Reliefs dégarnis** :
   - au-delà de 650 m, il n'y avait qu'un arbre tous les 10,5 à 14 m ;
   - les pentes de plus de 40° n'avaient aucune végétation, même boisées.
3. **Raccords de couleur sur les pentes** : l'image lointaine basculait d'un coup entre la photo du sol clair et le vert de pinède. D'où des plaques à bord net et un aspect « photo collée ».
4. **Coulures blanches** : la teinte calcaire des falaises était posée aussi sur des pentes raides boisées.
5. **Relief lointain grossier** : grille de 8 à 16 m, contours de falaise en dents de scie.
6. **Parois en escalier** :
   - chaque banc était un front vertical surmonté d'un replat ;
   - Street View (PK 5,7, à gauche) montre un talus de calcaire crème en lits fins, penché de 60 à 75°.
7. **Parapets du départ** :
   - pointes de terrain au pied du mur de pierre (PK 262-322), où il n'y avait de point plat que tous les 1 m ;
   - le mur de béton du départ et les murs d'entrée de pont n'étaient pas aplanis ;
   - le parapet du PK 32,6 commençait 0,3 m en retrait du mur du départ.

## Ce qui change dans la v6

- **Tapis végétal en 3D jusqu'à 4,5 km** : 9,19 millions de touffes (2,42 millions en v5, jusqu'à 1 km).
  - Ce sont de vrais arbustes (Boxthorn) aplatis en touffes, éclairés comme les arbres et jointifs.
  - Pas de 1,6 m près de la route, jusqu'à 4,8 m vers 4,5 km. Visibles jusqu'à 6 km.
  - Répartition : 6,09 millions de garrigue, 2,67 millions de sous-étage des bois, 0,44 million de touffes basses clairsemées sur les zones que le LiDAR voit nues.
  - Rien sur la roche nue ni sur les pentes rocheuses : 0,65 million de places écartées.
  - Les buissons relevés du couloir sont eux aussi des Boxthorn aplatis.
- **Bois fermés** : 515 000 arbres de versant (pas de 6,5 à 9,5 m), gardés sur les pentes raides boisées et visibles jusqu'à 6 km.
- **Sol sous la végétation unifié** :
  - partout où le LiDAR voit de la végétation, le sol des images lointaines prend une seule teinte de sous-bois olive. Il est bruité, sans seuil net, et il n'y a plus de photo du sol dessous ;
  - dans le couloir, 86 % de la carte du sol vire au même sous-bois au-delà de 12 à 22 m de la route ;
  - plus de teinte calcaire sur les pentes raides boisées.
- **Relief lointain** : 13,4 millions de triangles (4,85 millions en v5).
  - Le pas est de 4 m jusqu'à 2 km, puis de 8 m jusqu'à 4,5 km.
  - Sur les versants raides, le pas descend jusqu'à 2 m.
  - Le raccord avec le terrain du couloir est exact au millimètre.
- **Parois du bord de route** :
  - 131 parois sur 10,4 km, pour 12,6 millions de triangles ;
  - lits fins de 12 à 30 cm, front penché en arrière de 58 à 80°, petits décrochements ;
  - calcaire crème au lieu du gris bleuté.
- **Parapets** :
  - environ 90 000 points plats tous les 25 cm, sur 5 rangs entre le bord de route et l'arrière du mur ;
  - les murs du départ et des ponts sont compris ;
  - le parapet du PK 32,6 part du bord de route, sans décrochement avec le mur du départ ;
  - sur l'aperçu hors jeu, les pointes du PK 265 ont disparu.

## Limites

- Je n'ai pas vu le rendu en jeu. La densité du tapis et la teinte du sous-bois restent à juger chez toi.
- **Charge** : trois fois plus d'objets qu'en v5 (10,4 millions contre 3,4), et un relief lointain presque trois fois plus fin.
  - Si la fluidité baisse, voici ce que je peux réduire, dans l'ordre : le pas du tapis au-delà de 2 km, sa portée d'affichage, puis le pas du relief au-delà de 2 km.
- **Aperçu hors jeu** : une petite tache sombre demeure au PK 290, ainsi que de légères bosses au pied du mur du départ (PK 25).
- Le niveau cuit est toujours trop gros pour être relu en JSON. Les nombres viennent du rapport de l'éditeur.

## À regarder à l'essai de la v6

| # | À regarder | Réponse attendue |
|---|---|---|
| 1 | Reliefs éloignés : couverts de végétation, sans pois noirs ni « photo collée » | appréciation + capture |
| 2 | Garrigue : tapis continu, de près comme à plusieurs km | appréciation + capture |
| 3 | Raccords de couleur sur les pentes : plus de plaques à bord net | oui / non + capture |
| 4 | Parois du bord de route : lits fins penchés, plus d'escalier | appréciation + PK |
| 5 | Départ : bord de route et pied des parapets propres (PK 0 à 350) | oui / non + PK |
| 6 | Finesse du relief lointain (contours des crêtes et falaises) | appréciation |
| 7 | Fluidité, et temps de chargement de la spéciale | chiffre ou appréciation |

# Cycle 7 : essai de la v6 du 25/11/2026 (fluidité, plantes qui disparaissent de près)

**Version installée : `sainte_baume_v7`** (25/11/2026, 4 h 10 ; seul le décor a été reconstruit, en 195 min). La route (gomme du Grand Caunet), la table du menu et l'essai sur Munster ne changent pas. L'essai Munster reprend le même décor, il profite donc aussi des corrections.

Consigne : plus de fluidité, sans rien perdre en végétation. **Aucune plante n'est retirée ni déplacée** : 10 387 438 instances, exactement comme en v6.

## Causes trouvées

1. **Plantes qui disparaissent quand on s'en approche.**
   - Dans le jeu, les feuillages des pins d'Alep, des érables, des oliviers et des Boxthorn (le tapis et les buissons) ont un fondu près de la caméra : ils s'effacent entre 6 m et 2 m de l'objectif.
   - Les pins noirs, les cyprès et les herbes ne l'ont pas : d'où « certaines » végétations.
   - Nos plantes au ras de la route s'effaçaient donc au passage.
   - S'y ajoutait un défaut des boîtes de tri de nos maillages provisoires : elles étaient trop petites de 0,5 à 2 m, car les arbres du jeu ne sont pas centrés sur leur pied. Cela pouvait faire disparaître des arbres au bord de l'écran ou derrière une crête.
2. **Fluidité.**
   - En qualité Ultra, le jeu double la distance à laquelle les plantes restent en pleine géométrie. Avec une touffe tous les 1,6 m, environ 9 000 touffes de 3 200 triangles restaient détaillées autour de la voiture, jusqu'à 90 m.
   - Les plantes formaient quelques blocs géants : un seul pour tous les arbres des versants, et un tous les 2 km pour le tapis. Le jeu ne pouvait donc rien écarter de ce qui est hors du champ ou caché derrière le relief.
   - Les parois (12,6 millions de triangles) et les falaises lointaines (1,8 million) étaient toujours affichées en pleine définition, même à plusieurs kilomètres.

## Ce qui change dans la v7

- **Feuillage proche** : variantes des feuillages du jeu qui ne s'effacent que si la caméra est dans la plante (de 80 à 30 cm). Elles sont posées sur toutes nos plantes concernées : 22 feuillages, 145 groupes.
- **Boîtes de tri** : les vraies dimensions des 56 maillages de végétation du jeu.
- **Découpage** : 2 420 blocs de 500 m à 4 km, avec au moins 1 500 plantes par bloc en moyenne. Avant, il y en avait environ 150, dont certains couvraient toute la spéciale.
- **Tapis** : la version simplifiée du jeu, celle qu'on voit déjà au loin, prend le relais vers 45 m au lieu de 90 m. Les buissons du bord de route et les arbres gardent les distances du jeu.
- **Parois et falaises** : quatre niveaux de détail (100 %, 50 %, 25 % et 10 % des triangles). Une paroi de 100 m reste entière jusqu'à environ 240 m.

## Limites

- Je n'ai pas pu mesurer le gain en images par seconde : seul ton essai le dira.
- Le tapis passe à sa version simplifiée deux fois plus près. Entre 45 et 90 m, les touffes peuvent paraître un peu plus plates.
- Le paquet du décor grossit (8,3 Go contre 6,6), à cause des niveaux de détail des parois. Le chargement peut être un peu plus long.
- Si la fluidité reste insuffisante, d'autres pistes existent, toujours sans retirer de plantes :
  - des niveaux de détail pour le relief lointain (13,4 millions de triangles), avec un soin particulier aux raccords entre dalles ;
  - des ombres d'arbres limitées aux abords de la route.
- **Retour à la v6**, si besoin : jeu fermé, remettre dans `~mods` les trois fichiers `zz_gc_saintebaume_P.*` de `Z:\acrxs\unreal\dist\sainte_baume_v6_gomme_gc`.

## À regarder à l'essai de la v7

| # | À regarder | Réponse attendue |
|---|---|---|
| 1 | Fluidité par rapport à la v6, au même endroit (images par seconde si possible) | chiffre ou appréciation |
| 2 | Plantes au bord de la route : restent-elles visibles quand on passe à côté ? | oui / non + PK |
| 3 | Tapis de garrigue entre 40 et 100 m : toujours aussi dense et naturel ? | appréciation + capture |
| 4 | Arbres ou touffes qui « sautent » (apparaissent ou changent d'un coup) | PK + capture |
| 5 | Parois et falaises vues de loin : pas de trous ni de formes cassées | oui / non + capture |
| 6 | Temps de chargement de la spéciale | appréciation |

# Cycle 8 : végétation qui change en s'approchant (captures du 25/11/2026, 20 h 17)

**Version installée : `sainte_baume_v8`** (26/11/2026, 0 h 45). Seul le décor change : la route, la table du menu et l'essai Munster sont les mêmes.

## Ce que montrent les captures

En roulant vers le mur du virage du départ :
- à 21 km/h, le versant paraît couvert d'un tapis vert continu de buissons ronds ;
- à 12 puis 5 km/h, on voit des touffes basses et séparées, sur du sol nu.

## Cause

Au cycle 6, j'avais **aplati** les touffes du tapis et les buissons du bord de route : par exemple, un arbuste de 3,9 × 3,5 m était ramené à 2,2 × 1 m.
- De près, le jeu les dessine bien aplaties.
- De loin, il les remplace par son « imposteur », une image du buisson. Cette image suppose une mise à l'échelle uniforme : elle redessinait des buissons ronds et hauts.

La v7 a avancé ce relais de 90 à 45 m pour la fluidité, ce qui l'a rendu bien visible.

## Correction

- **Échelle uniforme** pour toutes les touffes et tous les buissons.
- **Garrigue** : l'arbuste du jeu naturellement large et bas (Boxthorn03, 8,2 × 4,2 m), réduit sans déformation. Une touffe proche fait 2,2 m de large et 1,1 m de haut.
- **Touffes hautes** : les arbustes ronds.
- **Même nombre de plantes**, aux mêmes places. L'imposteur a maintenant la même forme que la touffe : le relais ne doit plus se voir.
- **Imposteur un peu plus tôt** pour garder la fluidité (le Boxthorn03 est plus détaillé de près) : vers 35 à 50 m pour le tapis, un peu plus loin pour les buissons du bord de route.

## À regarder à l'essai de la v8

| # | À regarder | Réponse attendue |
|---|---|---|
| 1 | Même trajet que les captures de 20 h 17 : le versant garde-t-il le même aspect en s'approchant ? | oui / non + captures |
| 2 | Densité de la garrigue de près (sol nu visible entre les touffes ?) | appréciation + capture |
| 3 | Fluidité par rapport à la v7 | appréciation |
| 4 | Plantes du bord de route : visibles au passage, sans changer de forme | oui / non + PK |

# Cycle 9 : essai du 28/11/2026 (travail autonome, sans questions, jusqu'à nouvel ordre)

**Versions installées** : `sainte_baume_v10` (28/11, 4 h 25, cycle 9a), puis `sainte_baume_v11` (28/11, 6 h 05, cycle 9b). Seul le décor change ; la route et le menu de la 0.7 restent en place.

## Méthode

- Vidéo d'essai calée sur la barre de progression.
- 85 planches tous les 200 m, avec au même PK l'essai, la vidéo de course et Street View (avant et côté).
- Mesures sur les images, revue de 34 vues de côté Street View pour les parois.
- Tes sorties de route ne sont pas prises en compte.

## Ce qui a été trouvé et corrigé

| Constat | Mesure ou preuve | Correction |
|---|---|---|
| Chaussée trop sombre | Rapport enrobé / ligne blanche : 0,41 en jeu, 0,58 en course, 0,84 sur Street View | Enrobé éclairci de 50 % (9a) |
| Parapets de pierre gris bleuté | Street View aux PK 1 808, 5 816, 15 208, 16 414 : moellons calcaires presque blancs | Pierre plus claire et plus blanche (9a) |
| Roche d'un seul gris | Beige-ocre jusqu'au PK 10 500, gris-blanc après le PK 13 900 et sur le massif | Deux roches selon le PK : beige-ocre avant le PK 12 000, gris-blanc après et sur les falaises lointaines (9a, 9b) |
| Parois trop hautes (PK 7 100 à 10 450 surtout) | Street View : 1 à 5 m de roche sous une garrigue dense, là où le relevé de la course donnait 5 à 20 m | 16 parois ramenées à leur hauteur Street View ; la roche ne monte plus au-dessus (9b) |
| Aplats de sol nu (PK 3 400) | Garrigue basse continue en réalité | +368 000 touffes sur le sol que le relevé voit nu (9a) |
| Risque de fentes au bord des falaises lointaines | Niveaux de détail ajoutés au cycle 7 sur des falaises découpées dans le relief | Falaises sans niveaux de détail automatiques (9a) |

Gardé tel quel : l'herbe verte des accotements, car la vidéo de course la montre aussi.

## Optimisation (en construction)

- **Textures** : la plupart se chargent déjà à la demande (mips classiques, et texture virtuelle pour les masques du terrain). Seul le détail de ce qui est vu est chargé.
- **Relief lointain** : 13,4 millions de triangles, toujours entiers jusqu'ici.
  - Des « jupes » sont ajoutées sous les bords des dalles : de courtes bandes verticales, invisibles de dessus, qui bouchent les fentes entre deux dalles à des niveaux de détail différents.
  - Les dalles reçoivent alors quatre niveaux de détail (100 %, 50 %, 25 % et 12 % des triangles). Une dalle d'un kilomètre reste entière jusqu'à environ 3 km.

## À regarder à l'essai

| # | À regarder | Réponse attendue |
|---|---|---|
| 1 | Chaussée : gris clair, plus de « goudron noir » | appréciation |
| 2 | Parapets de pierre : moellons clairs (PK 1 800, 5 800, 8 800, 15 200, 16 400) | appréciation + capture |
| 3 | Talus des PK 7 100 à 10 450 : bande de roche basse sous la végétation, au lieu de falaises | appréciation + capture |
| 4 | Couleur de la roche : beige-ocre dans la première moitié, gris-blanc dans la dernière | appréciation |
| 5 | Relief lointain : aucune fente, aucun trou, pas de saut visible au changement de détail | oui / non + capture |
| 6 | Fluidité | appréciation |

## Suite du cycle 9 (28/11/2026, après midi)

| Version | Changement |
|---|---|
| v13 | Parois adoucies : moins d'aspect « pavés empilés » (PK 14 200, 16 800) |
| v14 | Talus rocheux plafonnés au-dessus des parois corrigées (garrigue dense sur Street View) |
| v15 | Garrigue posée sur ces pentes rendues au terrain |
| v16 | 17 balises de bord de route du jeu (délinéateurs blancs de 1,18 m) au lieu des blocs calcaires qui figuraient les bornes blanches (PK 11 800 à 13 600) |
| v17 | Feuillage éclairci de 15 %, de près comme de loin. Mesure : le vert était environ 35 % trop sombre par rapport à la vidéo de course (teinte et saturation justes). |

À regarder en plus : balises blanches vers le PK 13 000 ; clarté du feuillage (trop clair ou juste, selon l'heure de jeu choisie).

## Cycle 9h (28/11/2026 au soir, après l'essai de la v17) — installé comme `sainte_baume_v18`

| Changement | Détail |
|---|---|
| Arrêt de fin | Point stop avancé de 25 m (PK 17 302) : la zone rouge et le commissaire ne sont plus recalés contre la fin du tracé ; le commissaire se tient 3,2 m après le début de la zone, comme à Hafren |
| Tonnelles | Une tonnelle et une table à l'arrivée (PK 16 960, à gauche) ; celle du stop déplacée sur le replat (PK 17 282), elle s'enfonçait dans la pente |
| Pierre des parapets | Teinte réchauffée vers celle du matériau d'origine du jeu, moellons plus petits : les murets étaient bleutés (PK 15 600, 16 800) |
| Parapet du PK 5 800 | Le haut mur de pierre de droite devient un muret de béton bas au PK 5 845-5 900, là où Street View le montre |

À regarder à l'essai de la v18 : s'arrêter dans la zone rouge sans toucher le commissaire ; tonnelle de l'arrivée ; couleur des murets (beige clair, plus de bleu) ; PK 5 800, accotement ouvert à droite puis muret bas dans le virage.

