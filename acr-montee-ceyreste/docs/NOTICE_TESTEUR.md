# Montée historique de Ceyreste — notice du testeur

Une spéciale de 3 km pour **Assetto Corsa Rally**, en **solo** (Essai libre) : la D3 de Ceyreste (Bouches-du-Rhône), du carrefour du Plan de Masse vers le Grand Caunet, asphalte, huit épingles. Reconstituée d'après les données publiques de l'IGN et l'imagerie de rue libre Panoramax. **Première version jamais vue en jeu : vos retours servent à la corriger.**

## 1. Avant d'installer

- Avoir le jeu (Steam), **en version 0.6 (build 25170642)**. Le fichier `paquet.json` donne la version visée ; l'installation refuse une autre version. Ne pas la forcer : une mise à jour du jeu demande un nouveau paquet.
- Mode **solo, hors ligne** seulement. Ce mod n'est pas fait pour le jeu en ligne, et ne touche ni aux protections ni à l'anti-triche du jeu.
- Fermer le jeu. Passer Steam **hors ligne** (sinon une mise à jour automatique peut tout casser).
- **Autres mods de spéciales** : ce paquet livre les tables du menu du jeu (fichier `zz_acrxs_ceyreste_table_9_P`). Un seul mod de ce genre est pris en compte à la fois. Les spéciales des autres (BioBio, Thiérache, Grand Caunet…) disparaissent donc du menu tant que la montée est installée. Rien ne casse, et la désinstallation les rend. L'installateur vous les signale.
- Environ 1 à 3 Go libres sur le disque du jeu.

## 2. Installer, trouver la spéciale

1. Décompresser l'archive où vous voulez (garder ce dossier : il sert aussi à désinstaller).
2. Double-cliquer **`INSTALLER.cmd`**, répondre `o`. Il trouve le jeu tout seul, vérifie sa version, met de côté tout fichier qu'il remplacerait, copie 9 fichiers dans `…\Assetto Corsa Rally\acr\Content\Paks\~mods`, contrôle leurs empreintes, puis affiche « INSTALLÉ ». Si le jeu n'est pas trouvé : `INSTALLER.cmd -Jeu "D:\…\steamapps\common\Assetto Corsa Rally"`.
3. Dans le jeu : **Essai libre → lieu Alsace (France) → « Montée historique de Ceyreste »**.
4. Réglages pour l'essai : option **« Adhérence de départ » sur Optimale**, météo par défaut, voiture asphalte de votre choix.

## 3. Revenir en arrière

Jeu fermé, double-cliquer **`DESINSTALLER.cmd`** : il retire les 9 fichiers et remet ce qui avait été mis de côté. Le jeu redevient celui d'avant. Dernier recours : supprimer à la main les fichiers `zz_acrxs_ceyreste_*` et `zz_cey_cey_P.*` de `Paks\~mods`. La vérification de l'intégrité des fichiers par Steam ne retire pas le dossier `~mods`.

## 4. Quoi regarder (dans l'ordre)

1. La spéciale se charge, la voiture est **sur la route**, au départ (carrefour, abribus, panneaux).
2. Le chrono part, l'intermédiaire (vers le km 1,5) et l'arrivée (km 3,0) sont pris ; la zone d'arrêt est vers le km 3,7.
3. Les **notes du copilote**, surtout dans les épingles (km 0,9, 1,5, 2,15, 2,95) : bon sens, bon moment.
4. **Murs invisibles, trous** dans le sol, voiture qui tombe ou qui bute sur rien.
5. **Tenue de route** : adhérence, sensation de la chaussée (un léger relief est volontaire), comparée à Munster (Alsace) si vous la connaissez.
6. Décor : maisons et murs du départ, végétation qui **disparaît ou change** en s'approchant, arbres dans la route, relief lointain, lumière.
7. **Fluidité** : saccades, images par seconde (zone du départ et épingles).

## 5. Ce qu'il faut renvoyer

- Une **vidéo de toute la montée** (ou à défaut des captures d'écran), avec pour chaque défaut : **le km affiché** (ou le temps du chrono), **le côté**, et ce qui ne va pas.
- Votre **carte graphique**, la qualité graphique choisie et les images par seconde observées.
- Les fichiers `paquet.json` et `installation.json` de ce dossier (version du paquet et ce qui a été installé).
- En cas d'échec de l'installation : une capture de la fenêtre noire complète.

Ne partagez pas ce paquet en ligne : c'est un essai privé. Données IGN et Panoramax sous Licence Ouverte Etalab 2.0 ; outils ACR Extra Stages (MIT / Apache-2.0).
