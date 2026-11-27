# Stratégie de rendu réaliste : La Sainte Baume (ES 8)

Rédigée le 22/11/2026 après l'essai de la v3 (19 captures du directeur), ses quatre photos du massif et une recherche de photos des reliefs vus depuis la spéciale. Elle sert de feuille de route aux cycles 4 et 5.

## 1. Ce que l'on voit depuis la route

Calcul fait sur le relief à 25 m, d'un point d'observation tous les 240 m environ, à 1,5 m de hauteur (`scripts/outils/sommets_visibles.py`). La part du parcours est la proportion des points d'où le sommet est visible.

| Relief | Distance | Part du parcours | Ce qui compte pour le rendu |
|---|---|---|---|
| Dents et crête de Roque Forcade (936 m) | 0,4 km | 37 % | Tours et barres de calcaire gris clair, versants de garrigue dense jusqu'au pied |
| Crête au nord-ouest du col, vers Auriol (711 m) | 0,8 km | 27 % | Garrigue, barres blanches horizontales, éboulis |
| Pic de Bertagne (1 039 m, dôme radar) | 1,3 km | 13 % | Grande face grise, crête en lapiaz « poivre et sel » |
| Collines au sud de Gémenos (575 m) | 1,5 km | 20 % | Pinède et garrigue |
| Regagnas (710 m) et Mont Aurélien (880 m) | 7 à 14 km | 20 à 32 % | Silhouettes bleutées, voile atmosphérique |
| Garlaban, chaîne de l'Étoile | 8 à 18 km | 8 à 17 % | Barres claires lisibles sur fond bleu-gris |
| Sainte-Victoire et le Cengle (1 010 m) | 19 à 22 km | 24 à 31 % | Bande calcaire blanche à l'horizon, très voilée |

