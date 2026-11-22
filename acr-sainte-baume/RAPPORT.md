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
