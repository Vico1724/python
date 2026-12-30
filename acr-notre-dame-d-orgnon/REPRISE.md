# Reprise — Notre-Dame d'Orgnon

Statut : EN COURS (préparation dans le cloud ; construction, installation et essai attendent le PC du directeur)

Branche : `claude/notre-dame-d-orgnon` (elle seule). Dossier : `acr-notre-dame-d-orgnon`.

## Remettre la machine en état (si elle a été effacée)

```bash
cd /home/user/python && git fetch origin claude/notre-dame-d-orgnon && git checkout claude/notre-dame-d-orgnon && git pull
git fetch origin 28cb98f170c7497af57467bcb7a87c63f48ff3aa && git worktree add --detach ../v26 28cb98f170c7497af57467bcb7a87c63f48ff3aa
git fetch origin claude/kind-hamilton-etx3df           # méthode et scripts de Ceyreste
mkdir -p /home/user/outils /home/user/donnees/{panoramax,videos,lidar,docs,journaux}
cd /home/user/outils && uv venv --python 3.13 venv && . venv/bin/activate && uv pip install numpy scipy rasterio shapely pyproj pillow matplotlib requests laspy lazrs opencv-python-headless trimesh pygltflib pandas scikit-image rtree mapbox-earcut pymupdf openexr embreex
uv venv --python 3.13 venv_bpy && venv_bpy/bin/python -m ensurepip; VIRTUAL_ENV=venv_bpy uv pip install bpy==5.3.1 numpy pillow; apt-get install -y libxkbfile1
# PowerShell : paquet .deb de packages.microsoft.com/ubuntu/24.04/prod/pool/main/p/powershell/, décompressé avec dpkg-deb -x
cd /home/user/python/acr-notre-dame-d-orgnon && export PYTHONUTF8=1
python scripts/01_collecte_vecteurs.py && python scripts/02_trace_es.py
python scripts/outils/telecharger_rasters.py          # MNT, MNS, ortho, infrarouge : 1 minute
python scripts/03_collecte_rasters.py couloir && python scripts/04_profil_virages.py && python scripts/05_couloir_vecteurs.py
python scripts/photos360.py telecharger               # 1 241 photos 360°, environ 11 Go, hors du dépôt
```
Vidéos : script NoTube du message du directeur, une à la fois, dans `/home/user/donnees/videos`.
LiDAR brut : dix dalles citées dans le message du directeur, dans `/home/user/donnees/lidar`.

Après une correction de bord (`data/reference/bords_corrections.json`), refaire dans l'ordre, une heure environ :
```bash
python scripts/bords_chaussee.py ecrire && python scripts/07_chaussee_precise.py && python scripts/07b_regulariser_chaussee.py --neuf && python scripts/07c_altitudes_lidar.py
python scripts/outils/suivre_axe.py --ecrire                             # PK des relevés
rm -f /home/user/donnees/lidar/feuillage_couloir.npz; python scripts/usure_reelle.py releve; python scripts/gabarit_vegetation.py mesurer; python scripts/teinte_du_bord.py; python scripts/couvert_bas.py releve
python scripts/feuillage_manquant.py garder && python scripts/densite_feuillage.py mesurer && python scripts/ciel_photos.py voter 2     # puis, après 10b : ciel_photos.py manquer 2 et garder
python scripts/roche_lidar.py && python scripts/vegetation_reelle.py && python scripts/sol_des_photos.py reprendre && python scripts/vert_des_photos.py && python scripts/roche_photos.py
python scripts/hauteurs_basses.py lire 3                                 # 8 min : hauteur des plantes basses du bord
python scripts/mobilier_releve.py                                        # puis 08, 11, 12, 13, 14, 15b, 10, 10b, 09, 16
python scripts/outils/verifier_accord.py                                 # doit dire « Tout s'accorde. »
```

