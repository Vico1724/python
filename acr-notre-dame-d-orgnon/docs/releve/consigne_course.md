# Consigne de lecture des vidéos de course (départ, arrivée, objets du rallye)

La spéciale « Notre-Dame d'Orgnon » (D480, Sainte-Baume Rallye 2026) est reconstruite dans un jeu de rallye. Tu relèves tout ce qui a été
**posé pour la course** (panneaux, horloge, cellules, rubalises, barrières, tentes, véhicules, personnes), avec sa place exacte.
**Ne note que ce que tu vois. N'invente ni texte ni objet.** Un texte à moitié lisible : écris ce qui se lit et mets des `?`.

## Situer un objet
Les vidéos n'ont pas de compteur fiable. Les planches de repères (`/home/user/donnees/reperes/`) montrent la même route, dans le sens de la course,
avec le PK de chaque prise de vue (photos de septembre 2025, sans la course). Méthode : 1) sur l'image de la vidéo, repère un objet fixe
près de l'objet cherché (tronc penché, rocher, poteau, panneau, muret, entrée) ; 2) retrouve-le sur les planches ; 3) donne le PK de
l'objet par rapport à lui. Un objet est au PK où il **sort du champ par le côté**, pas là où on l'aperçoit. Note le repère utilisé.

Extrais les images avec `ffmpeg -ss <temps> -i <vidéo> -frames:v 1 <sortie.jpg>` dans ton dossier de travail, et agrandis les détails
(`-vf "crop=l:h:x:y,scale=...:flags=lanczos"`). Une image toutes les 0,5 à 1 s suffit ; resserre là où un objet passe.

## Ce que tu écris (JSON, UTF-8)
```json
{"zone": "depart", "video_vers_pk": [{"t_s": 12.4, "video": "g1sBVDSArls", "pk": 0, "repere": "gros tronc de pin à droite, PK 4"}],
 "objets": [{"type": "panneau", "texte": "D.E.S. PK00,000", "couleurs": "fond rouge, lettres blanches", "forme": "rectangle vertical", "largeur_m": 0.6, "hauteur_m": 0.8,
             "bas_m": 1.0, "support": "piquet métallique", "cote": "g", "pk": 0, "dist_bord_m": 0.8, "face": "vers la voiture",
             "source": [{"video": "zv1U7iVholg", "t_s": 9.0}], "repere": "…", "conf": "elevee", "desc": "…"}],
 "rubalises": [{"pk": [3, 25], "cote": "d", "dist_bord_m": 1.5, "couleurs": "rouge et blanc", "hauteur_m": 0.9, "appui": "arbres", "source": [], "conf": "moyenne"}],
 "personnes": [{"pk": 2, "cote": "g", "dist_bord_m": 1.2, "role": "commissaire de départ", "nombre": 1, "tenue": "chasuble orange", "source": [], "conf": "elevee"}],
 "vehicules": [{"pk": -5, "cote": "g", "dist_bord_m": 1, "genre": "SUV sombre", "source": [], "conf": "moyenne"}],
 "lumiere": "…", "vegetation": "…", "chaussee": "…", "differences_avec_les_photos": ["…"]}
```
`type` : `panneau`, `horloge`, `cellule` (sur trépied ou piquet), `barriere`, `cone`, `botte_de_paille`, `banderole`, `tente`, `table`, `groupe_electrogene`,
`projecteur`, `extincteur`, `drapeau`, `fleche`, `ralentisseur`, `autre`. `dist_bord_m` : distance au bord de l'enrobé ; `bas_m` : hauteur du bas du panneau.
`face` : `vers la voiture`, `de dos`, `de côté`. Mets toujours `source` et `conf` (`elevee`, `moyenne`, `faible`).

Les images et vidéos sont privées : ne les copie nulle part ailleurs, n'envoie rien sur Internet.
