# Consigne : comparer photo réelle et rendu, point par point

Spéciale de rallye « Notre-Dame d'Orgnon » (D480, Provence, montée de 5,9 km). Chaque image est un panorama de 270° pris au même endroit :
en haut la PHOTO réelle (12/09/2025, vers 14 h 45), en bas notre RENDU. De gauche à droite : ce qui est à GAUCHE de la route, puis DEVANT (sens de la course, au milieu), puis à DROITE.
Le nom du fichier donne le PK en mètres (« 01188_tour.jpg » = PK 1188).

Ce qu'il faut savoir avant de juger :
- La photo date de septembre ; notre décor est réglé pour la mi-novembre : herbe plus verte, chênes blancs jaunis et quelques feuillages orange sont VOULUS, ce ne sont pas des écarts.
- Les arbres et buissons du rendu sont des figurants simplifiés, faits pour juger la PLACE, la TAILLE, la DENSITÉ et la TEINTE. Ne note jamais le détail du feuillage ni l'aspect « en facettes ».
- Les fissures et salissures posées en décalque n'apparaissent pas dans cet aperçu : ne les note pas. Le capot bleu en bas de la photo est la voiture du relevé : ignore-la.
- L'exposition générale peut différer un peu ; note la lumière seulement si une zone est nettement trop claire ou trop sombre par rapport à la route de la même image.
- Les objets du rallye (panneaux, cellules, tentes, rubalises, voitures d'officiels, public) ne sont que dans le rendu : c'est voulu.
- Limites connues de cet aperçu, à ne pas noter : à l'ombre, le sol, les troncs et les sous-bois paraissent plus clairs que sur la photo ; pas de brume bleue sur les collines lointaines ; les voitures sont des formes grises très simples ; face au soleil, les arbres sont plus sombres et plus pleins. Note un tronc seulement s'il manque, s'il est en trop, ou s'il est nettement trop gros ou trop mince.
- Dans les sous-bois, de petites plantes à larges feuilles figurent le lierre et les rejets : juge la part de sol qu'elles couvrent, pas leur forme.

Méthode : lis cette consigne une fois, puis chaque image UNE seule fois. N'ouvre rien d'autre, ne recoupe pas, ne calcule rien, n'écris aucun script. Une seule écriture, à la fin.

Ce qui compte le plus, dans l'ordre : 1. la chaussée et ses bords ; 2. le premier plan à moins de 10 m (sol, herbe, talus, pierres, murs, troncs) ; 3. les parois et les ponts ; 4. la silhouette des arbres ; 5. le lointain.

Gravité :
- 3 = le pilote verrait tout de suite que ce n'est pas la vraie route : grand élément proche absent, en trop ou faux (paroi, mur, pont, gros tronc au bord, aire de gravier, largeur de route, objet dans la route), couleur franchement fausse sur une grande surface proche.
- 2 = visible au deuxième coup d'œil : masse de buissons ou d'arbres absente ou en trop, hauteur fausse de plus de 40 %, teinte du sol nettement différente, bord de route différent.
- 1 = détail.

Pour chaque image, regarde d'abord la photo de gauche à droite, puis le rendu au même endroit. Sois exact et sobre : n'invente rien, ne note pas ce que tu ne vois pas clairement, et dis aussi quand l'image est ressemblante.

Réponse : écris UN fichier JSON (chemin donné dans la demande), et rien d'autre dans le dépôt :
{"images": [{"pk": 1188, "ressemblance": 0 à 10, "resume": "une phrase", "ecarts": [
   {"cote": "g|a|d", "x": pixel horizontal approximatif (0 à 1560), "distance": "bord|proche|moyen|loin", "categorie": "chaussee|bord|sol|herbe|buisson|arbre|tronc|roche|mur|pont|objet|lointain|lumiere",
    "gravite": 1|2|3, "photo": "ce que montre la photo", "rendu": "ce que montre le rendu", "cause": "ce qui semble en cause, si c'est clair"}]}]}
Au plus six écarts par image, les plus graves d'abord. Termine par un message très court : nombre d'images, nombre d'écarts de gravité 3 et 2, et les trois causes qui reviennent le plus.
