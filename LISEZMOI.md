# Tableau de bord Tam Tam PF (sensibilisation 360)

Appli Android (WebView) sur le modèle de l'appli PAAF Clubs Filles, alimentée directement par Kobo.

## Comment les données arrivent
1. Chaque heure, le robot « Données Kobo vers l'appli » (onglet Actions) lit les fiches du formulaire Kobo.
2. Il recalcule les totaux âge × sexe, les APC (facteurs dans `config/parametres.json` : Jadelle 3,8, Implanon 2,5…), les incohérences et l'audience radio (affichée à part, jamais additionnée).
3. Il ajoute les cibles de `config/cibles_organisation.csv` et `config/cibles_province.csv`.
4. Il chiffre le tout avec le mot de passe de l'équipe et dépose `donnees/donnees.enc` (seulement si quelque chose a changé).
5. L'appli télécharge ce fichier à l'ouverture (ou bouton Actualiser), demande le mot de passe et le déchiffre. Sans connexion, elle garde la dernière copie.

Le jeton Kobo reste dans les secrets GitHub : il n'est jamais dans l'appli ni dans le dépôt. Le dépôt est public, mais sans le mot de passe le fichier de données est illisible (même montage que PAAF).

## Mise en route (une seule fois)
Settings > Secrets and variables > Actions > **Secrets** > New repository secret :
- `KOBO_TOKEN` : clé API Kobo (Kobo > Paramètres du compte > Sécurité > Clé API) ;
- `KOBO_UID` : identifiant du projet Kobo (dans l'adresse `…/#/forms/XXXX/summary`, la partie XXXX) ;
- `TTPF_MOT_DE_PASSE` : mot de passe de l'équipe, 8 caractères minimum.

Si votre compte Kobo est sur le serveur européen, ajoutez dans l'onglet **Variables** : `KOBO_SERVER` = `https://eu.kobotoolbox.org`.

Puis Actions > « Données Kobo vers l'appli » > Run workflow. Sans `KOBO_TOKEN`, le robot publie les 180 fiches fictives (mode démonstration).

## Au quotidien
- Cibles et dates : modifier les fichiers du dossier `config/` directement sur GitHub (crayon ✎ puis Commit). Le robot repart tout seul.
- Seules les fiches approuvées dans Kobo comptent par défaut (case à décocher dans les filtres de l'appli pour les chiffres provisoires). Les fiches « Non approuvée » sont toujours exclues.
- L'APK est recompilé à chaque modification de l'appli (Actions > Compiler l'APK) ; le lien permanent : Releases > dernière version > Tam-Tam-PF.apk.
