# Rapport — Notre-Dame d'Orgnon (ES 2 et 5, Sainte-Baume Rallye 2026)

Pour le directeur. Tout a été préparé dans le cloud, entre le 26/12/2026 et le (date de fin). Rien n'a encore été construit dans Unreal ni vu dans le jeu : c'est le travail de la session sur ton PC (`bascule/PROMPT_PC.md`, à coller tel quel).

Photos de référence : Région Sud, Panoramax, Etalab 2.0 (12/09/2025).

## Ce qui est fait

- **Route** : vraie largeur (4,6 m en moyenne) et vrais bords, lus au mètre sur les photos ; dévers et altitudes à moins d'un centimètre du laser de l'IGN ; 56 réparations et 16 peintures relevées, aires de gravier, bords cassés.
- **Ponts et murs** : Orgnon, Angèle et le troisième pont, d'après les photos et le laser ; leurs murs portent la vraie image des pierres. Sept murets, le portail et les deux oratoires d'Orgnon, la glissière en rondins, la cunette en béton.
- **Roche** : nos propres parois, tirées du nuage laser brut, avec nos propres textures lues sur les photos. Aucune roche ni matière du jeu, aucun relief retouché.
- **Plantes** : 44 000 arbres à leur vraie place, à leur vraie hauteur, avec l'essence lue sur les photos ; buissons, jeunes chênes et herbe haute là où le laser et les photos les montrent. Couleurs de novembre (vidéo de l'ES 2). Lierre sur les 88 troncs où les photos le montrent.
- **Sol et talus** : couleur lue sur les photos tous les 20 cm le long de la route ; prés, tapis de feuilles et d'aiguilles, lierre rampant, jeunes pousses, petites pierres claires et blocs blancs ou gris, là où les photos les montrent.
- **Comparaison photo / décor** : (nombre de tours et écarts restants, dernière passe)
- **Course** : départ, arrivée, chicane, stop, quatre postes, rubalises, dix personnages du jeu, placés d'après les vidéos de 2026.
- **Replay et menu** : 37 caméras, images du menu, profil, vrais chiffres.
- **Bascule** : guide, message à coller, un correctif expliqué par script modifié, répétition faite sur un projet neuf.

## Ce qui est vérifié

(chiffres de la dernière passe)

## Ce qui n'est pas vérifié

- **Rien n'a tourné dans Unreal ni dans le jeu.** Les plantes, les objets et les matières du jeu ne sont pas dans le cloud : leur aspect exact, la fluidité et les ombres restent à voir.
- **Couleur du sol** : les matières du jeu sont dosées d'après les photos, mais leur teinte exacte ne se voit qu'en jeu. Regarde aussi s'il y a une couture de couleur entre deux dalles de terrain (une tous les 350 m).
- **Petites plantes fabriquées par nous** (tapis de feuilles, lierre, pousses) : vues seulement dans l'aperçu ; en jeu, vérifie qu'elles ne clignotent pas et ne paraissent pas plates.
- **Place dans le niveau** : provisoire ; la première construction de la route sur le PC donne la vraie.

## Choix faits à ta place

Liste complète dans `DECISIONS.md`. Les principaux :

- **Lumière de jour**, comme demandé, alors que l'ES 2 a vraiment couru de 16 h 50 à 18 h, au coucher du soleil.
- **Chicane** : trois chevalets blancs à chevrons rouges, et non des cônes. C'est ce que montre la vidéo de l'ES 2 ; aucun cône n'y apparaît.
- **Stop** : supposé au PK 6 132 (échelle du jeu) ; aucune vidéo ne le montre.
- **Cellule de gauche au départ** : supposée, une seule est visible.
- **Troisième pont** : bordure basse en béton avec des poteaux et des lisses, comme tu l'avais dit. Les ronces en cachent une partie sur toutes les photos : l'espacement des poteaux est supposé régulier.
- **Chevalets de la chicane** : la voiture les traverse sans choc (aucune collision), pour ne pas bloquer un pilote qui les touche.

## Ton essai : où regarder

PK depuis la ligne de départ, à 10 m près. L'ordre est celui de la montée ; en gras, les cinq endroits qui comptent le plus.

| PK | Ce qu'il faut regarder |
|---|---|
| **0 à 50** | Départ : panneau rouge, panneau « ATTENTION CELLULE », horloge, tous à gauche. La voiture part-elle bien devant la ligne ? Bords de la route sous les pins, inscription « P.17B » à droite. |
| **110 à 145** | Pont d'Orgnon : les murs sont-ils à la bonne place et à la bonne hauteur ? La voiture les touche-t-elle là où on les voit ? |
| 340 | Inscription « P17C » au bord droit. |
| 800 à 850 | Première épingle : îlot de pierres et gros chênes à gauche, débouché de piste goudronné à droite. |
| 930 à 1010 | Oliveraie, portail et oratoire de Notre-Dame d'Orgnon, poste 1. |
| 1905 à 1925 | Pont d'Angèle, poste 2. |
| **2350 à 2550, 2740 à 2810** | Grandes parois de calcaire au ras de la route : couleur, netteté de près, pas de trou au pied. |
| 3090 à 3165 | Parking, troisième pont, poste 3. Sortie de pont : la route ne doit pas faire de marche. |
| **4000 et 5000** | Lointain : crête de la Sainte-Baume, collines boisées, pas de triangle blanc ni de couture. |
| 4660 à 4890 | Hautes coupes de marne claire et cunette en béton à gauche ; poste 4 vers 4750. |
| 5230 à 5250 | Deuxième épingle, glissière en rondins juste avant, à gauche. |
| 5710 à 5780 | Dernière épingle, public à gauche. |
| **5800 à 6160** | Panneau jaune, arrivée (panneau rouge et une cellule de chaque côté), chicane de trois chevalets vers 6020, stop vers 6135. |

Partout : la couleur du sol et de l'herbe au bord de la route. `docs/releve/couleurs_de_reference.md` donne les vraies teintes ; une capture suffit pour les comparer (`scripts/outils/couleur_capture.py`).

Dis simplement ce qui te gêne, avec le PK et le côté : tout est réglé dans des fichiers, rien n'est à refaire à la main.
