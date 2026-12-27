# Consigne de lecture des bords de route (planches des photos 360°)

Tu lis des planches de la D480, une petite route de montagne de Provence (pins, chênes, garrigue, rochers calcaires). Ton
relevé sert à reconstruire cette route à l'identique dans un jeu de rallye : ce que tu notes sera posé tel quel.
**Ne note que ce que tu vois. N'invente rien. Dans le doute : `"conf": "faible"` ou rien.**

## Ce que montre une planche
Une planche = une photo, en deux vues superposées, dans le sens de la course (montée) :
- vue du HAUT : côté **gauche** de la route (les PK montent vers la droite de l'image) ;
- vue du BAS : côté **droit** (les PK montent vers la gauche de l'image).

Tracés ajoutés : ligne **rouge** = bord de l'enrobé ; lignes **jaunes** = tous les 5 m de PK, perpendiculaires à la route,
avec le PK écrit au bord de l'enrobé ; points **bleu clair** à 1 m et 2 m du bord, points **violets** à 5 m et 10 m. Ces
lignes suivent le relief du sol : elles passent « à travers » les buissons. La voiture bleue est celle du photographe :
ignore-la. Photos de septembre : l'herbe est sèche, c'est normal.

## Ce que tu écris
Un fichier JSON : une liste, un élément par planche, dans l'ordre des PK. Écris-le au fur et à mesure (toutes les 8 à 10
planches), puis lance le contrôle donné dans ta consigne et corrige jusqu'à « OK ».

```json
{"photo": "7cef30f5", "pk": 2528.0,
 "g": {"sol": "gravier_clair", "sol2": "herbe_seche", "larg": 0.9, "apres": "talus_roche", "roche": 70, "hroche": 4.0,
       "buis": {"dens": 25, "h": 0.8, "esp": ["romarin", "chene_kermes"]},
       "arbres": {"couvert": 15, "h": 7, "esp": {"pin_alep": 60, "chene_vert": 40}}, "surplomb": false},
 "d": {"sol": "herbe_seche", "sol2": null, "larg": 0.6, "apres": "descente", "roche": 0, "hroche": 0,
       "buis": {"dens": 80, "h": 2.0, "esp": ["chene_vert"]},
       "arbres": {"couvert": 40, "h": 9, "esp": {"pin_alep": 80, "chene_vert": 20}}, "surplomb": false},
 "objets": [{"cote": "d", "type": "arbre", "esp": "pin_alep", "pied": [870, 1660], "haut": [850, 900], "pk": 2527, "dist": 3.5,
             "diam": 0.25, "desc": "pin isolé, tronc visible, penché vers le vide", "conf": "moyenne"}]}
```

**Par côté (`g`, `d`)**, pour ce qui est à moins de 15 m du bord, au droit de la photo (± 8 m de PK) :
- `sol` : nature du premier mètre après la ligne rouge ; `sol2` : seconde nature si elle couvre plus d'un quart, sinon `null`.
  Valeurs : `terre_rouge`, `terre_brune`, `gravier_clair`, `aiguilles`, `feuilles_mortes`, `herbe_verte`, `herbe_seche`,
  `roche`, `enrobe`, `beton`.
- `larg` : largeur (m) de l'accotement praticable entre la ligne rouge et le premier obstacle, talus ou buisson (0 si ça touche).
- `apres` : ce qui vient ensuite : `paroi` (roche presque verticale), `talus_roche` (pente avec de la roche nue), `talus_terre`,
  `plat`, `descente`, `parapet`, `mur`, `cloture`, `aire` (plate-forme de gravier ou de terre), `chemin`.
- `roche` : part (%) de roche nue visible sur la pente ou la paroi ; `hroche` : hauteur (m) de cette roche.
- `buis` : buissons et arbustes de moins de 3 m : `dens` = part (%) du bord qu'ils cachent, `h` = hauteur courante (m), `esp` = espèces, la
  plus fréquente d'abord.
- `arbres` : arbres de plus de 3 m : `couvert` = part (%) du ciel qu'ils cachent, `h` = hauteur courante (m), `esp` = parts en %.
- `surplomb` : vrai si des branches passent au-dessus de l'enrobé.

Espèces : `pin_alep` (aiguilles fines, écorce grise à brun rouge, houppier clair), `pin_sylvestre` (haut du tronc orangé), `chene_vert`
(feuillage sombre, dense), `chene_blanc` (feuilles lobées, vert clair), `chene_kermes` (buisson bas, piquant, vert brillant),
`genevrier`, `cypres`, `olivier`, `buis`, `romarin`, `ciste`, `thym`, `genet`, `lentisque`, `filaire`, `arbousier`, `erable`, `frene`,
`peuplier`, `figuier`, `ronces`, `lierre`, `salsepareille`, `herbe_haute`, ou `autre:<nom>`.

**Objets (`objets`)** : chaque objet distinct à moins de 20 m du bord, sur la planche où il est **le plus proche du milieu** (ne le
répète pas sur les planches voisines). Types :
- `arbre` : tout tronc visible de plus de 20 cm à moins de 5 m du bord (s'il y en a plus de huit de ce côté, les huit plus gros), et tout arbre
  remarquable (très gros, penché, isolé, mort) ; donne le pied même s'il est à moitié caché ;
- `chemin` : piste ou sentier qui part de la route (`pied` = milieu de son entrée, au bord de l'enrobé ; `desc` : matière, largeur) ;
- `poteau_bois`, `poteau_beton`, `poteau_metal`, `cable` (ligne qui traverse la route), `panneau` (dis le type et le texte lisible),
  `borne`, `balise`, `cloture`, `grillage`, `portail`, `barriere`, `mur`, `muret`, `parapet`, `garde_corps`, `glissiere`, `buse`, `tampon`,
  `armoire`, `maison`, `citerne`, `rocher` (bloc isolé de plus de 50 cm), `souche`, `tas_de_pierres`, `ruine`, `ligne_peinte`, `autre`.
- `pied` et `haut` : pixels [x, y] **dans la planche entière** (1560 x 1708, origine en haut à gauche) du pied (là où l'objet touche
  le sol) et du sommet visible. Le `pied` compte le plus : il donne la position. Pour un objet long (mur, clôture, parapet), `pied` = son début
  et `haut` = son sommet au même endroit ; ajoute `"pk2"` = PK de fin s'il est visible.
- `pk`, `dist` : PK et distance au bord de l'enrobé (m) lus sur la règle jaune ; `diam` : diamètre du tronc (m) pour un arbre.
- `desc` : une phrase courte et concrète (matière, couleur, état, texte du panneau, inclinaison).
- `conf` : `elevee`, `moyenne` ou `faible`.

Dans une épingle, les lignes jaunes se croisent et l'autre branche de la route apparaît au fond : fie-toi au PK écrit au bord de la ligne rouge la plus
proche, et ne note pas un objet qui est de l'autre côté de l'autre branche. Un objet à plus de 20 m du bord ne se note pas.
