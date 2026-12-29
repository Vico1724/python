# Points à comparer avec Street View (à faire sur le PC)

Les photos 360° de la Région Sud (Panoramax, 12/09/2025) ont servi à tout le relevé. Voici les seuls endroits où elles
laissent un doute. La clé Google est restée sur le PC : la session du PC les regardera au moment de la bascule.

PK depuis la ligne de départ, côté dans le sens de la course.

| PK | Côté | Question |
|---|---|---|
| −85 et −75 | droite | Bord de l'enrobé caché par des aiguilles de pin : à 50 cm près. |
| 115 | droite | Le débouché du chemin est-il revêtu sur quelques mètres ? |
| 141 | gauche | Bout du parapet du pont d'Orgnon : où finit l'enrobé ? |
| 950 à 1010 | gauche | Portail de Notre-Dame d'Orgnon : porte fermée ou ouverte le jour de la course ? |
| 1430 à 1440 | droite | Bande grise à gros grain de 25 cm au-delà de notre bord : vieil enrobé ou gravier ? |
| 2302 à 2308 | droite | Aire claire qui prolonge la route : enrobé ou gravier ? |
| 2985 à 3000 | droite | Y a-t-il une bande de béton roulante au bord de l'enrobé ? |
| 3138 à 3153 | gauche | Bord caché par la végétation, avant et sur le troisième pont. |
| 3360, 3385 à 3400 | droite, gauche | Limite entre l'enrobé et le gravier de l'aire. |
| 4385 à 4405 | droite | Limite entre l'enrobé et le gravier. |
| 4650 à 4820 | gauche | Caniveau en béton : nous l'avons laissé hors de l'enrobé. |
| 4987, 5070 à 5080 | gauche | Bord de l'enrobé dans l'ombre. |
| 5027 à 5035 | droite | Enrobé ou gravier au bord ? |
| 5215 à 5245 | gauche | Îlot de l'épingle : gros chêne à placer (vu, pas mesuré). |
| 5859 | les deux | Ligne d'arrivée : aucune peinture vue au sol. |
| 6132 à 6157 | les deux | Le stop n'est visible sur aucune vidéo : place des panneaux supposée. |

Pour chaque point : si Street View donne raison au modèle, ne rien changer. Pour un objet, corriger dans
`data/reference/releve_permanent.json`, relancer `python scripts/mobilier_releve.py`, puis les étapes 09 et 16.

Pour un bord de route : une différence de moins de 50 cm sur quelques mètres se note seulement ici, elle sera corrigée plus tard. Une
différence plus grande se corrige dans `data/reference/bords_corrections.json`, mais les parois, le sol et les plantes sont calés sur les bords :
il faut alors refaire tout ce que liste `REPRISE.md` (« Après une correction de bord »), avec les photos 360° et le laser, donc plutôt
dans une session du cloud.
