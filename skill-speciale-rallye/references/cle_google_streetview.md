# Clé Google Street View : mode d'emploi pas à pas

À faire **une seule fois**, par le directeur lui-même : environ 15 minutes. Claude ne peut pas le faire à votre place, car il faut votre compte Google et une carte bancaire.

Avec la clé, `releve_streetview.py` télécharge seul les images de rue de chaque spéciale.

## Combien ça coûte

- **En pratique : 0 €.** Google offre chaque mois un quota d'images gratuit, de l'ordre de 10 000 (à vérifier sur la page des tarifs de Google Maps Platform). Une spéciale en demande au plus 500 (trois vues par position depuis le 27/11/2026, plafond de `releve_streetview.py`).
- Google demande quand même une carte bancaire pour ouvrir la facturation.
- L'**étape 7** pose un plafond. Au-delà, Google refuse les requêtes au lieu de les facturer : aucune surprise possible.

## Les étapes

Les noms des menus peuvent varier un peu selon les mises à jour de Google. S'il manque un bouton, utilisez la barre de recherche en haut de la console : tapez le nom de l'écran voulu, par exemple « Identifiants » ou « Facturation ».

1. **Ouvrir la console.**
   - Allez sur <https://console.cloud.google.com> et connectez-vous avec votre compte Google habituel.
   - À la première visite, acceptez les conditions d'utilisation.
2. **Créer un projet.**
   - En haut à gauche, cliquez sur le sélecteur de projet, puis sur **Nouveau projet**.
   - Nommez-le `releve-speciales`, puis cliquez sur **Créer**.
   - Vérifiez qu'il est bien sélectionné en haut de la page.
3. **Activer la facturation.**
   - Menu ☰ → **Facturation** → **Associer un compte de facturation** (ou **Gérer les comptes de facturation** → **Créer un compte**).
   - Saisissez pays, adresse et carte, puis associez ce compte au projet `releve-speciales`.
   - Si Google propose un « essai gratuit » avec un crédit offert, vous pouvez l'accepter.
4. **Activer l'API.**
   - Menu ☰ → **API et services** → **Bibliothèque**.
   - Cherchez **Street View Static API**, ouvrez-la, puis cliquez sur **Activer**.
   - Si un assistant « Google Maps Platform » s'ouvre et affiche une clé, notez-la, puis passez à l'étape 6.
5. **Créer la clé.**
   - Menu ☰ → **API et services** → **Identifiants** → **+ Créer des identifiants** → **Clé API**.
   - Copiez-la. Elle commence par `AIza` et fait 39 caractères.
6. **Restreindre la clé** (pour qu'elle ne serve qu'à ça).
   - Dans **Identifiants**, cliquez sur le nom de la clé.
   - Sous **Restrictions relatives aux API**, cochez **Restreindre la clé**, puis sélectionnez **Street View Static API**.
   - Cliquez sur **Enregistrer**.
7. **Poser un plafond** (aucune facture possible).
   - Menu ☰ → **API et services** → **API et services activés** → **Street View Static API** → onglet **Quotas**.
   - Sur la ligne des requêtes par jour, cliquez sur le crayon et mettez **500**, puis enregistrez.
   - En plus, vous pouvez créer une alerte : **Facturation** → **Budgets et alertes** → budget de **1 €**. Vous recevrez un e-mail si un centime est un jour dépensé.
8. **Donner la clé au PC.**
   - Dans l'explorateur Windows, ouvrez le dossier `projets\python\skill-speciale-rallye\scripts`.
   - **Double-cliquez sur `configurer_cle_google.cmd`** (icône d'engrenage, type « Script de commandes Windows »). N'ouvrez pas le `.ps1` directement : Windows bloque les scripts PowerShell par défaut, et la fenêtre se fermait aussitôt.
   - Si Windows affiche « Windows a protégé votre ordinateur », cliquez sur **Informations complémentaires**, puis **Exécuter quand même**.
   - Collez la clé quand le script la demande. Elle ne s'affiche pas pendant la saisie : c'est normal.
   - Il doit afficher **« C'EST BON »**.
   - Sinon, il dit quelle étape revoir. Après une correction dans la console, attendez 2 à 5 minutes avant de relancer.

## Ensuite

- Rien d'autre à faire : à chaque nouvelle spéciale, l'étape 4 du skill prend la clé toute seule.
- La clé est enregistrée dans `%USERPROFILE%\.cle_google_streetview.txt`, hors de tout dépôt.
- **Ne la collez jamais dans la conversation avec Claude** : elle resterait dans l'historique.
- Pour l'effacer de ce PC : `configurer_cle_google.ps1 -Effacer`.
- Pour la désactiver chez Google : console → **Identifiants** → corbeille.
- **Usage** : les images servent de référence pour les relevés. Elles restent dans `<id>_streetview/` et ne sont ni diffusées ni mises dans le mod.
