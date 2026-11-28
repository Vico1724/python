# Décisions prises en mode autonome — La Sainte Baume (ES 8 et 11, Sainte-Baume Rallye 2026)

Chaque choix : date, choix, raison, comment revenir dessus.

## 18/11/2026

1. **Une seule spéciale de 16,802 km** (décision du directeur, 18/11/2026 au soir : « au final, la spéciale en un seul bout »).
   - Historique : un premier découpage en deux parties au poste 6 avait été pris en autonomie (hôte annoncé à 9 km au plus) ; le projet `acr-sainte-baume-1` (départ → poste 6) reste sur le disque, abandonné, rien n'en a été installé.
   - Ce que vaut la limite de 9 km : c'est un seuil de tri de `acr-ref stage-fit` (outil du lanceur d'ACR Extra Stages, `--max-length 9000`), que notre chaîne n'appelle pas ; `stage-build` n'a pas de limite de longueur. La contrainte réelle est que la route tienne dans la boîte du monde élargie de Hafren South : contrôlée hors jeu avec `stage-fit --max-length 20000` sur notre export.
   - Risque : aucune spéciale de plus de 6,7 km n'a été essayée en jeu ; environ 2,5 fois plus d'objets de décor qu'au Grand Caunet (fluidité), cuisson plus longue. Suivi dans RAPPORT.md.
2. **Arrivée et point stop** : PK 16,802 et 17,179 du roadbook (ralentisseur au PK 16,902 posé comme point de liaison).
3. **CH** : longitude 5.65712 (case p. 79) retenue ; la carte p. 80 imprime 5.64712, 900 m à l'ouest, hors de la route.
4. **INTER 10** (partie 2) : latitude 43.33308 de la carte retenue (la case imprime 43.31308, incohérent avec les postes voisins). INTER 9 : PK 12,615 des cases (la carte imprime 12,915) ; à trancher par le calage du tracé.
5. **Intermédiaires du chrono** : postes 4 (PK 5,180) et 8 (PK 11,461, carrefour D2 / D45A), vers le tiers et les deux tiers.
6. **Saison** : automne, d'après la vidéo de course (14/11/2026 : feuillus qui jaunissent, herbe verte). Valeur du Grand Caunet.
7. **Options** : personnages oui, officiels oui, parc d'assistance non (défauts du skill) ; météo Alsace et 30 °C de référence (défauts du skill, mode ajout : lieu du Grand Caunet).
8. **Logo** : aucun logo graphique dans le roadbook (images en tuiles) ; la plaque officielle du Sainte-Baume Rallye du Grand Caunet sert (mode ajout).
9. **Pas de vidéo de reconnaissance** : le décor fixe (murs, parois, glissières, poteaux) est relevé sur la vidéo de course, le LiDAR et Street View ; confiance au plus « moyenne » pour les objets vus seulement en course.
10. **Ligne de départ provisoire** au PK officiel (décalage 0), en attendant le relevé de la vidéo de course.
11. **Créateur de projet corrigé** (essai du skill) : `PK_MAX` de `07_chaussee_precise.py` restait à 7460 (Grand Caunet) ; règle ajoutée à `creer_speciale.py` (point stop + 197 m, et longueur officielle des rapports de 02 et 07). Le gabarit du Grand Caunet reste identique (« scripts identiques à la source : oui »). Les deux scripts corrigés ont été recopiés depuis une création neuve.
12. **Fin de l'axe au point stop** : aucun point imprimé au-delà du stop (PK 17,179) ; l'axe s'arrête au stop au lieu de le dépasser de 60 m.
13. **Poste 2 (PK 2 510-2 600)** : bords numérisés (axe lissé de degré 3, ±3,6 m) dans `chaussee_corrections.json` ; le calcul automatique suivait une aire de gravier et un affleurement rocheux, et 07b refusait un faux virage au PK 2 551.
14. **MNT LiDAR retouché** aux PK 4 148-4 160 et 7 372-7 390 (rectangles Lambert-93 dans `data/reference/mnt_retouches.json`) : cellules à plus de 8 cm de la médiane 5×5 remplacées par celle-ci (trous ponctuels du relevé : 2,3 g d'à-coup au PK 7 380). Original : `data/raw/mnt_lidarhd_50cm.original.tif` ; bilan : `data/raw/mnt_retouches.json`. Résultat : 0,082 g en moyenne, 0,44 g au plus (Grand Caunet : 0,079 / 0,42).
15. **PK et lignes de la spéciale unique** (18/11/2026) :
   - Poste 9 au PK 12,915 de la carte (les cases impriment 12,615 : écart de 386 m au tracé).
   - Le compteur de l'organisateur mesure environ 0,8 % court (résidus de -37 m au poste 1 à +98 m à l'arrivée) ; les coordonnées imprimées sont, elles, précises (0,4 à 3,8 m de la route, sauf le départ à 55 m et les postes 8 et 11 à 10-11 m). L'écart-type des résidus (49 m) dépasse le seuil de 15 m du skill pour cette raison, pas pour un mauvais accrochage : la route suivie est la bonne (D2 jusqu'au PK 11 534, puis D45A).
   - Départ : calage local sur les postes 1 à 3 (-33 m). Arrivée : à ses coordonnées imprimées. Longueur réelle entre les lignes : 16 933 m ; le menu affiche 16,802 km (officiel).
   - Repères vidéo et zone du poste 2 relevés dans le repère de l'ancien projet : PK + 7,6 m.
