# Consigne de lecture de la surface de la chaussée (vues de dessus)

Tu lis des vues de dessus de la D480, reconstituées à 2 cm par pixel à partir de photos 360°. Ton relevé sert à poser, dans un jeu
de rallye, les vraies réparations, fissures et salissures de cette route, à leur vraie place. **Ne note que ce que tu vois.**

## Ce que montre une feuille
Quatre rangs de 25 m, les PK montent de gauche à droite et de haut en bas (chiffres jaunes : PK tous les 5 m). Échelle bleue à gauche : écart à
l'axe en mètres, négatif = côté GAUCHE de la course (en haut), positif = côté DROIT (en bas). Pointillé rouge = bord d'enrobé retenu,
20 cm au-delà de ce qu'on voit (l'enrobé continue un peu sous les aiguilles).

À ignorer : les taches claires en forme de feuillage (soleil à travers les arbres) ; les raccords ronds ou en éventail tous les 5 m
(passage d'une photo à l'autre : la teinte change, pas la route) ; les traits sombres qui partent en biais hors de la route (troncs couchés
par la vue de dessus : leur bout côté route est le pied de l'arbre) ; les trous noirs ; les voitures.

## Ce que tu écris
Un fichier JSON, une liste, un élément par feuille, dans l'ordre :

```json
{"feuille": "pk+0300", "etat": "enduit gris homogène, sans fissure ; aiguilles et terre sur 20 à 40 cm au bord gauche",
 "elements": [
   {"genre": "reprise", "pk": [612.0, 617.5], "ecart": [-1.6, 0.2], "desc": "rectangle d'enrobé plus sombre et plus lisse, bords droits", "conf": "elevee"},
   {"genre": "fissure_longitudinale", "pk": [640.2, 655.0], "ecart": [-0.3, 0.1], "desc": "fissure fine, ondulée, près de l'axe", "conf": "moyenne"},
   {"genre": "aiguilles", "pk": [660, 690], "ecart": [1.4, 2.3], "dens": 60, "desc": "bande d'aiguilles rousses sur l'enrobé, bord droit", "conf": "elevee"},
   {"genre": "peinture", "pk": [337.3, 338.7], "ecart": [1.6, 2.0], "desc": "inscription blanche « P17C », à l'envers sur l'image, hauteur 35 cm", "conf": "elevee"}]}
```

`genre`, valeurs permises : `reprise` (pièce d'enrobé d'une autre teinte ou d'un autre grain), `raccord` (joint en travers de toute la route),
`joint_long` (joint droit le long de la route), `fissure_longitudinale`, `fissure_transversale`, `faiencage` (réseau de fissures), `fissure_pontee`
(trait de bitume noir), `nid_de_poule`, `affaissement`, `bord_effrite` (bord cassé ou rongé), `gravillons` (gravier sur l'enrobé), `terre`, `aiguilles`,
`feuilles`, `herbe` (herbe qui pousse sur l'enrobé), `traces_pneus`, `tache` (huile, humidité), `peinture`, `tampon` (plaque de regard),
`grille` (avaloir), `caniveau`, `autre`.

- `pk` : début et fin en mètres (lis la règle jaune, 1 m = 50 px) ; `ecart` : étendue en travers, en mètres (de gauche à droite).
- `dens` : pour les couvertures (`gravillons`, `terre`, `aiguilles`, `feuilles`), part (%) de l'enrobé caché.
- Couvertures : note-les seulement quand elles vont plus de 15 cm à l'intérieur du pointillé rouge, par tronçons d'au moins 3 m.
- Changement franc de revêtement (teinte ou grain, d'un bord à l'autre) : `raccord` au PK exact, et dis dans `etat` ce qu'il y a avant et après.
- `desc` : courte et concrète. `conf` : `elevee`, `moyenne`, `faible`. Une feuille sans rien : `"elements": []`.
