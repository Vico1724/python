# Texte de la tâche planifiée de reprise

À l'étape 0, la session crée une tâche planifiée horaire `reprise-speciale-<id>` (cron `7 * * * *`). Son `prompt` est le texte entre les deux lignes ci-dessous, avec `<id>` et `<projet>` remplacés par leurs valeurs. `<projet>` est le chemin complet de `acr-<id>`.

Pourquoi une tâche toutes les heures : quand une session atteint la limite des 5 heures, ou si l'application est relancée, la tâche suivante reprend le travail là où `REPRISE.md` l'a laissé. Tant que la limite n'est pas levée, les tentatives échouent sans dommage, et la première qui passe reprend. La tâche ne tourne que si l'application Claude est ouverte : si elle est fermée, elle part au lancement suivant.

---

Utilise le skill speciale-rallye. Tu reprends, en mode autonome, la fabrication de la spéciale `<id>` dans le projet `<projet>`.

1. Lis `<projet>\REPRISE.md`.
   - Si son statut est `TERMINÉ` ou `BLOQUE`, désactive la tâche planifiée `reprise-speciale-<id>` (outil `update_scheduled_task`, `enabled: false`) et arrête-toi sans rien faire d'autre.
2. Lis `<projet>\VERROU.json`.
   - Si `attendre_jusqu_a` est dans le futur, une autre session travaille ou un calcul tourne : arrête-toi sans rien faire.
   - Sinon, écris-y ta session, l'heure et `attendre_jusqu_a` = maintenant + 20 minutes.
3. Lis `<projet>\DECISIONS.md` et les dernières lignes des journaux cités dans `REPRISE.md`.
   - Si un calcul en arrière-plan s'est terminé depuis, lis seulement son bilan (motifs `FIN`, `FAIL`, `ÉCHEC`, `Traceback`, `RELECTURE`, `INSTALLÉ`).
   - Si un calcul semble interrompu (journal sans `FIN` et plus modifié depuis plus de 30 minutes), relance-le.
4. Continue le déroulé du skill à partir de la commande suivante notée dans `REPRISE.md`, sans rien demander au directeur.
   - Respecte les règles du mode autonome : choix par défaut notés dans `DECISIONS.md`, installation automatique avec `installer_auto.ps1`, aucun commit, rien hors des dossiers de la spéciale.
   - Respecte aussi le budget des modèles : agents Sonnet 5.5 ou Opus 5.5 en intensité moyenne pour les relevés.
5. Après chaque étape, mets à jour `REPRISE.md` (étape, commande suivante) et `VERROU.json`.
6. Quand la version est installée et `RAPPORT.md` écrit, passe `REPRISE.md` à `TERMINÉ` et désactive la tâche planifiée.
   - Si la même erreur revient deux fois, passe `REPRISE.md` à `BLOQUE` avec la raison, désactive la tâche et arrête-toi.

---
