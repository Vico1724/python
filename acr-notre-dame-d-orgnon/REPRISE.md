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

## Où on en est

- [x] Étape 0 : projet créé, conforme ; reprise horaire créée (« Reprise Notre-Dame d'Orgnon »).
- [x] Étapes 1 à 5 : points officiels, tracé (écart-type des PK 8,2 m), relief et photos aériennes.
- [ ] Photos 360° et vidéos : téléchargement en cours.

## Commande suivante

Relevé des photos 360° (bords de chaussée, puis objets), voir `DECISIONS.md`.