Après le retour des photos et du LiDAR (dans l'ordre, une quinzaine de minutes) :
```bash
python scripts/lidar_brut.py extraire                                   # couloir du nuage brut
python scripts/photos360.py sol; python scripts/outils/orientation_photos360.py bandes   # facultatif : l'orientation est déjà dans le dépôt
python scripts/chaussee_photos.py bandes                                # vues de dessus de la route, 2 cm par pixel
python scripts/bords_chaussee.py lidar && python scripts/bords_chaussee.py photos && python scripts/bords_chaussee.py fusion
python scripts/planches_releve.py planches                              # 508 planches de lecture
```

## Où on en est (30/12/2026, 0 h 30 UTC)

- [x] Étapes 0 à 6 : projet, données officielles, tracé, relief, photos aériennes, photos 360°, LiDAR brut, vidéos.
- [x] Étapes 07, 07b, 07c : bords au mètre, lissage accepté, altitudes à 0,8 cm du LiDAR ; bords relus deux fois (220 vues le 27, toute la route vue de dessus le 28) : 937 m corrigés à l'œil.
- [x] Relevé complet des deux côtés (508 planches), de la surface, des vidéos de course ; aucun fichier de relevé vide sans raison écrite.
- [x] Trois ponts (murs habillés par les photos), sept murets, portail et oratoires d'Orgnon, glissière en rondins, cunette en béton, grillages, ligne électrique, panneaux.
- [x] Parois : relief du nuage brut, texture lue sur les photos (6 mm près de la route, 1,25 cm plus haut), clarté corrigée du soleil, pied sans fossé.
- [x] Vraies plantes : 43 900 arbres tirés du laser, essences et formes de tronc des photos ; couvert bas lu dans le laser et vérifié sur les photos (`vert_des_photos.py`) ; arbres remarquables un par un.
- [x] Branches et houppiers contrôlés contre le nuage laser (`outils/controle_feuillage.py`) : au bord, 81 à 91 % du vrai feuillage est couvert par nos arbres, et 86 à 93 % de nos feuilles sont là où le laser en voit.
- [x] Chaîne 08 à 16 sans erreur ; sol physique sans trou.
- [x] Menu : images et chiffres (`images_menu.py`, `menu.json`), temps officiels de la FFSA.
- [x] Bascule PC : `bascule/` (guide, message à coller, patches, `reporter.py`), répétée sur un projet recréé à neuf.
- [x] Trous dans le décor : `scripts/outils/trous_visibles.py` lance 20 millions de rayons depuis la route ; il en restait quelques dizaines, tous corrigés (dos des rochers, arches, bouts de route). À relancer après chaque 16.
- [x] Sol des bords et petits buissons lus sur les photos tous les 25 cm (`sol_des_photos.py`, 45 min, puis `buissons_photos.py`).
- [x] Vraie couleur du sol, case par case de 50 cm, sur les 1 241 photos (`sol_des_photos.py couleur`, 7 min) ; `carte_du_sol.py` en tire la carte de couleur du terrain, passée par l'étape 16 (`carte_du_sol.py couches` relit la couleur habituelle de chaque matière).
- [x] Versants : teinte de sous-bois sous les arbres lointains (`sous_vegetation.py`, repris de La Sainte Baume) ; aires de gravier à leur vraie clarté.
- [x] Troncs du bord : trouvés et mesurés sur les photos (`troncs_photos.py`, `largeur_troncs.py`), puis placés au centimètre et débarrassés des doublons (`places_troncs.py`, 12 min ; 2 287 gardés sur 3 466) ; les houppiers du laser sont posés dessus. Échos du laser sur les troncs triés (`colonnes_laser.py`). Poteaux et panneaux recoupés (`poteaux_photos.py`). Oliveraies et vergers (`vergers.py`). Blocs de calcaire usés (`blocs_naturels.py`).
- [x] **Troncs du bord, deuxième mesure** : une carte de profondeur par vue latérale de chaque photo (`profondeur_photos.py lire k n`, réseau Depth Anything V2 Small, licence Apache 2.0, à retélécharger dans `/home/user/donnees/modeles/` ; 1 h à deux processus), puis `troncs_profondeur.py vues 4` (3 min), `reunir 4` (3 min), `fondre` (4 min), puis **`inclinaison_troncs.py preciser 4`** (4 min : pied et penchant précisés avec les photos voisines ; relançable, part toujours des valeurs de `fondre`) → `data/reference/troncs_profondeur.csv` et `troncs_releves_vides.csv`, lus par `troncs_photos.troncs()` et `inclinaison_troncs.lire()`. Buissons du premier plan : `volumes_photos.py fondre 3` (2 min), `garder` → `data/reference/volumes_photos.npz`, lu par 10b.
- [x] **Plantes basses du bord** : `hauteurs_basses.py lire 3` (8 min, sur les mêmes cartes de profondeur) recale chaque vue sur le sol nu de sa propre image, puis `accorder` (appelé par 10b) ôte ou rabat les buissons posés sur un tapis de 10 à 40 cm et ajoute ceux qui manquent ; `nappes.py` pose le lierre et les jeunes pousses d'après la même mesure → `data/reference/hauteurs_basses.npz`.
- [x] Sous-bois vert (lierre, rejets) que le laser ne sépare pas du sol : `sous_bois_photos.py lire` (6 min, lit les photos), puis 10b, `chercher` (90 s, chaque photo vote pour les carreaux de sol nu de notre décor), 10b à nouveau ; `controler` dit ce qui reste. Table `data/reference/sous_bois_photos.csv.gz`, lue par 10b.
- [x] Arbres accordés au laser cube par cube (`feuillage_manquant.py`, carte `data/reference/feuillage_laser.npz` écrite par `feuillage_manquant.py garder`) : 10b rétrécit ou ôte les étages que le laser n'a pas vus, retire les plantes posées devant la roche que les photos montrent nue, puis ajoute le feuillage qui manque ; 95 % du vrai feuillage est couvert, 90 à 95 % du nôtre est à sa place.
- [x] Pied des parois (`pierraille.pied_des_parois`) : cailloux, herbes sèches et terre entre l'enrobé et la roche, comme sur les photos. Garrigue entre les PK 2900 et 5000 au lieu de l'herbe au-dessus des talus (`sous_bois_photos.GARRIGUE`).
- [x] Troncs sans preuve : un tronc que nulle photo ne montre nettement et de note faible n'est plus posé (332 sur 2 287, buissons ou parois) ; plus de tronc sur un poteau.
- [x] Lumière commune des photos (`lumiere_photos.py lire`, puis `caler`, 3 min) : l'appareil a cinq objectifs qui règlent chacun leur pose ; gain par direction dans `data/reference/lumiere_photos.csv`. À relancer avant `roche_photos.py` si les photos changent.
- [x] Pied des troncs à la pente vue sur les photos (`inclinaison_troncs.py 2`, 12 min, `data/reference/troncs_inclinaison.csv`), haut courbé vers le houppier (`plantes_du_bord.courber`) ; plus de feuillage en l'air (`feuillage_manquant.raccrocher`).
- [x] Silhouettes sur le ciel (`ciel_photos.py`) : `lire 3` (2 min, ciel de chaque photo), `voter 2` (35 s, cubes que les photos voient vides), puis, après un premier 10b, `manquer 2` (40 s, ce que les photos montrent plein et que nous n'avons pas) et `garder` ; 10b lit `data/reference/ciel_photos.npz`. **À refaire (`voter`, `manquer`) chaque fois que `feuillage_manquant.py garder` est relancé** : les deux fichiers vont ensemble, 10b s'arrête sinon. Contrôle : `ciel_photos.py comparer 2`.
- [x] Garrigue basse des talus ouverts à la densité lue à l'œil (`couvert_lu.py`), herbe à la part de sol lue (`couverture_herbe.py`).
- [x] Blocs isolés gris et moussus en sous-bois, clairs au soleil (`teinte_blocs.py`, 2 min, `data/reference/blocs_teinte.json` ; à relancer après un changement de rochers dans `releve_permanent.json`).
- [x] Densité du feuillage mesurée par le laser (`densite_feuillage.py mesurer`, 8 s, `data/reference/densite_feuillage.npz`) : 10b ouvre les sous-bois où l'on voit loin et relève les houppiers que ni le laser ni les photos ne voient pleins ; `troncs_suspendus.py` échange les modèles dont le bas de tronc pendrait en l'air.
- [x] Prés, talus d'herbe et bas-côtés lus à l'œil (`data/reference/prairies.json`, 73 zones, `prairies.py`) ; tapis continus de feuilles et d'aiguilles (`tapis.py`).
- [x] Masque de roche relu sur photo (`data/reference/roche_corrections.json` : plaques fausses ôtées, fronts ajoutés, lu par `roche_lidar.py`). Après un changement : `roche_lidar.py`, `roche_photos.py`, puis 08 à 16.
- [x] Arbres repères un par un (`data/reference/arbres_remarquables.json`, 23 entrées) et chênes fourchus (`plantes_du_bord.py`, modèles `FourcheChene`).
- [x] Lierre des troncs (`lierre.py`, 88 troncs lus dans `data/reference/troncs_lierre.csv`), nappes de lierre rampant et de jeunes pousses sur les talus (`nappes.py`, dosées par la part de vert lue au sol).
- [x] Carte de couleur du sol à 20 cm par pixel sur les 22 dalles que la route traverse (`16_paquet_unreal.py`, `carte_fine` ; `maj_paquet.py sol` la refait seule, 4 min 30, 4 Go).
- [x] Pierres claires des talus : `pierres_photos.py lire 3` (14 min ; une photo lue est gardée dans `/home/user/donnees/journaux/pierres_brut/`, à effacer si les bords changent) → `data/reference/pierres_photos.npz`, lu par `eboulis.py` ; blocs de calcaire blanc : `teinte_blocs.py blancs` après `teinte_blocs.py`.
- [ ] Boucle photo / rendu : essais r1 à r8, puis premier tour complet (`python scripts/comparaison_photos.py <dossier> tour --ech 12` : 91 panoramas de 270°, environ 75 minutes en arrière-plan), lu par des agents (consigne : `docs/releve/consigne_tour.md`), bilan par `scripts/outils/ecarts_du_tour.py` ; `scripts/outils/silhouettes.py` compare la part de ciel. Il en faut deux au moins. **Premier tour lu le 29/12** (84 vues : 26 écarts graves, 267 moyens, `docs/releve/ecarts_tour1.csv`) ; corrections par cause faites, à revoir en image, puis deuxième tour. Écarts déclarés faux ou voulus : `docs/releve/ecarts_verifies.json`.
- [ ] À relancer après le dernier passage de 16 : essai de montage, caméras de replay (`scripts/26_cameras_replay.py`), étape 15, `bascule/refaire_patches.py`.
- [ ] `RAPPORT.md` (premier jet écrit), contrôle sur clone neuf, suppression de la reprise horaire.

## Ce qu'il faut savoir pour continuer

- **Trois échelles de PK** : relevé (photos, planches, vidéos), final (chaîne 08 à 16), directeur (axe BD TOPO). Toujours convertir avec `scripts/pk_releve.py`.
- **Ordre après un changement de relief ou de roche** : `roche_lidar.py` → 08 → 11 → 12 → 13 → 14 → 15b → 10 → 10b → 09 → 16. L'étape 16 lit `modele/terrain_sol.glb`, que seule l'étape 14 écrit (un oubli laisse l'ancien terrain devant les parois), et `modele/lointain.glb`, écrit par 13 (un oubli ouvre des fentes à 130 m de la route). `scripts/outils/verifier_accord.py` contrôle les deux.
- **Mémoire** : ne jamais lancer 15b ou 16 en même temps que des rendus Blender. Ne pas rendre pendant que 16 réécrit `paquet_unreal/`.
- **Placement provisoire** (`pc/etape2_unreal/releves/placement_etape1.json`) : angle 60°, centré sur la route. La première construction de la route sur le PC donnera le vrai ; il faut alors refaire 15b et 16 avant le décor.
- **Scripts propres à cette spéciale** : `bords_chaussee`, `bords_lus`, `chaussee_photos`, `vues_photos`, `pk_releve`, `lidar_brut`, `ponts`, `constructions`, `roche_lidar`, `roche_photos`, `paquet_roche`, `vegetation_lidar`, `vegetation_reelle`, `plantes_du_bord`, `sous_bois_photos`, `ciel_photos`, `paquet_vegetation`, `ecorces`, `essences_du_paysage`, `aires_releve`, `mobilier_releve`, `objets_du_projet`, `teinte_du_bord`, `carte_du_sol`, `litiere`, `usure_reelle`, `couvert_bas`, `buissons_photos`, `vert_des_photos`, `sol_des_photos`, `sous_vegetation`, `gabarit_vegetation`, `ponts_photos`, `troncs_photos`, `largeur_troncs`, `places_troncs`, `colonnes_laser`, `poteaux_photos`, `vergers`, `blocs_naturels`, `lumiere_photos`, `couverture_herbe`, `couvert_lu`, `inclinaison_troncs`, `teinte_blocs`, `profondeur_photos`, `troncs_profondeur`, `volumes_photos`, `hauteurs_basses`, `feuillage_manquant`, `pierraille`, `scene_blender`, `comparaison_photos`, étapes 07c et 10b ; dans `outils/` : `suivre_axe`, `verifier_accord`, `controle_feuillage`, `visibilite_batiments`, `trous_visibles`, `teintes_des_vues`, `ecarts_du_tour`, `couleur_capture`, `maj_paquet`, `voir_bords`, `images_menu`.
- Ce qui vient des photos et du nuage (hors dépôt) est gardé en petit dans `data/reference/` : le PC refait tout sans les retélécharger.
- Durées : 08 45 s, 11 12 s, 12 7 s, 14 4 à 7 min, 15b 2 min, 10 2 min, 10b 75 s, 09 25 s, 16 10 min, 13 4 min ; hors chaîne : `roche_lidar.py` 4 min, `roche_photos.py` 16 min, `vert_des_photos.py` 7 min, `sol_des_photos.py` 45 min (la commande `ranger` seule : 15 s), `ponts_photos.py` 40 s, essai de montage 20 s, `trous_visibles.py` 20 s.
- Après un changement de bascule ou de script existant : `python bascule/refaire_patches.py` (un patch commenté par script modifié).

## Commande suivante

```bash
python scripts/comparaison_photos.py /home/user/donnees/comparaison/tour1 tour --ech 12 --ensemble 1 --fils 4       # en arrière-plan, un seul Blender à la fois (7 à 10 Go)
python scripts/outils/teintes_des_vues.py /home/user/donnees/comparaison/tour1                 # écarts de teinte par matière
```
Lire les panoramas (écart : PK, côté, catégorie, gravité 1 à 3), corriger par cause, puis deuxième tour.
Après un changement de plantes seulement : `python scripts/10b_vegetation_reelle.py && python scripts/outils/maj_paquet.py vegetation` (1 min 30 au lieu de 10 min), puis 09 (troncs heurtés). Autres familles de `maj_paquet.py` : `herbes` (touffes, cailloux, pied des parois, 45 s), `mobilier` (3 s), `litiere`, `roche`, `constructions`.
Si les arbres changent beaucoup : 10b → `sous_bois_photos.py chercher` → 10b (le sol découvert est relu sur les photos).
