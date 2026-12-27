# Reprise — Notre-Dame d'Orgnon

Statut : EN COURS (préparation dans le cloud ; construction, installation et essai attendent le PC du directeur)

Branche : `claude/notre-dame-d-orgnon` (elle seule). Dossier : `acr-notre-dame-d-orgnon`.

## Remettre la machine en état (si elle a été effacée)

```bash
cd /home/user/python && git fetch origin claude/notre-dame-d-orgnon && git checkout claude/notre-dame-d-orgnon && git pull
git fetch origin 28cb98f170c7497af57467bcb7a87c63f48ff3aa && git worktree add --detach ../v26 28cb98f170c7497af57467bcb7a87c63f48ff3aa
git fetch origin claude/kind-hamilton-etx3df           # méthode et scripts de Ceyreste
mkdir -p /home/user/outils /home/user/donnees/{panoramax,videos,lidar,docs,journaux}
cd /home/user/outils && uv venv --python 3.13 venv && . venv/bin/activate && uv pip install numpy scipy rasterio shapely pyproj pillow matplotlib requests laspy lazrs opencv-python-headless trimesh pygltflib pandas scikit-image rtree mapbox-earcut pymupdf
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

Après le retour des photos et du LiDAR (dans l'ordre, une quinzaine de minutes) :
```bash
python scripts/lidar_brut.py extraire                                   # couloir du nuage brut
python scripts/photos360.py sol; python scripts/outils/orientation_photos360.py bandes   # facultatif : l'orientation est déjà dans le dépôt
python scripts/chaussee_photos.py bandes                                # vues de dessus de la route, 2 cm par pixel
python scripts/bords_chaussee.py lidar && python scripts/bords_chaussee.py photos && python scripts/bords_chaussee.py fusion
python scripts/planches_releve.py planches                              # 508 planches de lecture
```

## Où on en est (27/12/2026, 14 h 30 UTC)

- [x] Étapes 0 à 6 : projet, données officielles, tracé, relief, photos aériennes, photos 360°, LiDAR brut, vidéos.
- [x] Étapes 07, 07b, 07c : bords au mètre, lissage accepté, altitudes à 0,8 cm du LiDAR ; 20 corrections de bords après relecture de 220 vues.
- [x] Relevé complet des deux côtés (508 planches), de la surface, des vidéos de course ; aucun fichier de relevé vide sans raison écrite.
- [x] Trois ponts, sept murets, portail et oratoires d'Orgnon, glissière en rondins, grillages, ligne électrique, panneaux : modélisés.
- [x] Parois : relief du nuage brut, texture lue sur les photos (390 parois).
- [x] Vraies plantes : 43 900 arbres tirés du laser, essences des photos.
- [x] Chaîne 08 à 16 sans erreur ; sol physique sans trou.
- [ ] Bord de l'enrobé (litière), réparations et inscriptions peintes : écrits, à juger en image.
- [ ] Boucle photo / rendu : essais r1 et r2 seulement. Il faut au moins deux tours complets (`python scripts/comparaison_photos.py <dossier> tour`).
- [ ] Caméras de replay (`scripts/26_cameras_replay.py`), menu, étapes 13 et 15, essai de construction hors d'Unreal.
- [ ] Bascule PC (`bascule/`), `RAPPORT.md`, clone neuf, suppression de la reprise horaire.

## Ce qu'il faut savoir pour continuer

- **Trois échelles de PK** : relevé (photos, planches, vidéos), final (chaîne 08 à 16), directeur (axe BD TOPO). Toujours convertir avec `scripts/pk_releve.py`.
- **Ordre après un changement de relief ou de roche** : `roche_lidar.py` → 08 → 11 → 12 → 14 → 15b → 10 → 10b → 09 → 16. L'étape 16 lit `modele/terrain_sol.glb`, que seule l'étape 14 écrit : un oubli laisse l'ancien terrain devant les parois.
- **Mémoire** : ne jamais lancer 15b ou 16 en même temps que des rendus Blender. Ne pas rendre pendant que 16 réécrit `paquet_unreal/`.
- **Placement provisoire** (`pc/etape2_unreal/releves/placement_etape1.json`) : angle 60°, centré sur la route. La première construction de la route sur le PC donnera le vrai ; il faut alors refaire 15b et 16 avant le décor.
- **Scripts propres à cette spéciale** : `bords_chaussee`, `bords_lus`, `chaussee_photos`, `vues_photos`, `pk_releve`, `lidar_brut`, `ponts`, `constructions`, `roche_lidar`, `roche_photos`, `paquet_roche`, `vegetation_lidar`, `vegetation_reelle`, `plantes_du_bord`, `paquet_vegetation`, `ecorces`, `essences_du_paysage`, `aires_releve`, `mobilier_releve`, `objets_du_projet`, `teinte_du_bord`, `carte_du_sol`, `litiere`, `usure_reelle`, `scene_blender`, `comparaison_photos`, étapes 07c et 10b.
- Ce qui vient des photos et du nuage (hors dépôt) est gardé en petit dans `data/reference/` : le PC refait tout sans les retélécharger.
- Durées : 08 39 s, 11 12 s, 12 8 s, 14 5 min, 15b 2 min, 10 2 min, 10b 20 s, 09 30 s, 16 5 min, 13 10 min.

## Commande suivante

```bash
python scripts/comparaison_photos.py /home/user/donnees/comparaison/r2 0:ag 990:a 1003:g 1954:g 2748:g 1186:d 2200:a 4725:g 5850:a --ech 14 --taille 720x450
```
Regarder les planches, corriger par cause, puis lancer le premier tour complet.
