# Consigne : contrôler les bords de l'enrobé sur les photos

Dossier des feuilles : `/home/user/donnees/controle_bords/` (`index.json` donne, pour chaque feuille, les PK à vérifier ; 4 vues par feuille).

Chaque vue est une photo prise du toit d'une voiture, **vers l'avant** (sens de la course), avec par-dessus :
- la **ligne jaune** = bord GAUCHE de l'enrobé dans notre modèle ; la **ligne magenta** = bord DROIT ;
- une grille au sol : un point rouge tous les 5 m sur l'axe (avec son PK) et des points bleus à chaque mètre d'écart (−1 à −6 à gauche, +1 à +6 à droite).

## Ce qu'il faut dire

La ligne doit suivre la **limite réelle de l'enrobé** (revêtement gris gravillonné et compact), pas la limite du gravier, de la terre ou de l'herbe.
- L'enrobé peut être caché sur 10 à 30 cm par des aiguilles, de la terre ou de l'herbe : la ligne est alors volontairement un peu au-delà du bord visible (20 cm). **C'est correct.**
- Erreurs à chercher : une **aire de gravier** ou un chemin comptés comme enrobé ; un bord qui coupe dans l'enrobé ; une ligne qui ondule alors que le vrai bord est droit.
- Gravier et enrobé se ressemblent à l'ombre. Indices : le gravier a des cailloux épars, plus clairs, et une limite souvent marquée par un bourrelet, une fissure ou une rupture de teinte ; les traces de roues sont sur l'enrobé.
- Ne juge que les points à moins de 25 m de la caméra, et là où le sol n'est pas caché.

Ne signale que les écarts **supérieurs à 30 cm** (une petite fraction de l'intervalle entre deux points bleus).

## Réponse

Un fichier JSON, une entrée par vue :

```json
{"vues": [
  {"feuille": "f00.jpg", "pk_vue": 34, "gauche": "ok", "droite": "ok", "note": ""},
  {"feuille": "f00.jpg", "pk_vue": 46, "gauche": {"points": [[5035, -2.6], [5040, -1.8], [5045, -1.5]], "cause": "gravier compté comme enrobé", "conf": 0.8}, "droite": "ok", "note": ""}
]}
```

`pk_vue` = le PK écrit en vert sur la vue. `points` = [PK, écart en mètres] du **vrai** bord de l'enrobé, lus avec la grille, un tous les 5 m environ, sur toute la longueur où la ligne est fausse, plus un point à chaque bout où elle redevient juste. Écart négatif à gauche, positif à droite, au dixième de mètre. `conf` = ta certitude, de 0 à 1.
Regarde chaque feuille en entier. Si une vue est trop petite pour trancher, refais-la en grand (2 s par vue) :

```bash
cd /home/user/python/acr-notre-dame-d-orgnon && . /home/user/outils/venv/bin/activate
python scripts/outils/voir_bords.py /home/user/donnees/controle_bords/tmp/zoom_5024.jpg 5024 --taille 1600x1000 --fov 60
python scripts/outils/voir_bords.py /home/user/donnees/controle_bords/tmp/zoom_5050.jpg 5050:arriere --taille 1600x1000 --fov 60   # vers l'arrière
```

Un bord à gauche dans le sens de la course reste jaune même sur une vue arrière (il est alors à droite de l'image).
