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
