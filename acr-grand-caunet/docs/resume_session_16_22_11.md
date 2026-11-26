# Résumé de la session du 16 au 22/11/2026 (builds 18 à 25, puis La Sainte Baume)

Sources :
- la transcription `68318ce1-…jsonl`, qui va du 16/11 à 19 h 21 au 20/11 à 0 h 54 : messages du directeur et réponses finales seulement ;
- `git log` depuis le 15/11 ;
- les `docs/14` à `docs/24` ;
- les mémoires `…projets-python\memory` et `Z--Projet-sainte-baume\memory` (le dossier `…projets\memory` est vide) ;
- les fichiers `acr-sainte-baume/REPRISE.md` et `DECISIONS.md`.

Ce que les sessions liées ont fait après le 20/11 vient de ces mémoires et documents, pas de la transcription.

## 1. Consignes et décisions du directeur

### Toujours valables (façon de travailler)

- **Règles permanentes**, rappelées à chaque reprise :
  - ne jamais modifier les archives d'origine du jeu ;
  - essais avec Steam hors ligne ;
  - installer uniquement jeu fermé ; le 19/11, l'assistant a refusé d'installer parce que `acr.exe` tournait encore ;
  - demander l'accord avant toute installation de logiciel ;
  - tout échanger en français ;
  - garder l'adresse mail du directeur privée.
- **Commits** : faits avec `git -c user.name=Claude -c user.email=noreply@anthropic.com`, terminés par la ligne Co-Authored-By. On ne commite que les fichiers du projet concerné. Committer des fichiers partagés avec une autre session (le skill) revient au directeur.
- **Priorité des constructions** :
  - « Met le en priorité moyenne » (16/11), c'est-à-dire la priorité normale de Windows ;
  - plus tard, sur La Sainte Baume, il a demandé le maximum des ressources du PC : un surveillant remet l'arbre de processus en priorité haute ;
  - il faut garder plus de 30 Go libres sur C:.
- **Travail en parallèle** : il délègue volontiers à d'autres sessions.
  - Le retour d'expérience et le skill (17/11) sont partis dans une autre session.
  - Le 19/11 : « dans une autre discussion et toujours en optimisant si besoin modèle et agent », pour l'étude des triangles.
- **Sur une question fermée, il répond court** (« Oui, lance A », « Mesure d'abord », « Essai de réglage », « Oui, garde-la »). Il attend qu'on lui propose une seule décision à la fois.
- **Les chiffres font foi.**
  - « Je ne saurais dire, que disent les chiffres de l'essai » (19/11).
  - Il conteste une conclusion trop forte : « Qu'est-ce qui te fait mettre le nombre de triangles hors de cause ? Pour moi, aux commandes, la différence de grip est marquée. »
- **Toucher au minimum.**
  - « Reprends l'état des arbres au build 18 et corrige le souci des murs le long de la zone de départ uniquement » (17/11, après avoir appris que la règle des murs s'appliquait à toute la spéciale).
  - Il faut dire clairement la portée d'un changement.
- **Le terrain réel fait foi.**
  - Il fournit des photos Street View. Il faut relire la vidéo de reconnaissance avant d'inventer un ouvrage : c'est l'épisode du « bloc béton » du PK 6 091, qui n'existait pas.
  - Il faut lire ses captures dans l'ordre : c'est l'erreur commise sur le commissaire du STOP le 18/11.
- **Personnages** : utiliser ceux du jeu, jamais en créer (mémoire du 14/11, toujours appliquée).
- **Autonomie** : le 25/11, pour les essais de grip, il a dit de continuer sans lui et de relancer seul après un blocage. Il faut remettre la boîte de vitesses en manuel à la fin. Ne jamais envoyer Échap par programme.

### Choix techniques décidés

