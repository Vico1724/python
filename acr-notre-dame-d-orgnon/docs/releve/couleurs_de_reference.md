# Couleurs de référence, pour régler le jeu

Dans le cloud, impossible de voir le vrai rendu du jeu. Voici donc les vraies couleurs, mesurées sur les photos 360° : elles servent à régler les
matières dès les premières captures.

Chaque nombre dit combien de fois la matière est plus claire que l'enrobé, éclairé de la même façon (rouge / vert / bleu, en lumière linéaire).
Exemple : 0,70 / 0,55 / 0,36 = plus sombre que la route, et plus brun.

| Matière | Au soleil | À l'ombre | Vues |
|---|---|---|---|
| roche | 1,07 / 0,86 / 0,62 | 0,71 / 0,56 / 0,38 | 51 |
| sol | 0,78 / 0,62 / 0,45 | 0,67 / 0,51 / 0,35 | 84 |
| liseré | 0,81 / 0,65 / 0,49 | 0,76 / 0,63 / 0,52 | 84 |
| murs des ponts | 1,27 / 0,90 / 0,81 | 0,58 / 0,47 / 0,36 | 9 |
| béton | 2,48 / 2,29 / 2,10 | 1,53 / 1,19 / 0,89 | 3 |
| troncs | 0,52 / 0,56 / 0,39 | 0,41 / 0,30 / 0,20 | 84 |
| pins | 0,54 / 0,71 / 0,34 | 0,55 / 0,55 / 0,28 | 46 |
| chêne vert | 0,28 / 0,36 / 0,19 | 0,39 / 0,39 / 0,19 | 84 |
| chêne blanc | 0,34 / 0,42 / 0,22 | 0,40 / 0,40 / 0,18 | 70 |
| buissons | 0,23 / 0,27 / 0,13 | 0,40 / 0,41 / 0,19 | 84 |
| herbes | 0,37 / 0,41 / 0,18 | 0,53 / 0,53 / 0,26 | 82 |

## Comment s'en servir

1. Faire une capture du jeu, de jour, au soleil, route et bas-côté bien visibles.
2. Relever deux rectangles (en pixels) : un sur la route au soleil, un sur la matière au soleil.
3. Lancer `python scripts/outils/couleur_capture.py capture.png route=x0,y0,x1,y1 sol=x0,y0,x1,y1`. La ligne « multiplier par » donne la correction.
4. Reporter la correction, puis refaire l'étape 16 :
   - sol : `sol.couches` dans `data/reference/matieres_du_jeu.json` (clarté, saturation, teinte) ;
   - parois : `np.log(0.46)` dans `scripts/roche_photos.py`, ou les images `roche_photo_*` elles-mêmes ;
   - litière du bord : `TEINTE` dans `scripts/litiere.py`.

À savoir : les photos sont de septembre. En novembre, l'herbe est plus verte et les chênes blancs sont jaunis : ne pas les ramener à ces valeurs.
Les feuillages et l'herbe gardent les couleurs du jeu ; leurs lignes servent seulement à repérer un écart énorme.

Photos : Région Sud, Panoramax, Etalab 2.0.
