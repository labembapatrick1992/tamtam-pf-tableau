# Tableau de bord Tam Tam PF (sensibilisation 360)

Appli Android (WebView) et page web, sur le modèle de l'appli PAAF Clubs Filles.

- `app/src/main/assets/index.html` : le tableau de bord (onglets, filtres, jauges vers les cibles).
- Audience radio (formulaire v7 : radio_estimee, radio_audience) : affichée à part, jamais additionnée aux participations.
- Données : la Google Sheet synchronisée avec Kobo, publiée par le script Apps Script (`doGet`) en application web protégée par le mot de passe de l'équipe.
- `config.js` : adresse de l'application web. Vide = maquette avec 180 fiches fictives (`donnees.json`).
- L'APK est compilé par GitHub Actions à chaque modification (onglet Actions, puis Releases).

## Mise en route
1. Dans la Google Sheet : menu Tableau de bord > Définir le mot de passe de l'appli.
2. Extensions > Apps Script > Déployer > Nouveau déploiement > Application web ; Exécuter en tant que : moi ; Accès : tout le monde. Copier l'URL `…/exec`.
3. Dans ce dépôt : Settings > Secrets and variables > Actions > Variables > New repository variable `TTPF_DATA_URL` = l'URL copiée.
4. Onglet Actions > Compiler l'APK > Run workflow. L'APK apparaît dans Releases.
