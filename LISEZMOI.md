# Tableau de bord Tam Tam PF (sensibilisation 360)

Appli Android (WebView) sur le modèle de l'appli PAAF Clubs Filles, alimentée directement par Kobo.

## Comment les données arrivent
1. Chaque heure, le robot « Données Kobo vers l'appli » (onglet Actions) lit les fiches du formulaire Kobo.
2. Il recalcule les totaux âge × sexe, les APC (facteurs dans `config/parametres.json` : Jadelle 3,8, Implanon 2,5…), les incohérences et l'audience radio (affichée à part, jamais additionnée).
3. Il ajoute les cibles de `config/cibles_organisation.csv` (par organisation et par volet) et les engagements de `config/engagements.csv`.
4. Il chiffre le tout avec le mot de passe de l'équipe et dépose `donnees/donnees.enc` (seulement si quelque chose a changé).
5. L'appli télécharge ce fichier à l'ouverture (ou bouton Actualiser), demande le mot de passe et le déchiffre. Sans connexion, elle garde la dernière copie.

Le jeton Kobo reste dans les secrets GitHub : il n'est jamais dans l'appli ni dans le dépôt. Le dépôt est public, mais sans le mot de passe le fichier de données est illisible (même montage que PAAF).

## Mise en route (une seule fois)
Settings > Secrets and variables > Actions > **Secrets** > New repository secret :
- `KOBO_TOKEN` : clé API Kobo (Kobo > Paramètres du compte > Sécurité > Clé API) ;
- `KOBO_UID` : identifiant du projet Kobo (dans l'adresse `…/#/forms/XXXX/summary`, la partie XXXX) ;
- `TTPF_MOT_DE_PASSE` : mot de passe de l'équipe, 8 caractères minimum.

- `KOBO_UID_PLANIF` (facultatif) : identifiant du projet Kobo « Planification des activités ».

Si votre compte Kobo est sur le serveur européen, ajoutez dans l'onglet **Variables** : `KOBO_SERVER` = `https://eu.kobotoolbox.org`.

Puis Actions > « Données Kobo vers l'appli » > Run workflow. Sans `KOBO_TOKEN`, le robot publie les 180 fiches fictives (mode démonstration).

## Au quotidien
- Cibles et dates : modifier les fichiers du dossier `config/` directement sur GitHub (crayon ✎ puis Commit). Le robot repart tout seul.
- Seules les fiches approuvées dans Kobo comptent par défaut (case à décocher dans les filtres de l'appli pour les chiffres provisoires). Les fiches « Non approuvée » sont toujours exclues.
- L'APK est recompilé à chaque modification de l'appli (Actions > Compiler l'APK) ; le lien permanent : Releases > dernière version > Tam-Tam-PF.apk.

## Planification des activités (version 1.4)
- Formulaire Kobo **« Planification des activités »** (XLSForm `Planification_activites_TamTamPF_XLSForm_v1.xlsx`) : une fiche par activité prévue, avant qu'elle ait lieu (organisation, date prévue, titre, lieu jusqu'au site, personnes impliquées). Chaque activité reçoit un code `P-xxxxxxxx`.
- La fiche de sensibilisation **v8** ajoute la question « Activité planifiée correspondante » (`select_one_from_file activites_planifiees.csv`), filtrée sur l'organisation et le volet, avec le choix « Activité non planifiée ».
- Chaque heure, le robot lit le projet Planification (`KOBO_UID_PLANIF`), dépose la liste à jour `activites_planifiees.csv` dans le projet de la fiche puis la redéploie (seulement si la liste a changé). Si la fiche a un brouillon non déployé dans Kobo, la liste est déposée mais pas redéployée : le journal du robot le signale.
- Onglet **Planification** de l'appli : activités planifiées, réalisées, planifiées non réalisées, à venir, taux de réalisation (réalisées ÷ échues), par semaine (lundi à dimanche, date prévue), par organisation, province et zone de santé. Une activité est réalisée dès qu'une fiche retenue la choisit ; non réalisée si sa date est passée sans fiche.
- Les données de planification (dont les noms des personnes impliquées) restent dans le fichier chiffré ; la liste déposée dans Kobo ne contient que la date, le titre et le site.

## Méthodes par sexe et module Diagnostic (version 1.5, fiche Kobo v10)
- Demande de la hiérarchie (09/12/2026). Fiche `Fiche_sensibilisation_360_TamTamPF_XLSForm_v10.xlsx` (version 2026120902).
- Offre des méthodes : les préservatifs gardent les cases F et M ; Implant, COC, POP, Depo-Provera, Sayana Press, Jadelle et Collier du cycle n'ont plus que les cases F 10-14, 15-19, 20-24. Les noms des champs restants ne changent pas.
- Nouveau module **Diagnostic** : test de grossesse (`diag_grossesse_f…`, F seulement) et test de syphilis (`diag_syphilis_f…` / `_m…`), nombre de personnes testées par tranche d'âge.
- Robot : colonnes `diag_*` ajoutées ; une case M remplie pour une méthode féminine (anciennes fiches) est signalée dans Qualité des données.
- Appli : onglet **Diagnostic** (totaux, âge × sexe, par organisation), tableau « Bénéficiaires par méthode, âge et sexe », tests dans les exports.

## Sud-Kivu et Tshikaji (version 1.6, fiche Kobo v11, Planification v2)
- Demande de la hiérarchie (11/12/2026). Province **Sud-Kivu** : villes Uvira (ZS Uvira) et Bukavu (ZS Ibanda, Kadutu, Bagira). Nouvelle organisation **CS/EICJ NTAMBUE SAINT BERNARD** (sigle NTAMBUE).
- **Tshikaji** n'est plus une ville : c'est une zone de santé de Kananga. Le robot rattache à Kananga les fiches plus anciennes qui avaient choisi la « ville » Tshikaji (`VILLES_CORRIGEES`).
- La question **Canal** ne concerne plus que le volet Tam Tam PF (choix de Laps) : dans l'appli, les activités Campagne 360° sans canal sont regroupées sous « Sans canal (Campagne 360°) ».
- Cibles provisoires : la nouvelle organisation reçoit la cible type (Kasaï-Central passe à 3 organisations) ; Sud-Kivu reste sans cible tant qu'aucune organisation n'y est rattachée.

## Thématiques = répartition du total (version 1.7, fiche Kobo v12)

- Dans chaque case âge × sexe, les 8 thématiques se partagent le total des personnes sensibilisées : chaque personne est comptée dans une seule thématique (demande du 11/12/2026).
- Fiche Kobo v12 : « Reste à répartir » affiché avant la dernière thématique, et la fiche ne peut pas être envoyée tant que la somme n'est pas égale au total.
- Robot : alerte « Somme des thématiques ≠ total sensibilisés (cases) » ; elle signale aussi les anciennes fiches remplies avec l'ancienne règle.
- Appli : tableau « Répartition par thématique, âge et sexe » dans l'onglet Sensibilisation, avec une ligne Écart si besoin.

## Code de l'activité = code de planification (version 1.8, fiche Kobo v13)

- Choix de Laps (11/12/2026) : toute activité doit être planifiée. La fiche v13 n'offre plus « Activité non planifiée » et `code_activite` reprend, en lecture seule, le code P-xxxxxxxx de l'activité choisie (`calculation = ${activite_planifiee}`). Le format SIGLE-AAAAMMJJ-NN est abandonné.
- Les noms de champs ne changent pas : le robot et l'appli fonctionnent sans modification. Le robot garde la ligne « non planifiée » dans le CSV pour les fiches v12 encore installées ; la v13 la filtre.
- Deux fiches pour la même activité planifiée ont le même code : elles sont traitées comme des doublons.

## Tranche 25 ans et plus et organisation AHDDIC (version 1.9, fiche Kobo v14, Planification v4)

- Choix de Laps (11/12/2026) : tranche **25 ans et plus** (suffixe `25p`) ajoutée après 20–24 ans dans tous les tableaux âge × sexe, avec les mêmes sexes que 20–24 (F seulement pour les méthodes féminines et le test de grossesse). Les tranches existantes ne changent pas.
- Robot : `AGES` gagne `25p` ; les fiches antérieures à la v14 comptent 0 dans cette tranche. Appli : colonne « 25 ans et + » partout où il y a une répartition par âge.
- Nouvelle organisation **AHDDIC** (volet Tam Tam PF, filtrée par volet seulement).

## Engagements spécifiques, test de VIH et filles mères (version 2.0, fiche Kobo v15)

- Choix de Laps (11/12/2026) : les cibles hors canevas (numérique de COSUS, dépistages IST/VIH, filles mères…) sont suivies à part, sous « Engagements spécifiques » (onglet Synthèse), et ne s'ajoutent jamais aux totaux ni aux taux.
- Fichier `config/engagements.csv` : `organisation, volet, engagement, cible, source, realise_hors_kobo, remarque`. `source` = un total de la fiche (ex. `diag_vih_total`, `diag_syphilis_total`, `filles_meres_total`) ou `hors_kobo` ; dans ce cas le réalisé se saisit à la main dans `realise_hors_kobo` et la cible reste annuelle. Modèle : `config/engagements_exemple.csv` (lignes fictives, non lues).
- Fiche v15 : test de VIH (âge × sexe) dans le module Diagnostic, et « dont filles mères » (F, ≤ filles sensibilisées de la même tranche) après le total des sensibilisés. Robot : groupes `diag_vih` et `filles_meres`, alerte si filles mères > sensibilisées.

## Cibles validées, dépistage IST/VIH, engagements et rapport mensuel (version 2.1, fiche Kobo v18)

- Cibles validées par Laps le 13/12/2026 (canevas remplis par les organisations), pour toute la campagne (01/12/2026 au 31/12/2027).
- `config/cibles_organisation.csv` : `organisation, volet, sensibilises, au_moins_1_methode, orientes_ssaaj, depistes_ist, depistes_vih`. Une ligne par organisation **et par volet** (FOTHAM en a deux). Case vide = pas de cible. **Pas de cible APC** : l'APC se calcule depuis les quantités distribuées. `config/cibles_province.csv` est supprimé : plus de cible par province (choix de Laps), donc pas de taux quand une province, une ville ou une zone est filtrée.
- Deux indicateurs communs avec jauge : **Dépistés IST** (test de syphilis + test des autres IST, fiche v16) et **Dépistés VIH**. Le taux ne compte que les fiches des organisations qui ont une cible.
- `config/engagements.csv` : `organisation, volet, type, engagement, cible, source, realise_hors_kobo, remarque`. `type` = `service` (panneau « Engagements spécifiques ») ou `public` (bloc « Publics spécifiques », déjà compté dans les sensibilisés). `source` = un champ de la fiche (`eng_counseling`, `filles_meres_total`, `diag_grossesse_total`…), `champ@eng_public_fotham=code` (sensibilisés des activités FOTHAM de ce public), `rapport:rap_…` (rapports mensuels) ou `hors_kobo`.
- Fiche v17 : module « Engagements spécifiques » (BENGI, CPJ Maniema, Elikia, FOTHAM). Fiche v18 : pour COSUS, « Type de saisie » = activité ou **rapport mensuel** (portée numérique, besoins, référés ayant atteint le service). Le robot met les rapports à part (`rapports`) : ils ne comptent jamais comme des activités ni dans la planification ; un seul rapport par organisation et par mois (le plus récent).

## Kalehe, Ville/Territoire (version 2.2, fiche Kobo v19, Planification v5)
- Demande de Laps (14/12/2026). Le territoire de **Kalehe** (Sud-Kivu) est ajouté à la liste des villes, avec ses 3 zones de santé : Kalehe, Minova et Bunyakiri.
- La question « Ville » s'appelle maintenant **« Ville/Territoire »** dans les deux fiches et dans le filtre de l'appli. Le nom du champ (`ville`) ne change pas : les anciennes fiches restent lues comme avant.
- Le robot lit les libellés dans Kobo : Kalehe et ses zones apparaissent d'elles-mêmes dès que la v19 est déployée.

## Sakania (fiche Kobo v21, Planification v7, classeur v12)
- Demande de Laps (30/12/2026). Le territoire de **Sakania** (Haut-Katanga) est ajouté à la liste Ville/Territoire, avec sa zone de santé Sakania (17 aires dans la pyramide sanitaire).
- L'appli lit les libellés dans Kobo : Sakania apparaît dans les filtres dès la première fiche envoyée. Seul le modèle du fichier de suivi Excel change dans le dépôt.

## Attendu à ce jour et organisations ayant soumis (version 2.3)
- Demandes de Laps (15/12/2026). La période par défaut couvre **toute la campagne** (01/12/2026 au 31/12/2027) ; les réglages déjà enregistrés sur les appareils sont remis à toute la campagne une fois.
- Chaque carte garde la cible de la période et ajoute une jauge **« Attendu à ce jour »** : cible de la campagne × jours de la période déjà écoulés (aujourd'hui compris) ÷ jours de la campagne. Code couleur : **en avance** à 110 % et plus, **dans les temps** de 90 à 110 %, **en retard** sous 90 %. Les tableaux par organisation, le dépistage, les engagements et les alertes utilisent aussi l'attendu à ce jour.
- Un bandeau indique combien d'organisations ont envoyé des fiches pour la période (« 1 organisation sur 16 ») ; les cartes affichent aussi le pourcentage calculé sur ces seules organisations.
- `config/cibles_organisation.csv` : `organisation, volet, sensibilises, nouvelles_utilisatrices, anciennes_utilisatrices, orientes_ssaaj, depistes_ist, depistes_vih`. La cible « au moins une méthode » = **nouvelles + anciennes** (la fiche Kobo ne les distingue pas ; choix de Laps). L'ancien format avec `au_moins_1_methode` reste lu.
- Les alertes signalent les cibles impossibles (méthodes ou orientés au-dessus des sensibilisés), à faire corriger par l'organisation : aujourd'hui FOTHAM, Campagne 360°.

## Fichier de suivi Excel téléchargeable (version 2.4)
- Demande de Laps (15/12/2026). Onglet **Indicateurs et export** > « Télécharger le fichier de suivi (xlsx) ».
- À chaque passage, le robot remplit le modèle `modeles/Suivi_sensibilisation_360_Tam_Tam_PF_v12.xlsx` (`outils/classeur_suivi.py`) : **Saisie** (une ligne par fiche Kobo, à partir de la ligne 4), **Planification** (à partir de la ligne 5), **Rapports mensuels** (COSUS, jamais comptés comme activités) et **Cibles** (copie de `config/cibles_organisation.csv`). Formules, listes, alertes, synthèses et tableau de bord sont gardés ; au-delà de 500 fiches les plages sont agrandies. Période : toute la campagne (Paramètres!G4 = début, Synthèse mois sur 13 mois, prorata des cibles sur la durée de la campagne). Les noms des pairs éducateurs sont gardés (choix de Laps).
- Le fichier est chiffré (même format et même mot de passe que `donnees.enc`) et publié sur la branche **`fichier-suivi`** : un seul commit, remplacé à chaque changement, pour que le dépôt ne grossisse pas. L'appli lit `…/fichier-suivi/suivi.enc` (ou `window.TTPF_SUIVI_URL`).
- Sur l'APK, le téléphone demande où enregistrer le fichier (Téléchargements par défaut) ; aucune permission n'est demandée. Les formules n'ont pas de valeurs en cache : Excel, WPS, LibreOffice et Google Sheets les recalculent à l'ouverture.
- Pour changer le modèle (nouvelle version du classeur), remplacer le fichier dans `modeles/` en gardant les mêmes colonnes, ou adapter `outils/classeur_suivi.py`.

## Mise à jour dès qu'une fiche arrive (Kobo > Services REST)
Le passage « toutes les heures » de GitHub est souvent sauté. Kobo peut donc lancer le robot à chaque nouvelle soumission. Les approbations ne déclenchent rien : elles sont prises en compte au passage suivant.
1. GitHub > photo de profil > Settings > Developer settings > Personal access tokens > **Fine-grained tokens** > Generate new token.
   - Repository access : *Only select repositories* > `tamtam-pf-tableau`.
   - Permissions > Repository permissions > **Contents : Read and write**. Rien d'autre.
2. Dans **chaque** projet Kobo (fiche de sensibilisation et Planification) : Paramètres > Services REST > Enregistrer un service.
   - URL : `https://api.github.com/repos/labembapatrick1992/tamtam-pf-tableau/dispatches`
   - Type : JSON. Sécurité : aucune autorisation.
   - Sélectionner un sous-ensemble de champs : `today` (aucune donnée de la fiche n'est envoyée à GitHub).
   - En-têtes HTTP : `Authorization` = `Bearer <la clé>` ; `Accept` = `application/vnd.github+json`.
   - Enveloppe personnalisée : `{"event_type": "kobo", "client_payload": {"f": %SUBMISSION%}}`
3. Envoyez une fiche test : une exécution « repository_dispatch » apparaît dans Actions.