Le versant nord de la Sainte-Baume (hêtraie, Jouc de l'Aigle, Signal des Béguines) n'est presque pas visible depuis la spéciale : 3 % du parcours.

## 2. Sources recoupées

- **Photos de terrain** :
  - Wikimedia Commons : col de l'Espigoulier, lacets de la D2, Dents de Roque Forcade, Pic et col de Bertagne, Collines Blanches, vallon de Saint-Pons. Environ 200 images, en planches dans `figures/references_web/`.
  - Les quatre photos du directeur : `data/reference/photos_directeur_20261122/`.
- **Vidéo de course** (novembre) et **Street View** (octobre 2025) : planches tous les 100 m de `figures/compare_essai1/`.
- **IGN** :
  - orthophoto 20 cm et infrarouge (IRC) ;
  - LiDAR HD (MNT, MNS, MNH) ;
  - BD Forêt (types de peuplement) ;
  - BD TOPO.
- **Littérature** :
  - versant sud partagé entre le pin d'Alep et le chêne vert, garrigues à chêne kermès sur les calcaires durs ;
  - pin sylvestre et chêne pubescent en haut de versant ;
  - flore des rochers en lapiaz au sommet ;
  - est et sud du massif souvent brûlés, donc garrigues et jeunes pinèdes.

Les photos de tiers servent uniquement de références visuelles et de mesures de couleur. Elles ne sont ni réutilisées comme textures ni versionnées (`.gitignore`). Les textures viennent du jeu, de l'IGN (licence ouverte) ou sont procédurales.

## 3. Le paysage réel, par distance

**Bord de route (0 à 30 m)**
- Talus taillés dans un calcaire gris clair à crème, en bancs, souvent tachés d'ocre.
- Ils sont pour moitié couverts d'arbustes : la roche nue continue est rare.
- Les parapets sont en pierre claire, à peu près 50 cm de haut, posés au ras de l'enrobé sur un accotement plat.

**Versants proches (30 à 650 m)**
- Couverture continue de garrigue et de maquis : chêne kermès, chêne vert, romarin, genévrier.
- Pins d'Alep par bosquets.
- Teinte vert olive à vert sombre, grain très fin.
- Le calcaire perce en barres horizontales blanches et en traînées d'éboulis.
- En novembre (vidéo de course, PK 10 300), il y a de nombreuses taches rousses, orange et jaunes : sumac fustet, érable de Montpellier, chêne pubescent.

**Reliefs moyens (0,65 à 5 km)**
- Falaises gris clair, en grands pans lisses à cannelures verticales et coulures sombres. Il n'y a presque pas de strates horizontales visibles.
- Les crêtes et plateaux en lapiaz sont « poivre et sel » : calcaire blanc criblé de touffes vert sombre, à l'échelle de 2 à 10 m.
- Le passage de la garrigue au bois est progressif et tacheté, jamais une limite nette.

**Horizon (au-delà de 5 km)**
- Perspective aérienne marquée : silhouettes bleu-gris, contraste écrasé.
- Seules les grandes barres claires restent lisibles (Garlaban, Sainte-Victoire).

## 4. Écarts constatés en jeu et causes dans le code

| Écart (essai v3) | Cause | Où |
|---|---|---|
| Trous blancs dans la roche | Normales forcées vers le haut : les faces en surplomb sont retournées, et le jeu ne les dessine pas | `roche_des_talus`, ligne `fnn[fnn[:, 1] < 0] *= -1` |
| Traînées et stries | Texture étirée sur les côtés de blocs (coordonnée le long de la route) ; axe de texture choisi par sommet, mélangé dans un même triangle | `parois_rocheuses` (UV), `roche_des_talus` (`selon_y` par sommet) |
| Roche « creuse » | Peau sans épaisseur, triangles retournés un à un, ce qui casse l'orientation des côtés de blocs | `parois_rocheuses` (`envers`) |
| Roche beige-ocre, strates | Matière de Bollène encore trop chaude ; strates horizontales sur les falaises lointaines | `matieres_du_jeu.json`, `FALAISE` |
| Fossé devant les parapets | Recul relevé de 0,5 à 1,5 m sur la vidéo, et sol naturel en pente entre la route et le mur. Street View (PK 2 259, 7 809) montre le mur au ras | `ouvrages_parapets.json`, terrain du couloir |
| Pelouses vert gazon | Garrigue (vigoureuse en infrarouge) traduite en « herbe haute » | `15b_sols_du_jeu.py` |
| Forêt en aplat, bords nets | Couleur de pinède unie à 70 % et seuil de couvert étroit ; arbres 3D coupés à 650-880 m | `vue_rasante`, `ARBRES_LOIN` |
| Crêtes blanches effacées | Règle héritée du Grand Caunet : 75 % du calcaire clair repeint en gris-vert | `RASANT["nu_taux"]` |
| Pas de couleurs d'automne | Non traité (DECISIONS 37) | — |

## 5. Stratégie, par ordre de priorité

**A. Géométrie de la roche saine (préalable, cycle 4)**
1. Garder l'orientation naturelle des maillages (grille des parois, triangles d'origine du terrain), au lieu de retourner les faces une à une.
2. Poser la texture face par face, dans le plan de chaque face (projection selon l'axe dominant de sa normale), pour qu'elle ne soit plus étirée.
3. Contrôle hors jeu automatique : zéro face retournée vue depuis la route, étirement de texture inférieur à 1,5.

**B. Roche calcaire (cycle 4)**
1. Teinte : la retoucher dans `matieres_du_jeu.json` vers le gris clair légèrement bleuté (`Mat1_TintMult`, clarté), calibrée sur les photos par mesure de couleur moyenne au soleil et à l'ombre.
2. Falaises lointaines : remplacer les strates par des cannelures verticales et des coulures sombres. Au pied, ajouter des bandes d'éboulis blanc-gris, là où la pente est de 30 à 40° et le sol nu.
3. Talus du bord de route : la roche seulement là où le masque la voit nue, et des arbustes 3D sur le reste.

**C. Parapets (cycle 4)**
1. Recul ramené à 0,2 à 0,4 m, sauf avis contraire de Street View.
2. Sol aplani au niveau de la route jusqu'au pied du mur.
3. Teinte claire. Hauteur : 50 cm par défaut, sauf relevé contraire.

**D. Versants et relief lointain (cycle 4)**
1. **Lapiaz** : garder le blanc calcaire des crêtes et plateaux (abandon de `nu_taux` pour cette spéciale), avec un moucheté de touffes sombres tiré de l'orthophoto à 20 cm.
2. **Garrigue et forêt** :
   - garder le grain de la photo au lieu d'un aplat ;
   - fondu progressif garrigue-bois, piloté par la hauteur de végétation du LiDAR (valeur continue, sans seuil) et un bruit de bord ;
   - trois teintes calibrées sur les photos : lapiaz, garrigue olive, pinède sombre.
3. **Sol du couloir** : plus d'« herbe haute » sur les pentes au-delà de l'accotement. À la place, litière, cailloutis et herbe sèche sous les arbustes 3D.
4. **Automne** : des taches rousses et orange sur les feuillus, d'après la BD Forêt (chênes décidus, mélanges de feuillus) et l'infrarouge, dans les proportions mesurées sur la vidéo de course.

**E. Volume de la végétation (cycle 5)**
1. Arbustes et arbres 3D en couverture continue jusqu'à 650-900 m. La densité suit la hauteur de végétation du LiDAR, et la fin se fait par éclaircissement aléatoire, sans ligne.
2. Mélange d'espèces conforme à la BD Forêt. Ajouter des feuillus d'automne parmi les modèles du jeu, s'il en existe de convenables.
3. Surveiller la fluidité, qui est le budget principal.

**F. Atmosphère (cycle 5, si l'outil le permet)**
- Vérifier le voile bleuté sur les reliefs à plus de 5 km (ciel local et météo de la spéciale). Le régler si les silhouettes restent trop contrastées.

## 6. Méthode de contrôle

- **Douze vues de référence** fixes, choisies là où une photo de terrain ou une image Street View partage le point de vue : départ, PK 2 200 (Roque Forcade), PK 3 400, PK 6 600 (Bertagne), col, PK 10 300, carrefour D2 / D45A, arrivée…
- **Avant chaque construction** : aperçus hors jeu de ces vues.
- **Après installation** : captures en jeu aux mêmes PK, comparées par zone (ciel, horizon, versants, bord de route). On compare la teinte moyenne et l'écart de teinte (espace Lab) avec Street View et la vidéo de course, et on cherche les limites nettes (gradient de la carte de végétation).
- **Mesures à suivre** : faces retournées (0), étirement des textures, nombre d'objets et de triangles, fluidité.

## 7. Découpage

- **Cycle 4** (une construction d'environ 3 h) : A, B, C et D. Ce sont les corrections les plus visibles, et elles ne touchent ni au nombre d'objets ni à la fluidité.
- **Cycle 5** (une construction) : E et F, après l'essai du cycle 4 par le directeur, car ils pèsent sur la fluidité.

## 8. Limites

- La saison est un choix : la course a eu lieu en automne (roux et jaunes), Street View en octobre 2025 (encore vert), tes photos sont de printemps. On garde l'automne de la course.
- Au-delà de 650 à 900 m, la végétation reste une image plaquée sur le relief : le volume ne peut venir que des arbres 3D, dans la limite de la fluidité.
- La roche reste celle du jeu, retouchée en teinte et en échelle, sans texture photographique propre.