- **16/11** : retirer la plupart des débris et ajouter des traces de pneus. Le 16/11 à 23 h 57 : « au niveau des effets au sol, on est bien ».
- **17/11 à 0 h 50** : « un parc d'assistance très réduit et sommaire », sur la route avant la spéciale si besoin. Le 17/11 à 10 h 35, il le veut sur le parking à côté du départ, et non à moitié dessus.
- **17/11** : intégrer les commissaires animés (méthode B) et préparer un skill qui crée une spéciale d'un trait.
  - Les personnages et le parc y sont optionnels.
  - Le skill va chercher lui-même des images Street View.
  - Il ne doit pas produire de reliefs lointains « en pâte à modeler ».
  - Il doit être calibré sur ce projet, pour économiser les tokens.
- **17/11 à 18 h 02** : la spéciale dans **son propre rallye**, plus au pays de Galles.
  - 18 h 24 : prendre les logos du roadbook.
  - 23 h 18 : prendre ensuite la plaque `saintebaume26.webp`, sans le rond blanc et en meilleure qualité.
  - Elle sert de logo au menu ; le 18/11, il a donné son feu vert pour la plaque sur la voiture.
- **17/11 à 20 h 19** : « passe la météo à Alsace ». Le 17/11 à 23 h 18 : feu vert pour Alsace et 30 °C de référence.
- **18/11** (dans une autre session) : **mode copie**. Chaque spéciale a sa propre copie de Hafren South (`AcrXsGrandCaunet`), après un essai où Hafren Sud inverse faisait apparaître la voiture sous la carte.
- **18/11** : pour La Sainte Baume, « la spéciale en un seul bout » (16,802 km, pas de découpage en deux).
- **18/11** : au PK 6 091, retirer le bloc et ne garder que le parapet, avec sa pente au début.
- **20/11 à 0 h 50** : « Oui, garde-la ». La **gomme de ligne de Munster/Hafren** (`SkidIntensity` de 0,2 à 0,8 selon le rayon, médiane d'environ 0,25) devient le réglage par défaut dans `scripts/09_export_stage_ir.py`.
- **26/11** : « Oui, étends-le ». Le **micro-relief de 3,3 mm** sur l'enrobé physique est gardé et intégré à `4_construire.ps1 -Relief` (docs/24 § 24.16).

### Ce qu'il faut éviter (conclusions validées)

- Ne pas « gonfler » l'adhérence de la chaussée, ni réduire le dévers, pour masquer le sous-virage. Le tracé et le dévers sont fidèles au LiDAR (docs/23 § 23.13).
- Ne pas densifier le maillage de l'asphalte : cela ne change rien, même au pas de Munster.
- Ne pas étendre une règle de décor à toute la spéciale sans le dire.
- Ne pas mettre à l'échelle l'écart gallois du commissaire du STOP. Il joue une séquence animée relative à son acteur.

## 2. Version par version

| Build | Date | Contenu | Vu en jeu / retour du directeur |
|---|---|---|---|
| 18 | 16/11, 23 h | Feuilles mortes de 5 837 à 0 ; débris de 141 à 63 « taches » ; traces de pneus de 10 à 39 ; météo MonteCarlo au lieu de Wales (la spéciale affichait 4 °C) | Sol : « on est bien ». Encore du sous-virage ; une température modifiée n'apporte guère de grip. Bugs de la zone de départ (mur mal raccordé, arbre dans un mur). Il demande le parc et les commissaires animés |
| 19 | 17/11, 3 h | Vraie ligne idéale de course (avant, c'était l'axe) ; humidité du niveau de 0,1 à 0 ; officiels de départ et d'arrivée (méthode B) ; parc minimal au PK −47 ; 49 arbres écartés des murs ; bilan `docs/17` et brouillon du skill | Tenue « un peu mieux », à accentuer. Parc à moitié sur le parking. Officiel absent. Branches à travers le mur |
| 20 | 17/11, 13 h | Officiels rangés dans le carré de grille qui couvre toute la carte ; parc au milieu du parking ; râtelier de pneus (pneus flottants) enfoui ; ligne idéale sur toute la largeur et plus gommée ; houppiers écartés des murs, mais sur toute la spéciale. Conseil : régler « Adhérence de départ » sur Optimale | Question sur les arbres, puis demande de revenir aux arbres du build 18 hors du départ |
| 21 | 17/11, 16 h | Arbres identiques au build 18 au-delà du PK +30 ; règles des murs limitées au départ | Pas d'essai séparé |
| 22 | 17/11, 20 h | Rallye propre « Sainte Baume Rallye » : drapeau français, plaque tirée du roadbook, fond aérien. Pays de Galles réduit à Hafren Sud inverse. Étude `docs/18` (asphalte non réglable) et `docs/19` | Essai (captures `Essaiev22`) : commissaires et public mal placés, mur manquant, bande blanche vers le portail |
| 23 | 17/11, 21 h | Météo Alsace, `OptimalAirTemperature` 30 °C ; seul le conteneur des tables change | Feu vert donné après coup |
| 24 | 18/11, 1 h 52 | Six groupes de foule de l'arrivée supprimés ; officiels à 0,6 m au moins hors chaussée ; mur prolongé jusqu'au monolithe ; rampe en béton gris beige ; logo officiel `saintebaume26` nettoyé (485 × 218) | Vu en copie le 18/11 : bug au parapet du PK 6,1 ; commissaire du STOP à « axer » et qui flotte |
| 25 | 18/11, 19 h 50 (non commité) | Mode copie ; plaques sur la voiture (`DT_StickersTrackLogos`, à dôme 800 × 351 et large 800 × 240) ; parapet du PK 6 091 sans bloc, avec sa pente ; commissaire du STOP à l'écart gallois exact (3,28 m), pieds au sol | Jamais commenté pour lui-même. Il a servi aux essais de télémétrie du 19/11 |

**Enquête sur le grip** (19-20/11, `docs/22` et `docs/23`, non commités)

Télémétrie Munster contre Grand Caunet :
- l'adhérence maximale est identique ;
- il faut 20 à 30 % de braquage en plus, et l'avant plafonne vers 7° de dérive.

Pistes écartées une à une :
- **triangles** : la route a été densifiée 25 fois (`sol_jeu_densifie_A`) puis 81 fois au pas de Munster (`…_A9`), sans effet ;
- **réglage de la voiture** : 24 psi et barres antiroulis, sans effet ;
- **gomme des pneus** : Medium, sans effet ;
- **gomme de la ligne** : sans effet, mais elle a été gardée ;
- **température des pneus**.

L'essai de contrôle sur la Mossig se comporte comme Munster. Conclusion : le Grand Caunet est une vraie route rapide, à longues courbes relevées (36 % du temps au-delà de 0,9 g), qui tient l'avant à sa limite. Le comportement est donc réaliste. Il n'y a rien à corriger pour la fidélité ; les leviers sont le pilotage et le réglage.

**Après la transcription** (docs/24, sessions Sainte Baume du 24 au 26/11) :
- Thiérache 2.1 : gomme de ligne à 0 et météo Wales à 5 °C essayées, sans gain. La température des pneus est hors de cause.
- Essais au pilote automatique : même pneu et même retour de force partout. La seule différence est que Munster est bosselée.
- D'où le micro-relief de 3,3 mm, gardé.

**La Sainte Baume (ES 8, 16,802 km)** : commit 02febce du 22/11 (cycle 3) avec la mise à jour du skill.
- Créée par le skill dans `acr-sainte-baume`, ajoutée au même rallye.
- Elle n'a pas de vidéo de reconnaissance : la vidéo de course, le LiDAR et Street View la remplacent.
- Personnages placés d'après la vidéo ; pas de parc d'assistance.
- Versions installées de la v1 (19/11) à la v8 (26/11).
- Les cycles 4 à 8 (fluidité, végétation, tapis de garrigue, imposteurs) ne sont ni commités ni poussés.

## 3. État actuel

**Installé dans `~mods`** (mémoire du 26/11) :
- **Grand Caunet** : `sol_jeu_rugosite_33`, c'est-à-dire le build 25, la gomme de Munster et le micro-relief. La route lisse reste dans `dist\sol_jeu_gomme_munster`, qui était la version installée à la fin de la transcription, le 20/11.
- **La Sainte Baume** : `sainte_baume_v8_relief`.
- Un essai **« La Sainte Baume (Munster) »** par greffe (25/11), jamais vu en jeu.
- Le jeu est en 0.6 (build 25170642). La 0.7, sortie le 19/11, n'est pas installée, et Steam est réglé en « mise à jour au lancement ». Si le jeu passe en 0.7, il faudra refaire la table de menu, l'usmap et les mesures.

**Git** : branche `sainte-baume`, dernier commit 02febce. Non commités :
- côté Grand Caunet : le build 25, les patches 0009 et 0010, `plaques_voiture.py` et les plaques, `docs/20` et `docs/22` à `docs/24`, `rugosite_chaussee.py`, la gomme dans `09_export` ;
- côté skill : `hote_munster/` ;
- côté Sainte Baume : les cycles 4 à 8.

**En suspens ou à vérifier en jeu** :
- **Build 25** : le commissaire du STOP (part de l'axe puis s'écarte à gauche), le parapet du PK 6 091 et les plaques sur la voiture.
- **Personnages** : les officiels sont chargés depuis le build 20. Le public de l'arrivée est réduit depuis le build 24 ; il faut confirmer qu'il suffit.
- **Parc d'assistance** : réduit et sur le parking depuis le build 20. Le directeur ne l'a plus commenté depuis.
- **Débris** : jugés bons au build 18.
- **Zone de départ** : mur jusqu'au monolithe, rampe et arbres (builds 21 et 24), pas revus en jeu.
- **Menu** : la carte et l'image de la spéciale sont encore celles de Hafren Sud, et seul l'Essai libre est proposé.
- **Documents en retard** : `README.md`, `docs/06` et `pc/LISEZMOI.md`.
- **Micro-relief** : à juger au volant, sinon passer à `-Relief 2.5`.

## 4. Sessions liées

- **Retour d'expérience et skill « spéciale de rallye »** (retex-skill, `local_3c244f9a`).
  - Elle a écrit `docs/17` et le skill `skill-speciale-rallye/` (`SKILL.md`, `references/valeurs_calibrees.md`, `pieges.md`, `generalisations.md`, `scripts/creer_speciale.py`, `releve_streetview.py`, `installer_auto.ps1`).
  - Sans clé Google, elle n'a trouvé que 5 images Street View sur 94. Elle propose Chrome ou une clé saisie par le directeur (`cle_google_streetview.md`).
  - Le skill a été mis à jour avec le mode copie validé en jeu, et commité le 22/11 avec La Sainte Baume.
- **Deuxième spéciale dans le Sainte Baume Rallye** (coexistence des spéciales, `local_96e2b23f`).
  - Elle a écrit `docs/20` et mis en place le mode copie (`ajout_copie.ps1`, patch 0009).
  - Essai réussi le 18/11 : le Grand Caunet sur sa copie, Hafren South dans les deux sens et BioBio fonctionnent.
- **Étude de Munster comme hôte** (`local_c83346c9`, `docs/21`).
  - Elle déconseille Munster : de 10 à 13 jours de travail, aucune cellule de décor équivalente, et pas de gain physique.
  - Le directeur a quand même voulu une base Munster le 25/11. Une session l'a faite par greffe (`skill-speciale-rallye/hote_munster/`, patch 0011), sans essai en jeu à ce jour.
- **Triangles de l'asphalte et grip** (`local_e9752663`).
  - Elle a écrit `docs/22`.
  - Elle a fait l'enregistreur de télémétrie `Z:\acrxs\construction\telemetrie` (Rust, `stage-validate.exe`, scripts `essai_*.ps1`). Il a ensuite été complété : pneus, retour de force, pilote automatique.
- **Sessions La Sainte Baume** (CLI `c423596d` et desktop `b0e42de5`). Elles ont produit :
  - le projet `acr-sainte-baume` (REPRISE, RAPPORT et DECISIONS 1 à 73) ;
  - l'analyse de Thiérache 2.1 (`docs/24`, lecture seule, licence CC BY-NC-ND) ;
  - le tri d'`acrxs` du 25/11, fait avec l'accord du directeur.
  - Le projet abandonné `acr-sainte-baume-1`, découpé en deux, reste sur le disque.