16. **Contrôle de l'hôte (18/11/2026)** : `acr-ref stage-fit --max-length 20000` sur notre export : statut « ok », sans alerte ; monde élargi de 21,6 km² (Grand Caunet : 14,0 ; alerte au-delà de 45), hauteur du monde 775 m (Grand Caunet : 380 ; alerte au-delà de 1 200), 2 431 portes, longueur 16 973 m. La spéciale d'un seul tenant tient dans la boîte élargie de Hafren South.
17. **Relevés vidéo (19/11/2026)** : vidéo de course calée sur 36 repères (départ, épingles, postes, carrefour D45A, arrivée, stop) ; trois tronçons relevés (161, 90, 168 observations). Les PK des planches dérivent jusqu'à +105 / -70 m entre les PK 12 700 et 14 100 (aucun repère sûr) : corrigés au report par interpolation sur les ponts BD TOPO reconnus. Objets du côté droit : PK de fin +10 m (pare-brise étroit). Confiance au plus « moyenne » pour le décor fixe vu seulement en course.
18. **Troncs d'arbres dans la physique** : sixième oubli du créateur corrigé (format d'`arbres.csv` fixé par son nom, et non plus par sa taille) ; 2 694 troncs à moins de 6 m du bord exportés.
19. **Marquage de la D45A** (19/11/2026) : aucune ligne axiale du carrefour (PK 11 601) à la fin, d'après Street View ; rives d'après le relevé vidéo et Street View.
20. **Carrefour D2 / D45A** : surface revêtue du carrefour, fermeture le long du bord droit (rubalise par défaut) et D2 vers Plan d'Aups prolongée de 140 m en enrobé (6,5 m), fermée. L'accès au parking du col est une piste de gravier : pas de prolongement.
21. **Fluidité** : 955 258 objets de décor (Grand Caunet : 581 994), soit 56 000 au km contre 87 000 ; parois rocheuses : 89 parois, 8,5 km, 7,5 millions de triangles. Point à surveiller à l'essai.
22. **Personnages** (19/11/2026) : la v1 a échoué à la route physique (liste des places du public vidée au report, `stage.json` sans `characters`). Les 10 personnages du jeu sont placés d'après la vidéo : officiel du départ (PK 1), 2 spectateurs après la première épingle (PK 400), 2 commissaires au poste 1 (PK 1 215), 2 spectateurs au parking du col (PK 8 002), 1 commissaire au poste 8 du carrefour (PK 11 560), 2 spectateurs à l'arrivée (PK 16 920). Contrôle ajouté à `creer_speciale.py --controle`.
23. **Construction v2** : étapes 2 et 3 de `7_tout_refaire.ps1` à l'identique (`journal/build_v2.ps1`), sans refaire la chaîne de données de la v1 (inchangée, export refait avec les personnages).
24. **v2 non installée** : alerte du constructeur « paquet découpé avec un autre placement » (écart 18,7 m) : première route physique de la spéciale, le placement relevé a bougé. v3 = étape 16 refaite avec le nouveau placement, puis décor ; la route physique de la v2 est gardée.
25. **Comparaison physique** (19/11/2026) : matière PM_SurfaceTarmacSmooth, humidité de base 0, ligne idéale calculée, stage-verify sans FAIL. Ligne idéale plus écartée de l'axe (médiane 0,62 m) et gomme plus forte (SkidIntensity médiane 0,75) qu'au Grand Caunet (0,4 / 0,24) : la règle dépend du rayon, et cette spéciale a beaucoup plus de virages serrés et d'épingles. Gardé tel quel.
26. **Revue de finition v3** (19/11/2026, 85 paires aperçu / Street View tous les 200 m) : 1 écart de gravité 3, 23 de gravité 2, 10 de gravité 1.
   - Écartés sans correction (5) : marquage « sans axiale » aux PK 4 800-5 600, 6 600-7 000, 10 800-11 000 (la vidéo de course 2026 montre l'axiale ; les photos 2025 précèdent un repeint) ; virage du PK 5 200 (l'orthophoto confirme le tracé, la photo était prise dans l'épingle).
   - Corrigés pour la v4 : parapets (hauteurs ramenées vers 0,6 m, raccords fusionnés, bornes), mur en trop du PK 5 000 (gravité 3), glissière en trop du PK 4 200, mur de soutènement du PK 6 200 et parapet du PK 1 800 ajoutés, parois des PK 2 200, 4 400, 5 600, 8 000.
27. **Murs de soutènement BD TOPO écartés** (19/11/2026) : la revue v3 trouvait des murs de 1,3 m au ras de la rive droite aux PK 14 000, 15 000 et 15 200 ; ce sont les trois murs BD TOPO que 11 pose d'office. Nouvelle règle du créateur : liste `murs_bdtopo_ignores` de `ouvrages_parapets.json`, lue par `murs()`. Les trois murs y sont ; les parapets bas de pierre relevés (0,6 m) restent.
28. **v4 : décor arrêté par manque de mémoire** (19/11/2026). La donnée, la route physique (0 FAIL) et le placement (décalage 0,0 cm) de la v4 sont bons, mais l'éditeur Unreal s'est arrêté (code 3, « Ran out of memory », fichier d'échange insuffisant). La cause : le disque C: est plein (4 Go libres), surtout à cause du cache partagé d'Unreal (`%LOCALAPPDATA%\UnrealEngine\Common\Zen`, 64 Go), qui grossit à chaque cuisson. Le fichier d'échange (5 Go, géré par Windows) n'a pas pu grandir. Ce cache est hors des dossiers de la spéciale : je n'y touche pas. La chaîne du décor seule est relancée une fois (`journal/build_v4b.sortie.log`). Si elle échoue de même : BLOQUE, et c'est au directeur de libérer de la place sur C: (le cache Zen se vide sans risque, Unreal le refait).
29. **BLOQUE** (19/11/2026 11:12) : la relance du décor (`build_v4b`) s'arrête de la même façon (manque de mémoire, C: à 3,9 Go libres). La règle du skill impose l'arrêt après deux fois la même erreur. La v3 ne peut pas être installée à la place : la v4 a refait la route physique avec les nouveaux parapets et murs, et le décor de la v3 ne lui correspond plus. La tâche planifiée est désactivée.
30. **Cache Zen vidé à la demande du directeur** (19/11/2026, « Vide le cache zen ») : 65,6 Go supprimés dans `Zen\Data` (le dossier `Install` est gardé) ; C: passe à 69,5 Go libres. Le décor v4 est relancé seul (`journal/build_v4c.sortie.log`).
31. **Installation** (19/11/2026 13:13) : `sainte_baume_v1`, avec la route physique de la v4 et le décor de la v4c. La table commune a été refaite avec SainteBaume. Le Grand Caunet reste installé (vérifié dans `Paks\~mods`).

## 20/11/2026 — cycle 2 (essai en jeu du directeur)

32. **Essai du directeur** : vidéo `Z:\Projet_sainte_baume\Assetto Corsa Rally 2026.11.20 - 01.30.35.01.mp4` (12 min 46). Le jeu est fluide. À retravailler : les parois rocheuses du bord de route (« plus de polygones ? ») et le relief lointain. Question : la végétation lointaine est-elle fidèle ?
   - La vidéo est calée sur la barre de progression (`19b_calage_barre.py --a 0 --b 16933`, PK 0 à 16 933).
   - Planches triples tous les 100 m : essai, course, Street View avant et côté (`scripts/outils/planches_triples.py`, `figures/compare_essai1`, 173 planches).
   - Trois agents ont fait le relevé : 309 constats dans `data/reference/releve_essai_20261120_v1/constats_partie_1..3.json`.
33. **Diagnostic des parois.** Le défaut ne vient pas d'un manque de polygones : les parois sont déjà découpées tous les 12,5 cm. Il vient de quatre choses.
   - (a) La roche s'arrêtait à la hauteur relevée sur la vidéo (1 à 5 m). Le LiDAR voit pourtant 8,7 km de fronts raides de 2,5 à 36 m (`scripts/outils/talus_raides.py`), dont 2,6 km sans aucune paroi.
   - (b) Au-dessus, on voyait le terrain lisse (maillage de 1 m), couvert de cailloux plaqués d'en haut, donc étirés, sur toute pente de plus de 30° : c'est le « plan gris lisse ».
   - (c) Les pentes raides couvertes de garrigue étaient rendues de la même façon.
   - (d) Pour la teinte gris foncé et les strates absentes, rien n'est changé dans ce cycle (matière du jeu).
34. **Corrections des parois (v5).**
   - **Masque de roche nue** à 50 cm (`scripts/outils/roche_nue.py`) : pente LiDAR de 32 à 42°, NDVI de l'ortho IRC sous 0,06 à 0,16, et pas d'arbre de plus de 2,5 à 4 m. Le seuil de hauteur de végétation est haut, car sur un front raide MNS − MNT est faussé : au PK 1 700, le LiDAR y voit 1 à 3 m de « végétation » qui n'existe pas.
   - **Parois** (`16_paquet_unreal.py`, `ROCHE_MASQUE`) :
     - au-dessus de la hauteur relevée, la roche monte tant que le masque la voit nue, jusqu'à 30 m ;
     - la portée en travers passe de 10 à 30 m ;
     - les bancs s'épaississent jusqu'à 2,2 fois au-dessus de 4 m.
   - **40 parois ajoutées** (1 787 m), là où un talus raide n'avait pas de paroi relevée et où le masque voit de la roche nue (`scripts/outils/parois_auto.py`, source `auto_lidar_cycle2`). Leur hauteur relevée est minimale : c'est le masque qui décide où la roche se montre. La sauvegarde d'avant est dans `data/reference/parois_rocheuses.avant_cycle2.json`.
   - **Sol des pentes raides** (`15b_sols_du_jeu.py`) : cailloux seulement là où le masque voit de la roche nue ; ailleurs terre, herbe sèche et litière.
35. **Diagnostic du relief lointain.**
   - **Hauteur** : sa géométrie est juste. Rendu hors jeu au champ de Street View (90°, `23_apercu_lointain.py --champ 90`), il a la même taille et la même forme que les images Street View (PK 4 000 et 14 100). Il paraît « trop haut » en jeu parce que la caméra du jeu est plus étroite (environ 62°) que Street View (90°) et que la GoPro de la course est très grand angle.
   - **Aspect** : « aiguilles, canyons, brun et nu » vient de ce que toute face de plus de 48° à moins de 2 km recevait la roche du jeu, même boisée.
   - **Correction** : une face raide n'est plus de la roche que si la photo d'origine est claire, de clarté au moins 0,48, c'est-à-dire du calcaire nu (`FALAISE_ROCHE["clair_min"]`).
36. **Végétation lointaine : pas fidèle (verdict des trois relevés).**
   - **Constat** : versants beiges et désertiques, arbustes isolés « à pois » sur un sol ocre, là où la réalité montre une garrigue continue.
   - **Cause** : la photo aérienne plaquée montre le sol blanc entre les touffes. Sur le calcaire de la Sainte-Baume, la garrigue vue du ciel est claire (clarté 0,40 à 0,55), et le traitement « vu de la route » la comptait comme du sol nu.
   - **Correction** : est de la végétation tout pixel jusqu'à 0,58 de clarté (0,50 au Grand Caunet), avec un couvert compté dès 8 % (12 %).
   - **Buissons des versants** : jusqu'à 450 m au lieu de 380, tous les 3,4 m au lieu de 3,6, dès 0,4 m de hauteur LiDAR.
   - Les arbres 3D restent jusqu'à 650 m. Au-delà, la végétation reste une image plaquée : c'est la limite du procédé.
37. **Non traité dans ce cycle**, noté pour le suivant :
   - parapets trop sombres et un peu hauts (le réel : blancs, environ 50 cm) ;
   - filet anti-éboulement du PK 16 600-16 800 ;
   - bornes blanches (PK 13 000, 13 600) et glissière bois (PK 14 300) ;
   - quelques murets en trop ou manquants (relevés 1 à 3) ;
   - feuillus orangés de novembre.
38. **Installation de la v2** (20/11/2026, 5 h 17) : `sainte_baume_v2`, construite par la v5 (151 min, sans relance). La table commune est refaite ; le Grand Caunet reste installé.

## 20/11/2026 — cycle 3 (captures du directeur, 17 h 26-17 h 32)

39. **Retour du directeur sur la v2** : il n'est pas satisfait des reliefs lointains ; les parois rocheuses sont encore insuffisantes et trop grossières. Huit captures sont dans `C:\Users\Clement\Videos\NVIDIA\Assetto Corsa Rally\` (PK 3,4 à 9,9).
40. **Diagnostic.**
   - (a) **Grandes falaises lointaines** : photo étirée en traînées verticales, avec de la roche seulement en « dents » sur la crête. C'est une régression du cycle 2 : une falaise exposée au nord est sombre sur la photo (ombre), et le critère de clarté (`clair_min`) l'a prise pour un bois.
   - (b) **Talus et versants du couloir grossiers** : le terrain a 2 à 4 m de maille au-delà de 15 m de la route, et la matière de sol du jeu est projetée d'en haut, donc étirée sur les pentes.
   - (c) **Pentes boisées devenues beige sable**, à cause de la « terre » ajoutée au cycle 2.
41. **Corrections (v6).**
   - **Terrain du couloir** (`08_modele_3d.py`) : 1 m jusqu'à 15 m, 1,5 m jusqu'à 60 m, puis 2 m (Grand Caunet : 1, 2, puis 4 m).
   - **Roche des talus** (`16_paquet_unreal.py`, `TALUS_ROCHE`, `roche_des_talus`) : les faces du terrain de plus de 40°, nues selon le masque et à plus de 6 m de l'axe, quittent le terrain. Elles deviennent une roche fine :
     - redécoupage en 16, soit des facettes de 0,3 à 0,5 m ;
     - altitude relue sur le LiDAR à 50 cm ;
     - bancs, joints et blocs en relief, vers l'aval ;
     - texture dépliée sur la face ;
     - bord de la sélection inchangé, donc ni fente ni marche.
   - **Relief lointain** (`13_paysage_lointain.py`) : LiDAR à 2 m étendu de 2,2 à 4,5 km. Pas de 4 m jusqu'à 400 m, 8 m jusqu'à 2 km, 16 m jusqu'à 4,5 km, puis 48, 96 et 192 m (pas multiples). Les anciens fichiers à 2 m sont gardés en `*.avant_cycle3.tif`.
   - **Falaises lointaines** (`FALAISE_ROCHE`) :
     - portée de 4,5 km (2 km auparavant) ;
     - une face raide est de la roche sauf si elle est boisée, c'est-à-dire si sa hauteur de végétation LiDAR à 2 m dépasse 3 m + 2 m × tan(pente), ou si sa photo est nettement verte et sombre ;
     - le critère de clarté du cycle 2 est abandonné.
   - **Pentes végétalisées** (`15b`) : terre de 0,22 à 0,05 ; litière 0,28, herbe sèche 0,18, herbe verte 0,13.
42. **Installation de la v3** (20/11/2026, 21 h 19) : `sainte_baume_v3`, construite par la v6 (188 min, sans relance). Roche des talus : 46 090 faces, 737 440 triangles. Falaises : 501 508 faces en roche, 87 106 boisées laissées à la photo. Relief lointain : 4,85 millions de triangles.

## 22/11/2026 — cycle 4 (essai de la v3, 19 captures du directeur, photos du massif)

43. **Retour du directeur sur la v3.**
   - Les parois sont mieux, mais manquent encore de qualité et de détail. Par endroits elles semblent creuses, avec des artefacts.
   - Certains parapets sont séparés de la route par un fossé.
   - Sur les reliefs, la végétation n'est pas réaliste : des collines nues, et des bois à limite nette et géométrique.
   - Les captures (`C:\Users\Clement\Videos\NVIDIA\Assetto Corsa Rally\`, 22/11, 20 h 06-20 h 16, PK 0,1 à 8,7) ne sont pas exhaustives : il faut corriger par la cause, sur toute la spéciale.
   - Le directeur a fourni quatre photos du massif (`data/reference/photos_directeur_20261122/`) et demandé une recherche de photos, d'où `STRATEGIE_RENDU.md`.
   - Les cycles 4 et 5 de cette stratégie sont fusionnés : « la fluidité n'est pas un problème ».
44. **Tâche planifiée de reprise non recréée.**
   - Elle n'existe plus (aucune tâche listée).
   - Lors des cycles précédents, les reprises horaires se sont arrêtées sur des demandes d'autorisation : environ 25 sessions interrompues, sans travail utile.
   - Le cycle se fait dans la session du directeur. Si la limite des 5 heures tombe pendant une construction, la construction continue seule en arrière-plan, et la session suivante reprend à partir de ce fichier.
45. **Diagnostic de la v3 (par la cause, sur toute la spéciale).**
   - (a) **Trous blancs dans la roche des talus** : `roche_des_talus` orientait chaque petit triangle vers le haut. Les facettes en surplomb étaient retournées, donc invisibles en jeu, et l'on voyait le ciel au travers.
   - (b) **Traînées et stries** : sur les parois du bord de route, la texture était dépliée le long de la route, et les côtés des blocs, face au pilote, étaient étirés de 3 à 6 fois. Sur la roche des talus, l'axe de projection était choisi sommet par sommet et se mélangeait dans un même triangle.
   - (c) **Roche « creuse »** : les triangles des parois étaient retournés un à un vers la route, ce qui cassait l'orientation de la grille ; la moitié des côtés de blocs devenaient invisibles.
   - (d) **Fossé devant les parapets** : 23 reculs de 0,5 à 1,5 m avaient été relevés sur la vidéo de course, et le terrain suivait la pente naturelle entre la route et le mur. Street View (PK 2 259 et 7 809) montre le mur au ras de l'enrobé.
   - (e) **Collines nues, pelouses** : la garrigue, vigoureuse en infrarouge, était traduite en « herbe haute » vert gazon (`15b`).
   - (f) **Bois à limites nettes** : la canopée lointaine était un aplat à 70 %, sur un seuil de couvert étroit ; les arbres 3D étaient coupés net (seuil de 3 m de végétation, fin à 650-880 m).
   - (g) **Crêtes de lapiaz repeintes en gris-vert**, à 75 %.
   - (h) **Ni automne ni voile atmosphérique.**
46. **Corrections (construction v7, version installée prévue `sainte_baume_v4`).**
   - **Roche** :
     - orientation héritée du triangle d'origine (talus) ;
     - un seul sens pour toute la grille d'une paroi ;
     - texture projetée face par face sur huit directions verticales, ou vue de dessus pour les faces peu pentues (`uv_par_face`) ;
     - facettes des talus en 6 × 6 au lieu de 4 × 4.
   - **Teinte de la roche** (`MI_GC_Roche`) : clarté 2,55, saturation 0,32, teinte (1 ; 0,975 ; 0,93). Falaises lointaines : strates retirées, cannelures et coulures verticales, couleur (214, 212, 205).
   - **Parapets** :
     - reculs ramenés à 0,3 m au plus (valeurs relevées gardées dans `releve_avant_cycle4`) ;
     - terrain posé à 3 cm sous le bord de chaussée jusqu'à 0,9 m derrière le recul (`08_modele_3d.py`, `accotements_de_parapets`) ;
     - pierre plus claire (`MI_GC_Pierre` : 2,5 ; 0,5 ; teinte (1 ; 0,96 ; 0,88)).
   - **Sol du couloir** (`15b`) : la garrigue passe à l'herbe sèche, au cailloutis et à la litière ; l'herbe verte rase reste à l'accotement et en petite part.
   - **Relief lointain** (`vue_rasante`) :
     - 55 % de photo dans la canopée ;
     - rampe de couvert de 5 à 45 %, avec un bruit de lisière à 25 et 90 m ;
     - calcaire clair gardé et ramené au gris calcaire (190, 188, 181) à 55 %, au lieu de la garrigue à 75 %.
   - **Automne** (`AUTOMNE`, `PartsAutomne`, `automne_image`) : part de feuillus caducs par type de peuplement de la BD Forêt (0,04 à 0,85, 0,12 hors emprise).
     - Arbres des versants : érable d'automne du jeu.
     - Images lointaines : houppiers roux, orange et jaunes.
   - **Végétation 3D des versants** :
     - présence progressive selon la hauteur de végétation (1,5 à 4,5 m) ;
     - arbres jusqu'à 900 m, frange jusqu'à 1 250 m, visibles jusqu'à 1,4-1,85 km ;
     - buissons jusqu'à 750 m, tous les 3,0 m.
   - **Voile atmosphérique** (`VOILE`) : peint dans les images lointaines au-delà de 3,5 km, jusqu'à 62 % vers un bleu-gris (168, 182, 198).
   - **Contrôle** : `scripts/outils/controle_roche.py`.
47. **Cache Zen vidé** à la demande du directeur (22/11/2026) : 15,4 Go dans `Zen\Data` (`Install` gardé). Il reste 67,5 Go libres sur C:.
48. **Arbres 3D jusqu'à 4,3 km, frange jusqu'à 4,5 km** (question du directeur : « pourquoi seulement jusqu'à 900 m ? »).
   - La limite de 650 à 900 m n'avait pas de raison de données : elle venait de la prudence sur la fluidité, héritée du Grand Caunet.
   - La hauteur de végétation à 5 m couvre 4,6 km autour de la route, et un arbre de 12 m fait encore environ 6 pixels de haut à 4,5 km.
   - **Bandes** : 9 m de pas jusqu'à 1,25 km, puis 10,5, 12 et 14 m ; présence progressive selon la hauteur de végétation. Environ 330 000 arbres de plus. Visibles jusqu'à 4,8-5,4 km.
   - **Buissons** jusqu'à 1 km, tous les 3,2 m.
   - **Surface lointaine** : elle reste au niveau du sol jusqu'à 4,3 km (`13_paysage_lointain.py`, `CANOPEE` : 4 300-4 500 m au lieu de 450-650 m), pour que les arbres ne soient pas posés sur la nappe de cimes. Au-delà, l'image seule.
   - **Tirage** : la lecture point par point des rasters (`src.sample`) est remplacée par une indexation du raster lu une fois.
49. **Relecture du niveau impossible au-delà d'environ 1,1 million d'instances** (23/11/2026, construction v7).
   - `acr-ref export-many` échoue sur le niveau (`OutOfMemoryException` : le JSON dépasse la limite de 1 Go d'une chaîne .NET), et `export-info` refuse le paquet hérité de 230 Mo.
   - `acr-ref` est dans `acr-extrastages`, que je ne touche pas.
   - J'ai donc modifié notre `relire_decor.py` : si le niveau ne s'exporte pas, il le signale (`niveau.non_relu`), saute les contrôles qui en dépendent et finit par « RELECTURE CONFORME HORS NIVEAU ».
   - Les nombres posés sont pris dans le rapport de l'éditeur (1 757 534 instances et 1 025 acteurs, comme le manifeste ; 0 alerte).
   - v4 installée sur cette base ; dit dans le rapport.
   - **Si un jour il faut relire le niveau** : soit un export par composant dans `acr-ref` (à demander), soit découper la végétation lointaine en plusieurs niveaux.
50. **`installer_auto.ps1` en mode ajout** : passer `-GrandCaunet <chemin de acr-grand-caunet>`. Sa valeur par défaut, relative au dossier du skill, n'existe pas sur ce PC.
51. **Cycle 5 : diagnostic de l'essai de la v4** (captures du 23/11/2026, `Z:\Projet_sainte_baume\test`, comparées aux vues Street View du directeur et aux nouvelles vues dans les 4 directions tous les 100 m).
   - **Versants « tachetés »** :
     - l'automne peignait des points orange sur la moitié du massif (mosaïque des images lointaines) ;
     - en jeu, la végétation lointaine sortait gris-bleu (médiane 95, 97, 77), contre un vert-jaune franc sur Street View (103, 112, 69) ;
     - les arbres 3D lointains, presque noirs (30, 31, 19), y faisaient des pois réguliers.
   - **Triangles gris semés sur les versants** : la roche était choisie face par face. Une face raide isolée devenait une plaque triangulaire de roche, sur le terrain du couloir (roche des talus) comme sur le relief lointain (falaises).
   - **Roche « en feuilles », creuse** (PK 1,3) : derrière chaque arête de banc, le replat redescendait jusqu'au terrain. Chaque arête était une lame mince devant un creux noir. Les décrochements et les joints creusaient en plus des fentes d'ombre.
   - **Teinte** : roche beige-ocre au soleil, contre un calcaire presque blanc sur Street View (PK 1,3, à gauche).
52. **Cycle 5 : corrections.**
   - **Automne retiré** (`AUTOMNE["actif"]` à False) : ni points orange dans les images, ni érables jaunes.
   - **Images lointaines** : pinède (64, 86, 38) au lieu de (62, 82, 52) ; correction de teinte de la végétation (0,94 ; 1,04 ; 0,78) ; voile atmosphérique dès 4,5 km, au plus 45 %, moins bleu.
   - **Arbres 3D** :
     - au-delà de 1,25 km, seulement dans les vrais bois (rampe de hauteur de végétation de 4 à 8 m), la garrigue y étant rendue par l'image ;
     - 45 % de pins au lieu de 65 %.
   - **Roche** :
     - choix par plaques d'un seul tenant (`grandes_plaques`), d'au moins 30 m² sur les talus et 400 m² pour les falaises lointaines, sans face qui ait moins de 2 voisines ;
     - le dessus des bancs reste au niveau de l'arête jusqu'au talus, et le pied du banc suivant ne replonge pas ;
     - décrochements, joints et cassures réduits.
   - **Matière** : `MI_GC_Roche` saturation 0,22, teinte (0,99 ; 0,975 ; 0,95), à mi-chemin entre la v4 (beige) et l'essai du 14/11 (gris bleuté à l'ombre).
   - **Street View** : 4 directions tous les 100 m (`releve_streetview.py --pk`) ; il n'y avait jusque-là qu'une vue vers l'avant tous les 100 m.

53. **Cycle 5 : tapis de garrigue** (annotation du directeur : « des buissons ponctuels avec une photo collée sur le sol », alors que la garrigue fait un tapis végétal épais).
   - Les buissons partent dès 12 m de l'axe, et non plus à 135 m.
   - Pas de 1,7 m jusqu'à 500 m, puis de 2,6 m jusqu'à 1 km (3,2 m partout en v4).
   - Hauteur au moins 0,9 à 1,5 m, partout où le LiDAR voit de 0,25 à 3,5 m de végétation.
   - Sont écartés le bâti et les murs (2 068 places), la roche nue (74 342 places) et les pentes de plus de 40°.
   - Résultat : 2 422 570 buissons, contre 638 000 en v4, et 324 827 arbres. Le total passe à 3 421 484 instances (1 757 534 en v4). La fluidité n'est pas une contrainte (DECISIONS 48).
54. **Cycle 5 : jonction route-parapet** (annotation : « bug de terrain entre route et parapet »).
   - Le trou de la route dans le terrain s'étend à 0,5 m du bord. Entre ce trou et les premiers points de grille, le maillage tirait de longs triangles en dents de scie, qui remontaient devant le pied du mur (PK 0,1-0,2 à gauche par exemple).
   - Ajout de points plats le long de chaque parapet, à 3 cm sous le bord de chaussée : à 0,15 m du bord et à 0,55 m derrière le mur (`PARAPET_POINTS_M`, `08_modele_3d.py`).
   - Construction v8 : 8 637 et 9 079 points ajoutés (deux passes du terrain).
55. **Constructions en priorité haute** (demande du directeur : « utiliser le max de ressource »). Windows ne transmet pas la classe de priorité aux processus enfants. Un surveillant relève donc tout l'arbre de la construction en « High » toutes les 30 s. Construction v8 : 171 min, contre 181 min pour la v7, avec deux fois plus d'instances.
56. **v5 installée** (23/11/2026, 23 h 37 ; construction v8). Route physique sans FAIL, décalage 0,0 cm, 0 alerte, 3 421 484 instances et 958 acteurs comme le manifeste, relecture conforme hors niveau (DECISIONS 49).

57. **Cycle 6 : diagnostic de l'essai de la v5** (9 captures du 23/11/2026, 23 h 49-23 h 55, `Z:\Projet_sainte_baume\test2`, PK 5,6-5,8 et vues de photo du relief ; comparées à Street View PK 5 500-5 800 dans les 4 directions).
   - **Végétation manquante sur les reliefs** :
     - au-delà de 1 km, la garrigue n'était que l'image lointaine (37 km² entre 1 et 4,3 km), en vert « pelouse » ;
     - les bois n'avaient qu'un arbre tous les 10,5 à 14 m ;
     - aucune végétation sur les pentes de plus de 40°, même boisées.
   - **Garrigue ponctuelle, pois noirs** :
     - les buissons du tapis (GroundCover/Willow) faisaient 1,3 m de large tous les 1,7 m ;
     - ce sont des panneaux (matériau `Billboard_2K_Mat`, 58 triangles) rendus presque noirs en jeu, à côté d'arbustes Boxthorn bien éclairés (zoom de la capture 23.50.00) ;
     - ils disparaissaient à 1,25 km de la caméra.
   - **Raccords de couleur** : l'image lointaine basculait, sur un seuil de couvert, entre la photo du sol clair de la garrigue et le vert de pinède, d'où des plaques grises et vertes à bord net.
   - **Coulures blanches** sur une grande pente boisée (23.50.32) : la teinte calcaire des falaises était posée sur des faces raides boisées restées dans l'image.
   - **Contours de falaise en dents de scie** : la grille du relief lointain est de 8 à 16 m.
   - **Parois du bord de route en escalier** : chaque banc était un front quasi vertical (2 à 9 cm de recul) surmonté d'un replat. Street View (PK 5 700 gauche) montre un talus de calcaire crème en lits fins, incliné de 60 à 75°.
   - **Parapets du départ**, d'après l'aperçu hors jeu (`21_apercu_conducteur.py`, PK 15 à 500) :
     - pointes sombres du terrain au pied du mur de pierre du PK 262-322, avec des points plats posés tous les 1 m seulement ;
     - le mur de béton du départ (PK -69 à +33) et les murs d'entrée de pont, rangés dans « ouvrages », n'étaient pas lus par l'aplanissement.
58. **Cycle 6 : tapis végétal 3D jusqu'à 4,5 km** (`TAPIS`, `tapis_vegetal`, `table_tapis`).
   - **Maillages** : arbustes Boxthorn01/02 près de la route, Boxthorn03 (large) au-delà de 1 km, aplatis en touffes (échelles horizontale et verticale distinctes : colonne `echelle_z`, lue par `construire_niveau.py`).
     - Le feuillage est éclairé comme celui des arbres. Les LOD 2 et 3 ne font que 8 et 10 triangles (relevé `acr-ref export`) : le coût de loin est faible.
   - **Pas** : 1,6 m jusqu'à 150 m, puis 1,8 / 2,2 / 2,9 / 3,8 / 4,8 m jusqu'à 4,5 km. Largeur de 1,25 à 1,55 fois le pas : les touffes se touchent.
   - **Végétation reconnue** : la plus haute des hauteurs de végétation LiDAR à 5 m et à 2 m.
     - Sous les bois : un sous-étage à une place sur deux.
     - Sur le « nu » du relevé (moins de 0,25 m) : touffes basses clairsemées (30 %), sauf sur la roche nue du couloir.
     - Pentes de plus de 40° : seulement si le MNH à 2 m dépasse le seuil des falaises boisées (3 m + 2 m x tan(pente)).
   - **Posé et affiché** : posé sur les maillages du terrain, visible jusqu'à 6 km, sans ombre portée. Une table par maillage et par tuile de 2 km, posée dans l'éditeur dès sa lecture (`poser_aussitot`).
   - **Volume** : 9,2 millions de touffes. L'ancienne garrigue Willow est retirée. Les buissons relevés du couloir prennent aussi un Boxthorn aplati.
59. **Cycle 6 : bois fermés.** Pas de 6,5 à 9,5 m au-delà de 650 m (10,5 à 14 avant), soit 515 000 arbres. Arbres gardés sur les pentes raides boisées, visibles jusqu'à 6 km.
60. **Cycle 6 : sol sous la végétation** (`SOUS_VEG`, `sol_sous_vegetation`).
   - **Images lointaines** :
     - partout où le LiDAR voit de la végétation, une seule teinte de sous-bois olive sombre (68, 74, 45), bruitée à 6, 24 et 90 m, avec 30 % du détail de la photo ;
     - fondue de 4,3 à 4,6 km dans la canopée de l'image (pinède ramenée à 64, 76, 42).
   - **Couloir** : la carte de couleur du terrain du jeu vire au même sous-bois au-delà de 12 à 22 m de la route.
   - **Pentes raides boisées** : plus de teinte calcaire.
61. **Cycle 6 : relief lointain plus fin** (`13_paysage_lointain.py`). Pas de 4 m jusqu'à 2 km et de 8 m jusqu'à 4,5 km (4, 8 puis 16 m avant), et points ajoutés sur les versants raides jusqu'à 2 m.
62. **Cycle 6 : parois du bord de route.**
   - **Géométrie** :
     - lits plus fins (« lite » 12 à 30 cm, « blocs » 35 à 70 cm) ;
     - front penché en arrière de 58 à 80° (recul = épaisseur / tan(angle)) ;
     - décrochements de 12 et 18 cm, blocs plus courts, pas de 15 cm.
   - **Matière** : `MI_GC_Roche`, saturation 0,34, teinte (1 ; 0,955 ; 0,875), pour un calcaire crème au lieu du gris bleuté.
63. **Cycle 6 : parapets.**
   - Les murs des « ouvrages » bornés par côté sont aplanis à leur pied comme les parapets.
   - Points plats tous les 25 cm le long du bord, sur 5 rangs : bord + 0,15 m, mi-recul, pied du mur + 0,05, + 0,55 et + 0,85 m.
64. **Cycle 6 : parapet de départ sans décrochement** (`data/reference/ouvrages_parapets.json`). Le parapet gauche du PK 32,6-213 part du bord de route (décalage 0, puis 0,3 m à sa fin), dans le prolongement du mur du départ.
65. **Cycle 6 : installation de `sainte_baume_v6`** (24/11/2026, 4 h 42 ; construction v9, 215 min).
   - Contrôles : 0 FAIL, décalage 0,0 cm, 0 alerte, 10 387 438 instances et 969 acteurs (égaux au manifeste), relecture conforme hors niveau.
   - Paquet de 6,6 Go. Il reste 32 Go sur Z: après l'installation. Les versions anciennes de `dist` (v1 à v4, environ 18 Go) pourront être retirées si la place manque, mais seulement avec l'accord de l'utilisateur.
66. **Réglage d'adhérence du Grand Caunet** (25/11/2026, demande du directeur ; acr-grand-caunet `docs/24_comparaison_thierache.md` § 24.11).
   - `IDEALE["gomme"]` de `scripts/09_export_stage_ir.py` passe à (0,8 ; 0,65 ; 0,4 ; 0,25 ; 0,17 ; 0,2) : la gomme de Munster et de Hafren Sud, la convention du Grand Caunet depuis le 20/11 (son `docs/23` § 23.14). Avant : (1,0 ; 0,95 ; 0,85 ; 0,7 ; 0,55 ; 0,5), « route très roulée », reprise du skill. `IDEALE` est maintenant identique à celle du Grand Caunet.
   - Export régénéré : `collision.glb` et `objects_collision.glb` sont identiques à l'octet. Dans `stage.json`, seuls `ideal_line.skid_intensity` (0,17 à 0,69, médiane 0,33 ; avant 0,54 à 0,96, médiane 0,75) et sa médiane dans `bilan` changent. L'ancien export est gardé dans `Z:\acrxs\construction\sauvegarde_export_sb_avant_gomme_20261124`.
   - Route physique reconstruite avec les options de la v6. 0 FAIL, copie ALL PASS. Le conteneur ne diffère de celui de la v6 que par la cellule `22VG0QIP9ATUQI633K86KWPFP`, et dans cette cellule, seul `SkidIntensity` change (relu par CUE4Parse). Le décor de la v6 est inchangé.
   - Version `Z:\acrxs\unreal\dist\sainte_baume_v6_gomme_gc` (route neuve, décor de la v6 en lien dur, table commune Alsace du 25/11). Installée le 25/11 avec le Grand Caunet (`sol_jeu_gomme_munster`). Thiérache est mis de côté (sa table de menu et la nôtre s'excluent).
   - Les autres paramètres d'adhérence étaient déjà ceux du Grand Caunet : `PM_SurfaceTarmacSmooth`, humidité de base 0, couloir de 1,5 à 6 m, météo Alsace, 30 °C, Tarmac, TarmacSnow.
67. **Cycle 7 : diagnostic de l'essai de la v6** (25/11/2026 : « petit souci de fluidité », « lorsque je me rapproche de certaines végétations elles disparaissent » ; consigne : ne rien perdre en végétation).
   - **Plantes qui disparaissent** : les feuillages SpeedTree du jeu ont le static switch `CameraFadeEnable`. Le maître `M_SpeedTree` les efface entre 600 et 200 cm de la caméra.
     - C'est actif sur les pins d'Alep (sauf 07, 08, 12), les érables, les oliviers et les Boxthorn, mais pas sur les pins noirs, les cyprès ni les herbes : d'où « certaines » végétations.
     - Nos touffes, buissons et arbres posés au ras de la route s'effaçaient au passage de la voiture.
     - Relevé : `pc/etape2_unreal/outils/relever_vegetation_jeu.py` -> `releves/vegetation_du_jeu.json`.
   - **Factices trop courts** : les arbres SpeedTree ne sont pas centrés sur leur pied. Les factices centrés étaient trop courts de 0,5 à 2 m d'un côté (AleppoPine10 : 1,5 m sous le pied ; Olivetree02 : 1,9 m de large ; Blackmaple01 : 0,96 m). Un composant d'instances trie et élimine avec ces bornes : on risquait des disparitions au bord de l'écran et derrière les crêtes.
   - **Fluidité**, d'après la configuration du jeu (`DefaultEngine.ini` et `DefaultScalability.ini`, lus par acr-ref) :
     - le jeu n'a ni Nanite, ni Lumen, ni lancer de rayons, ni ombres virtuelles ;
     - en Ultra, `TreeModelQuality@2` double les distances des niveaux de détail des plantes (`foliage.LODDistanceScaleOverride=2`) ;
     - le tapis (une touffe tous les 1,6 m) gardait donc la pleine géométrie (3 200 triangles par touffe) jusqu'à environ 90 m, soit environ 9 000 touffes autour de la voiture ;
     - un seul composant d'instances couvrait 2 km de tapis, ou toute la spéciale pour les arbres des versants : l'élimination par composant (champ de vue, `r.DMOcclusion`) ne pouvait rien écarter ;
     - les 131 parois (12,6 M triangles) et les 96 falaises lointaines (1,8 M) n'avaient qu'un niveau de détail.
68. **Cycle 7 : corrections, sans retirer une seule plante** (décor reconstruit seul : `chaine_decor.ps1 -SansPaquet`, paquet de la v9 inchangé).
   - **Feuillages « _Proche »** : variantes de nos plantes, filles du feuillage du jeu (`/Game/Environments/SainteBaume/Foliage/Materials/MI_GC_<…>LeafMat_Proche`). Elles ne règlent que le fondu, de 80 à 30 cm de la caméra. Elles sont posées sur l'emplacement du feuillage du niveau de détail 0 de chaque composant.
     - Les feuillages de transition (niveau 1, au-delà de 25 m) gardent ceux du jeu.
     - Factices : `M_SpeedTree` (deux nombres du fondu) et les 24 feuillages du jeu utilisés.
   - **Vraies bornes et vrais emplacements** de matériau des maillages du jeu sur les factices. `creer_factices.py` prend les bornes avant les dimensions.
   - **Cases de composants** : un composant par groupe, par maillage et par case. La case est la plus petite de 500 m, 1 km, 2 km ou 4 km qui garde en moyenne 1 500 instances par composant (`construire_niveau.py`, `CASES_INSTANCES_CM`).
   - **Tapis** : `InstanceLODDistanceScale` 0,5 sur les composants `GC_Tapis`. L'imposteur du jeu prend le relais vers 45 m au lieu de 90 m. Les buissons du couloir et les arbres gardent les distances du jeu.
   - **Niveaux de détail fabriqués par le moteur** pour les parois, talus rocheux et falaises : 100 %, 50 %, 25 % et 10 % des triangles, aux tailles à l'écran 1 ; 0,30 ; 0,12 et 0,04. Une paroi de 100 m reste entière jusqu'à environ 240 m.
   - Vérifié dans l'éditeur (UE 5.6) avant la construction : `StaticMeshEditorSubsystem.set_lods`, `instance_lod_distance_scale`, et la variante de feuillage posée sur un emplacement.
69. **Cycle 7 : installation de `sainte_baume_v7`** (25/11/2026, 4 h 10 ; décor v10, 195 min).
   - Contrôles :
     - 0 alerte ;
     - 10 387 438 instances, autant que la v9, en 2 420 composants ;
     - 22 feuillages « _Proche », posés dans 145 groupes ;
     - 275 maillages avec niveaux de détail ;
     - relecture conforme hors niveau ;
     - les variantes cuites désignent le feuillage du jeu et ne portent que les deux nombres du fondu.
   - L'éditeur s'est fermé avec le code -1073741819 après l'écriture du niveau. Comme d'habitude, ce n'est pas un échec : le rapport et le niveau étaient écrits.
   - Paquet du décor de 8,3 Go (6,6 Go en v6), à cause des niveaux de détail des parois.
   - **Installation** : seul `zz_gc_saintebaume_P` a été remplacé dans `~mods`, par des liens durs vers `Z:\acrxs\unreal\dist\sainte_baume_v7`. Restent inchangés :
     - la route `zz_acrxs_saintebaume_P` (gomme du Grand Caunet, DECISIONS 66) ;
     - la table du menu du 25/11 à 0 h 33, qui contient l'essai « La Sainte Baume (Munster) » d'une autre session ;
     - le Grand Caunet.
   - La greffe Munster désigne le même paquet de décor : elle profite aussi des corrections.
   - Pas de `installer_auto.ps1` : il exige une route reconstruite après le début de la construction.
   - **Retour en arrière** : remettre dans `~mods`, jeu fermé, les trois fichiers `zz_gc_saintebaume_P.*` de `dist\sainte_baume_v6_gomme_gc`.
70. **Cycle 8 : végétation qui change en s'approchant** (essai de la v7, captures du 25/11/2026 à 20 h 17, de 21 à 5 km/h vers le mur du virage du départ).
   - **Ce que montrent les captures** : de loin, le versant paraît couvert d'un tapis vert continu ; en s'approchant, on voit des touffes basses et séparées sur du sol nu.
   - **Cause** : nos touffes étaient aplaties.
     - Le tapis était posé à 0,4-0,55 en largeur et 0,2-0,3 en hauteur (Boxthorn01 : 3,9 × 3,5 m ramenés à 2,2 × 1 m). Les buissons du couloir l'étaient aussi.
     - Le jeu les dessine aplaties en pleine géométrie. Mais son imposteur (`M_Impostor`, taille tirée d'`ObjectScale`) suppose une échelle uniforme, comme pour les plantes du studio : de loin, il les redessinait en buissons ronds et hauts.
     - Le cycle 7, en avançant l'imposteur de 90 à 45 m, a rendu ce passage plus visible.
   - **Correction : échelle uniforme** (`TAPIS["uniforme"]`), sans retirer de plantes.
     - Le maillage est choisi d'après la forme voulue (hauteur / largeur) : en dessous de 0,72, le Boxthorn03 du jeu, naturellement large et bas (8,2 × 4,2 m) ; au-dessus, le Boxthorn01 ou 02, ronds.
     - L'échelle unique couvre au moins la largeur et la hauteur voulues : une touffe de garrigue proche fait 2,2 × 1,1 m, sans déformation.
     - Les buissons du couloir passent aussi au Boxthorn03, à échelle uniforme.
   - Pour compenser le Boxthorn03, plus lourd (4 800 triangles de près), le relais de l'imposteur est réglé par groupe (`ECHELLE_LOD`) : 0,4 pour le tapis, 0,6 pour les buissons du couloir. L'imposteur a désormais la même forme que la touffe.
71. **Cycle 8 : installation de `sainte_baume_v8`** (26/11/2026, 0 h 45 ; paquet refait, décor v11, 257 min).
   - Contrôles :
     - 0 alerte ;
     - 10 387 438 instances, autant qu'avant, en 1 877 composants ;
     - tapis : 7 986 925 Boxthorn03, 718 605 Boxthorn01 et 480 536 Boxthorn02 ;
     - buissons du couloir : 185 553 Boxthorn03 ;
     - toutes les échelles sont uniformes (contrôle sur les tables) ;
     - relecture conforme hors niveau.
   - Installée comme la v7 : seul `zz_gc_saintebaume_P` change dans `~mods`, par liens durs vers `dist\sainte_baume_v8`.
   - Retour à la v7 : remettre les trois fichiers `zz_gc_saintebaume_P.*` de `dist\sainte_baume_v7`, jeu fermé.
72. **Micro-relief de la chaussée physique, calé sur Munster** (26/11/2026, « Oui, étends-le » du directeur ; acr-grand-caunet `docs/24_comparaison_thierache.md` § 24.15 et 24.16).
   - **Pourquoi** : les essais à pilote identique montrent le même pneu et le même retour de force qu'à Munster. La seule différence mesurée est une route de Munster plus bosselée. Au Grand Caunet, 3,3 mm de relief ont redonné cette texture sans changer la courbe du pneu.
   - **Chaîne** : `pc/scripts/4_construire.ps1 -Relief` (3,3 mm par défaut, 0 = lisse) appelle `pc/scripts/rugosite_chaussee.py` sur la copie de travail du dossier d'échange, juste après sa copie ; l'export reste lisse.
     - L'enrobé `TSD+` de collision.glb est découpé en 6 × 6 et reçoit un relief fixe : 80 ondes de 0,7 à 8 m, graine 1, nul à moins de 0,6 m des bords.
     - Un dossier qui porte déjà `rugosite.json` n'est pas retraité.
   - **Route construite** depuis l'export actuel (gomme de la décision 66), avec les options de la v6 :
     - 70 297 → 2 530 692 triangles d'enrobé, 3,04 mm d'écart type ;
     - 0 FAIL, copie ALL PASS ;
     - seuls le BakedData (458 Mo contre 408) et les deux cellules d'officiels changent.
   - **Installée le 26/11 à 19 h 54** : version `Z:\acrxs\unreal\dist\sainte_baume_v8_relief`, avec le décor de la v8 et la table commune en liens durs. Seul `zz_acrxs_saintebaume_P.*` change dans `~mods`.
   - **Mesure au pilote automatique** (`telemetrie\auto_sbr_1.csv`) : la texture de Munster est retrouvée.
     - Charge avant, part rapide p50 : 9,8 %, contre 9,1 % à Munster.
     - `gVibrations` : 0,348, contre 0,335.
     - Quand le pilote ne braque pas, part rapide au volant : 0,0057, contre 0,0052.
     - La courbe du pneu est inchangée.
     - Sur tout le passage, la part rapide au volant double, mais cela vient du braquage du pilote automatique, deux fois plus agité sur cette route.
     - À juger au volant ; si c'est trop agité, reconstruire avec `-Relief 2.5`.
   - **Retour à la route lisse** : remettre dans `~mods`, jeu fermé, les trois fichiers `zz_acrxs_saintebaume_P.*` de `dist\sainte_baume_v8`. Pour reconstruire lisse : `-Relief 0`.
73. **Construction incrémentale du décor** (26/11/2026, « Oui, fais-le » du directeur, après « pourquoi le temps de rendu est-il si long ? »).
   - **Mesure sur la v8** (journal de l'éditeur `acr-backup-2026.11.25-23.07.37.log`) : 4 h 17 en tout.
     - Paquet : 35 min. Éditeur : 3 h 10. Cuisson : 29 min.
     - Dans l'éditeur : les 131 parois 1 h 43 (construites deux fois chacune, plus les niveaux de détail ; la plus grosse demande 293 s par construction), le relief lointain 42 min, les falaises 16 min. Les 10,4 M instances ne prennent que 4 min 30.
     - Les maillages sont traités un par un, et l'éditeur se sert surtout d'un seul des 16 fils du i7-10700.
     - `chaine_decor.ps1` vidait les dossiers du décor et réimportait tout, même quand seules les tables de végétation changeaient (cycle 8).
   - **Désormais** (`construire_niveau.py --incremental`, défaut de `chaine_decor.ps1`), un maillage ou une texture du projet est gardé, sans import, sans reconstruction et sans enregistrement, si deux conditions sont réunies :
     - son fichier source a le même contenu (SHA-1) ;
     - ses réglages d'import ont la même signature (sans collision ni Nanite, niveaux de détail de `LODS_AUTO`, réglages de texture du manifeste).
   - Dans les autres cas, il est supprimé puis réimporté.
   - Les empreintes sont dans `Z:\acrxs\unreal\acr\Saved\SainteBaume\empreintes_imports.json`.
   - Première fois (pas d'empreinte) : l'élément est gardé s'il a été enregistré après la dernière écriture de sa source.
   - Les éléments des dossiers gérés (Road, Bridges, Props, FarRing, Terrain, Junctions) absents du manifeste sont supprimés : rien de périmé n'est cuit.
   - Une variante de matériau n'est reposée sur un maillage gardé que si elle a changé : la reposer reconstruirait le maillage.
   - `chaine_decor.ps1 -Complet` retrouve l'ancien comportement (dossiers vidés, empreintes effacées, tout réimporté).
   - Essai hors d'Unreal (faux module, deux constructions de suite) :
     - la seconde garde 27 maillages sur 28 et les 57 textures ;
     - la paroi est réimportée, car ses niveaux de détail ne se fabriquent pas dans le faux module : c'est le comportement voulu ;
     - un élément périmé est purgé.
   - Le faux module apprend les paramètres vectoriels et `clear_all_material_instance_parameters`.
   - La cuisson reste complète (29 min). Les constructions parallèles et la construction unique des parois restent à faire.
   - **Mesure réelle** (26/11/2026, de 20 h 52 à 21 h 05, `journal/decor_v12_incr.sortie.log`) : la chaîne du décor sans paquet prend **13 min**, contre 3 h 39 pour la v8 sans son paquet.
     - Éditeur : 6 min 22 s, avec 977 maillages et 481 textures gardés. Cuisson : 2 min 08 s, au lieu de 29 min.
     - 0 alerte, 10 387 438 instances, relecture conforme.
     - Paquet comparé à celui de la v8 installée, chunk par chunk (`retoc list --hash`) : 3 chunks différents sur 3 320, à savoir le niveau (reconstruit, nouveaux identifiants d'acteurs) et les deux images du menu (réimportées à chaque fois). Tout le reste est identique à l'octet près.
     - Rien n'a été installé : c'est la v8.
74. **Optimisation en jeu, axes 1 et 2** (26-27/11/2026, « axe 1 et 2 direct » du directeur, sur une liste de huit axes sans perte visuelle).
   - **Axe 1 : pas de champ de distance sur nos maillages** (`v_regler_maillage`, `distance_field_resolution_scale` 0 sur le niveau de détail 0).
     - Le jeu désactive les champs de distance (`r.DistanceFields=0`, `[SystemSettings]` de son DefaultEngine.ini). Le projet Unreal commun en fabriquait pour tout maillage (`r.GenerateMeshDistanceFields=True`).
     - Le réglage est fait maillage par maillage : le projet commun au Grand Caunet n'est pas touché.
   - **Axe 2 : pas d'ombre portée** pour la chaussée, le marquage et les raccords des carrefours (`FAMILLES_SANS_OMBRE` de `16_paquet_unreal.py` : 184 pièces plates au sol, le terrain est troué sous la chaussée). Elles reçoivent toujours les ombres ; les ponts gardent la leur.
   - **Construction v13** : paquet et décor, 232 min. Tous les maillages ont été réimportés une fois (signature `sans-champ-de-distance`) ; les 481 textures ont été gardées.
   - **Contrôles** :
     - 0 alerte, 10 387 438 instances, 969 acteurs, 275 maillages avec niveaux de détail ;
     - relecture conforme hors niveau.
   - **Paquet du décor : 8,31 Go -> 6,94 Go** (-1 371 Mo). Comparaison chunk par chunk avec la v8 (`retoc list --size`) : -1 321 Mo de BulkData, c'est-à-dire les champs de distance (par exemple le `.ubulk` de 1,1 Mo de la paroi 8760R a disparu), et -50 Mo de données d'export. Les maillages sont inchangés.
   - **Reste à faire** : l'import construit encore un champ de distance par maillage (1 000 dans le journal), aussitôt retiré par le réglage. Il ne pèse que sur la durée d'une construction complète, pas sur le jeu ; une option d'import Interchange l'éviterait.
   - **Installée** comme `sainte_baume_v9` (27/11/2026, 2 h 45 ; `dist\sainte_baume_v9`, liens durs). Seul le décor change. La route physique en place (`v8_relief`, DECISIONS 72), la table du menu et l'essai Munster sont inchangés.
   - **Retour en arrière** : les trois fichiers `zz_gc_saintebaume_P.*` de `dist\sainte_baume_v8`, jeu fermé.
75. **Profil en travers fin de la chaussée physique, mesuré dans le relevé laser** (27/11/2026, « Je veux une précision transversale similaire à Munster et qui n'est pas forcément sur les mêmes pans » du directeur ; acr-grand-caunet `docs/24_comparaison_thierache.md` § 24.17 et 24.18).
   - **Pourquoi** : l'enrobé physique n'avait que trois points en travers (bord, axe, bord), soit deux pans plans avec une arête sur l'axe. Munster a environ 14 points sur 4,4 m et un profil qui s'écarte des pans : sommet arrondi, creux, bords qui s'affaissent.
   - **Mesure** : le MNT LiDAR HD 0,5 m porte une forme en travers de 5 à 7 mm d'écart type au-delà du toit, pour un bruit de mesure sous 1 mm après lissage de 4 à 8 m (comparable aux 4,8 mm de Munster).
   - **Chaîne** :
     - nouvelle étape `scripts/07c_profil_travers_fin.py` (n° 71 de `tout_lancer.py`, première passe de `7_tout_refaire.ps1`), qui écrit `data/processed/profil_travers_fin.csv` ;
     - `pc/scripts/rugosite_chaussee.py --profil`, que `4_construire.ps1` passe par défaut, remplace sur la copie de travail le ruban à 3 points par un ruban de 21 points en travers et 6 rangs par mètre, puis pose le micro-relief sur ses sommets ;
     - bords, tracé et dévers inchangés ; décor inchangé ;
     - `-SansProfilFin` garde les trois points ;
     - à relancer après 07 ou 07b, sinon la construction s'arrête (contrôle des demi-largeurs et dénivelés, ligne par ligne).
   - **Résultat** : forme de 5,2 mm d'écart type (max 18,5 mm) ; 4 209 540 triangles d'enrobé ; construction conforme (0 FAIL, ALL PASS). Profil relevé sur la route construite : 4,1 mm d'écart au toit (Munster 4,8), sommet arrondi dans 59 % des profils (Munster 54 %).
   - **Pilote automatique** (`auto_sbf_1`, même parcours que `auto_sbr_1`) :
     - texture de Munster gardée (charge avant 9,2 % contre 9,1 % ; vibrations 0,330 contre 0,335) ;
     - courbe du pneu inchangée ;
     - le pilote braque plus calmement qu'avec le relief seul (part rapide 0,0091 contre 0,0146) : la part rapide au volant sur le passage retombe de 0,042 à 0,028.
   - **Installée** comme `sainte_baume_v9_fin` (27/11/2026, vers 18 h 20 ; `dist\sainte_baume_v9_fin` : route neuve, décor v9 et table en liens durs). Seul `zz_acrxs_saintebaume_P.*` change. Le Grand Caunet a reçu la même chose (`dist\sol_jeu_profil_fin`).
   - **Retour en arrière** : les trois fichiers `zz_acrxs_saintebaume_P.*` de `dist\sainte_baume_v8_relief`, jeu fermé.
   - **Retirée le 27/11/2026 au soir**, à la demande du directeur (« remet comme avant ») :
     - `sainte_baume_v8_relief` réinstallée (et `sol_jeu_rugosite_33` au Grand Caunet) ;
     - l'étape 07c, l'option `--profil` et `-SansProfilFin` sont retirées de la chaîne et du skill ;
     - pour reprendre l'essai : `git show 7b0ac26` ; version construite gardée dans `dist\sainte_baume_v9_fin`.
75. **Vérification après le passage du jeu en 0.7** (28/11/2026, version 26756580 ; message de la session « Mise à jour 0.7 »).
   - Relevé des plantes refait sur la 0.7 (`relever_vegetation_jeu.py`, usmap 26756580) : 215 maillages (27 nouveaux). Pour les 188 de la 0.6, les bornes, les emplacements, les matériaux et les feuillages à fondu sont identiques. Les variantes « _Proche », les factices et les échelles du cycle 8 restent valables.
   - `M_SpeedTree` : fondu près de la caméra toujours de 200 à 600 cm.
   - Configuration de rendu (DefaultEngine.ini et DefaultScalability.ini relus par acr-ref) : seuls changent les upscalers (FSR3 renommé FSR, XeSS, NIS) et un préréglage « Handheld » ajouté à chaque groupe. Les champs de distance restent désactivés (`r.DistanceFields=0`). `foliage.*`, `TreeModelQuality`, `r.DMOcclusion` et les ombres sont inchangés : les conclusions des cycles 7 et 8 et des axes 1 et 2 tiennent.
76. **Cycle 9 : analyse de l'essai du 28/11/2026** (vidéo `Z:\Projet_sainte_baume\Assetto Corsa Rally 2026.11.28 - 02.32.45.10.mp4` ; consigne du directeur : travailler seul, sans rien demander, jusqu'à nouvel ordre, et ignorer ses sorties de route).
   - Vidéo calée sur la barre de progression (`19b_calage_barre.py --a 0 --b 16933`, `calage_essai9.json`).
   - 85 planches triples tous les 200 m (essai, course, Street View avant et côté ; `figures/compare_essai9`, hors dépôt).
   - **Chaussée** : rapport de clarté enrobé / ligne blanche de 0,41 en jeu, contre 0,58 sur la course et 0,84 sur Street View (médianes sur 54 à 63 planches).
   - **Parapets de pierre** : gris bleuté sombre, alors que les moellons calcaires réels sont clairs, presque blancs, à chaperon clair (Street View aux PK 1 808, 5 816, 15 208 et 16 414 ; notes du relevé de la course).
   - **Roche** : beige-ocre jusqu'au PK 10 500 (Street View aux PK 600, 1 000, 2 600, 7 100 à 10 400), gris-blanc à partir du PK 13 900 et sur les falaises du massif. Le jeu mettait un seul gris.
   - **Parois trop hautes** : 16 parois relevées sur la course à 5-20 m ne montrent sur Street View (vues de côté tous les 100 m) que 1 à 5 m de roche sous une garrigue dense. La course comptait le talus entier.
   - **Sol nu** : grands aplats beiges au PK 3 400, là où le relevé voit moins de 0,25 m de végétation.
   - **Herbe verte des accotements** : gardée, car la vidéo de course la montre aussi.
77. **Cycle 9a, installé comme `sainte_baume_v10`** (28/11/2026, 4 h 25 ; paquet et décor v14, 69 min dont 17 min d'éditeur ; 881 maillages gardés sur 977).
   - Enrobé : `Base_Tint` multiplié par 1,5 (3,35 -> 5,0).
   - Pierre des parapets : clarté 2,5 -> 3,3, saturation 0,5 -> 0,35, voile sombre 0,8 -> 0,95.
   - Roche : teinte (1 ; 0,935 ; 0,83), saturation 0,44, clarté 2,45 (beige-ocre).
   - Sol « nu » du tapis : 55 % des places au lieu de 30 %, touffes de 0,95 à 1,25 pas. On passe à 10 755 265 instances (+367 827).
   - Falaises lointaines sans niveaux de détail automatiques : elles sont découpées dans les dalles du relief, et leur bord réduit risquait des fentes de loin.
   - Valeurs d'avant : `journal/avant_cycle4/matieres_du_jeu_avant_cycle9.json`.
78. **Cycle 9b, installé comme `sainte_baume_v11`** (28/11/2026, 6 h 05 ; paquet et décor v15, 100 min ; parois : 10,97 M triangles au lieu de 12,6 M ; 403 variantes ; 0 alerte).
   - Hauteurs des 16 parois corrigées d'après Street View (`scripts/outils/corriger_parois_cycle9.py`, champ `hauteur_corrigee_m`). Une hauteur corrigée plafonne aussi la montée du masque de roche nue à 1,2 fois son maximum.
   - Roche gris-blanc (`MI_GC_Roche_gris`, la teinte des cycles 5 et 6) à partir du PK 12 000 (`ROCHE_GRISE_PK`) et sur les falaises du massif ; `MI_GC_Roche` garde le beige-ocre.
79. **Optimisation : jupes et niveaux de détail du relief lointain, installée comme `sainte_baume_v12`** (28/11/2026, 8 h 15 ; décor v16, 127 min).
   - Les 313 dalles du relief lointain (13,4 M triangles) restaient entières à toute distance.
   - `16_paquet_unreal.py` (`jupe_de_dalle`, `JUPES_LOINTAIN`) leur ajoute une jupe sous chaque arête de bord :
     - une bande verticale vers l'extérieur, de 3 fois la longueur moyenne des arêtes (8,8 à 60 m), avec les normales et les uv du bord ;
     - vue de dessus, elle reste sous le relief ;
     - entre deux dalles à des niveaux de détail différents, elle bouche la fente.
   - Essai sur une grille : les 24 triangles de jupe sont tournés vers l'extérieur.
   - `construire_niveau.py` (`LODS_RELIEF`, `lods_voulus`) donne aux seules dalles à jupe (clé `jupe_m` du manifeste) quatre niveaux : 100, 50, 25 et 12 % des triangles, aux tailles à l'écran 1 ; 0,30 ; 0,12 et 0,04. Une dalle de 1 km reste entière jusqu'à environ 3 km.
   - Contrôles : 313 maillages avec niveaux de détail, 0 alerte, relecture conforme ; paquet de 6,74 Go.
   - Les fentes éventuelles ne se voient qu'en jeu. Retour à la v11 possible.
80. **Parois « en gros pavés »** (essai du 28/11/2026, PK 14 200 et 16 800 ; Street View : calcaire fracturé irrégulier).
   - Le décrochement en marche de chaque bloc est adouci : « lite » de 0,12 à 0,07 m, « blocs » de 0,18 à 0,10 m.
   - Plus de relief continu (`ROCHE_RELIEF_CONTINU`) : grandes bosses x1,35, grain x1,5, dessus des blocs x0,7.
   - Ce réglage sera construit avec le décor suivant.
81. **Cycle 9c, installé comme `sainte_baume_v13`** (28/11/2026, 10 h 35 ; décor v17, 138 min). Les 131 parois sont reconstruites avec le relief adouci (DECISIONS 80).
82. **Talus rocheux plafonnés, installé comme `sainte_baume_v14`** (cycle 9d ; 28/11/2026, 11 h 35 ; décor v18, 53 min ; 3 maillages de talus devenus vides supprimés par la purge).
   - Dans l'aperçu hors jeu du PK 9 690, des plaques de « roche des talus » (faces du terrain habillées de roche, `roche_des_talus`) montaient à plus de 10 m au-dessus de la paroi corrigée, là où Street View montre une garrigue dense.
   - Désormais, à l'emprise d'une paroi qui a une hauteur corrigée et du même côté de la route, aucune face plus haute que 1,2 fois cette hauteur au-dessus de la route ne passe en roche : elle reste au terrain, avec son tapis de garrigue.
83. **Garrigue au-dessus des parois corrigées** (cycle 9e ; décor v19, 52 min après deux coupures de courant pendant l'étape 16 ; +8 155 touffes, 10 763 420 instances ; installé comme `sainte_baume_v15` à la fermeture du jeu).
   - Les faces rendues au terrain au cycle 9d restaient nues : le tapis évite le masque de roche nue et les pentes de plus de 40°.
   - `tapis_vegetal` (`garrigue_verifiee`) lève ces deux exclusions au-dessus de 1,2 fois la hauteur corrigée, à l'emprise de la paroi et du même côté. Street View y montre une garrigue dense.
   - Ces places reçoivent la garrigue, même là où le relevé y voit moins de 0,25 m de végétation.
   - Contrôle au PK 9 800 : le point à 15 m à droite (talus de la paroi) est 6,9 m au-dessus de la route ; celui de gauche, en contrebas.
84. **Balises de bord de route J6** (cycle 9f ; décor v20, 58 min, 17 balises posées, 0 alerte ; installé comme `sainte_baume_v16`, 28/11/2026, 14 h 35).
   - Le relevé de la course avait vu des « bornes blanches d'environ 1 m ». Faute de maillage de borne connu, elles étaient rendues par des blocs calcaires.
   - Essai du 28/11, PK 13 000 : de gros rochers blancs au bord de la route, là où Street View (PK 13 009 et 13 605) montre des balises blanches de 1 m, des délinéateurs français.
   - Le jeu en a une : `/Game/Props/AlsaceProps/BollardPlasticA/SM_BollardPlasticA` (16 x 16 cm, 1,18 m posée au sol, relevé acr-ref).
   - `scripts/outils/balises_cycle9.py` ajoute le type `balise_j6`, sans collision (balise souple), et convertit 13 rangées de blocs en 17 balises. Les blocs convertis sont gardés sous `rochers_convertis_en_balises_cycle9`.
   - Les « bornes béton blanc/gris » restent des blocs : la borne de béton du jeu ne fait que 0,5 m.
   - La route physique installée garde, aux mêmes endroits, les cylindres de collision des anciens blocs, jusqu'à sa prochaine reconstruction.
85. **Feuillage éclairci à tous les niveaux de détail** (cycle 9g ; décor v21, 16 min, 152 variantes, 0 alerte ; installé comme `sainte_baume_v17`, 28/11/2026, 14 h 55).
   - Mesure sur les 85 planches de l'essai du 28/11 : la teinte du vert (74° en jeu, 81° sur la course) et sa saturation (0,29 et 0,29) sont justes.
   - La clarté, ramenée à la ligne blanche, est en revanche de 0,19 en jeu contre 0,30 sur la course.
   - `Leaves_ColorBrightness` (1,0 dans `M_SpeedTree` et `M_Impostor`) est porté à 1,15, prudemment, car l'heure choisie en jeu joue aussi.
   - Il est réglé sur les feuilles, leurs transitions et les imposteurs : le même éclaircissement de près et de loin, sans changement d'aspect en s'approchant.
   - Le relevé `vegetation_du_jeu.json` gagne les emplacements « feuillage » et les chaînes de parents de 665 matériaux. 197 feuillages du jeu deviennent factices, et `M_Impostor` s'y ajoute.
   - Variantes `MI_GC_<…>_Proche` : clarté pour toutes, fondu près de la caméra en plus pour les feuilles proches.
86. **Arrêt de fin reculé de 25 m et tonnelle d'arrivée** (cycle 9h ; demande du directeur après l'essai de la v17, 28/11/2026 au soir).
   - Constat : le commissaire de l'arrêt de fin se tenait dans la zone de roche en bout de tracé ; il fallait le percuter pour s'arrêter dans la zone rouge.
   - Cause (rapport de `stage-build`) : le point stop était au bout des données (PK 17 327). `Officials.cs` ramène alors le déclencheur de la zone d'arrêt de 15 m (« clamped from 17496.7 ») et cale le commissaire contre la fin de notre ligne, au lieu de le laisser 3,2 m après le déclencheur comme à Hafren.
   - Correction : `STOP_RECUL_M = 25` dans `scripts/09_export_stage_ir.py` ; point stop au PK 17 302. Le rapport montre désormais la zone d'arrêt à s = 17 471,7 m et le commissaire 3,2 m après, au milieu de la route, sans aucun « clamped ».
   - Route physique reconstruite (jeu 0.7) et installée le 28/11 à 19 h 40 (liens physiques depuis `Z:\acrxs\unreal\dist\sainte_baume_v18`).
   - Tonnelles (`mobilier_bord_de_route.json`) :
     - celle du stop passe du PK 17 270 à 5 m (terrain 1,2 m plus bas : elle s'enfonçait) au PK 17 282 à 2,6 m, sur le replat ;
     - une tonnelle et une table pliante sont ajoutées à l'arrivée, PK 16 960 à gauche à 4 m (terrain plat, +0,4 à +0,8 m).
87. **Pierre des parapets réchauffée** (cycle 9h ; planches `figures/compare_essai10`, essai de la v17).
   - Mesure : au PK 15 600, le muret à l'ombre a un rapport rouge/bleu de 0,65, contre 1,03 pour l'enrobé voisin ; sur Street View, 1,24 contre 1,18. Au PK 16 800, au soleil : 0,86. À l'essai précédent, il était à 0,72.
   - Cause : la teinte a été refroidie à chaque cycle, de (1 ; 0,93 ; 0,8) à (1 ; 0,96 ; 0,88) puis (1 ; 0,975 ; 0,93), et le mur bleuissait d'autant sous le ciel. Le matériau du jeu (`MI_MonBolStoneWallsA`, relu le 28/11) est teinté (1 ; 0,875 ; 0,75), à saturation 1.
   - Réglage : teinte (1 ; 0,9 ; 0,77), saturation 0,35 -> 0,45, clarté 3,3 inchangée. Pavage 2,9 -> 3,8 : en jeu, des blocs de 0,5 m ; sur Street View, des moellons de 0,15 à 0,25 m.
   - Gardé pour un essai : la roche des talus est 2 à 3 fois plus sombre que l'enrobé, contre 0,75 fois sur Street View (PK 4 400, 7 800, 8 200, 10 400). Ces faces étaient à contre-jour ou à l'ombre à l'heure choisie ; la clarté de la roche n'est pas touchée avant un essai à une autre heure.
88. **Parapet du PK 5 800 déplacé** (cycle 9h ; `scripts/outils/controle_parapets_sv.py`, planches dans `figures/controle_parapets_sv`).
   - Essai de la v17 : un haut mur de pierre longe la droite dès le PK 5 800. Street View 2025-10 : la vue de droite du PK 5 816 montre un accotement de gravier ouvert sur le vallon, sans mur. La vue avant du même point montre un parapet bas de béton gris, à biseau, qui commence 25 à 35 m plus loin à l'extérieur du virage à gauche. La vue de droite du PK 5 916 ne montre plus de mur.
   - Le relevé de la course l'avait vu de loin (images 5 796 à 5 862) et l'avait posé aux PK de la caméra.
   - Parapet ramené au PK 5 845-5 900, en béton de 0,6 m ; l'ancien relevé est gardé sous `avant_cycle9h`.
   - Les 7 autres parapets « vus de loin » et les 34 restants ont été passés sur Street View. Avec une vue de côté tous les 100 m, et des projections ambiguës dans les épingles (la vue peut se rattacher à l'autre branche du lacet), aucun autre écart n'est sûr ; ils restent en l'état.
   - Chaîne de données refaite (08 à 16), puis route physique (les parapets sont des obstacles de collision) et décor.
