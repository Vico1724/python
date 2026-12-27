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

## Où on en est

- [x] Étape 0 : projet créé, conforme ; reprise horaire créée (« Reprise Notre-Dame d'Orgnon »).
- [x] Étapes 1 à 6 : points officiels, tracé, relief et photos aériennes.
- [x] Photos 360° (1 241), LiDAR brut (10 dalles), 5 vidéos : téléchargés et contrôlés, hors du dépôt.
- [x] Photos 360° orientées au dixième de degré ; vues de dessus de toute la route.
- [x] Étapes 07, 07b, 07c : bords mesurés, lissage accepté, altitudes à 0,8 cm du LiDAR.
- [ ] Relevé des deux côtés de la route (508 planches, consigne `docs/releve/consigne_bords.md`), de la surface, des vidéos.
- [ ] Chaîne 08 à 16 avec les remèdes, puis ponts, roche, végétation, sol, lointain, course, caméras, menu.
- [ ] Boucle photo / rendu, bascule PC, rapport.

## Commande suivante

Relevé par agents : un fichier JSON par lot dans `/home/user/donnees/releves/`, contrôlé par `scripts/outils/verifier_releve.py`.
