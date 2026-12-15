# -*- coding: utf-8 -*-
"""
Kobo -> appli Tam Tam PF, sans Google Sheet.

Lancé chaque heure par GitHub Actions (.github/workflows/donnees.yml) :
  1. lit les fiches du formulaire Kobo (API v2, jeton dans le secret KOBO_TOKEN) ;
  2. remplace les codes des listes par leurs libellés, recalcule les totaux âge x sexe,
     les APC (facteurs de config/parametres.json : Jadelle 3,8, Implanon 2,5...) et les incohérences ;
  3. ajoute les cibles par organisation et par volet (config/cibles_organisation.csv, pas de cible APC)
     et les engagements spécifiques (config/engagements.csv) ;
     les rapports mensuels (fiche v18, type_saisie = rapport_mensuel, COSUS) sont mis à part : ils ne comptent
     jamais comme des activités ;
  3 bis. lit le formulaire « Planification » (secret KOBO_UID_PLANIF) : les activités planifiées sont ajoutées
     aux données, et la liste activites_planifiees.csv est déposée dans le projet de la fiche (puis redéployée),
     pour que la question « Activité planifiée correspondante » propose les activités de chaque organisation ;
  4. compresse et chiffre le tout avec le mot de passe de l'équipe (secret TTPF_MOT_DE_PASSE),
     au même format que l'appli PAAF : donnees/donnees.enc.

Le fichier n'est réécrit que si les données ont changé (donnees/empreinte.txt).
Sans jeton Kobo (ou avec --demo), il chiffre les 180 fiches fictives de l'appli : utile pour tester.

Variables d'environnement : KOBO_SERVER (défaut https://kf.kobotoolbox.org), KOBO_UID, KOBO_TOKEN, TTPF_MOT_DE_PASSE,
KOBO_UID_PLANIF (facultatif : projet Kobo « Planification des activités »).
Bibliothèques : pip install cryptography requests
"""
import base64, csv, datetime as dt, hashlib, json, os, re, sys, urllib.request, zlib

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ITERATIONS = 200_000

AGES = ["1014", "1519", "2024", "25p"]  # 25p = 25 ans et plus (fiche v14)
SEXES = ["f", "m"]
GROUPES = [  # [préfixe du champ Kobo, libellé]
    ("sens_tot", "Total personnes sensibilisées"), ("sens_esc", "ESC et SSR"), ("sens_pf", "PF et méthodes modernes"),
    ("sens_ist", "IST"), ("sens_vih", "VIH"), ("sens_acces", "Accès aux services PF/SSR"), ("sens_consent", "Consentement libre"),
    ("sens_peas", "PEAS, violences, discrimination"), ("sens_plainte", "Canaux de plainte"),
    ("offre_tot", "Total ayant reçu au moins une méthode"), ("offre_preserv", "Préservatifs"), ("offre_implant", "Implant"),
    ("offre_coc", "COC"), ("offre_pop", "POP"), ("offre_depo", "Depo-Provera"), ("offre_sayana", "Sayana Press"),
    ("offre_jadelle", "Jadelle"), ("offre_collier", "Collier du cycle"), ("orient_nb", "Personnes orientées SSAAJ"),
    ("diag_grossesse", "Test de grossesse"), ("diag_syphilis", "Test de syphilis"),  # fiche v10 (module Diagnostic)
    ("diag_vih", "Test de VIH"), ("filles_meres", "Dont filles mères sensibilisées"),  # fiche v15 (engagements spécifiques)
    ("diag_autres_ist", "Test des autres IST"),  # fiche v16 : dépistés IST = syphilis + autres IST
]
# Fiche v17 : engagements spécifiques d'une organisation (un seul nombre par fiche, jamais dans les totaux)
CHAMPS_ENGAGEMENT = ["eng_counseling", "eng_public_landu", "eng_pec_ist", "eng_preservatifs_pers", "eng_handicap"]
CHAMP_PUBLIC = "eng_public_fotham"  # code du public principal de l'activité (FOTHAM)
# Fiche v18 : rapport mensuel (COSUS) dans la même fiche
RAPPORT = "rapport_mensuel"
CHAMPS_RAPPORT = ["rap_num_portee", "rap_jeunes_besoin", "rap_referes_service"]
ENTETES_RAPPORT = ["id_soumission", "volet", "organisation", "mois", "statut_validation", "date_soumission"] + CHAMPS_RAPPORT
# Fiche v10 : ces méthodes n'ont plus que les cases F (les colonnes M restent, à 0, pour les anciennes fiches)
METHODES_FEMININES = ["offre_implant", "offre_coc", "offre_pop", "offre_depo", "offre_sayana", "offre_jadelle",
                      "offre_collier", "diag_grossesse", "filles_meres"]
METHODES_APC = ["preserv", "coc", "pop", "depo", "sayana", "jadelle", "implanon", "collier"]
CHAMPS_TEXTE = ["volet", "organisation", "province", "ville", "zone_sante", "aire_sante", "site", "canal",
                "canal_autre", "code_activite", "pair_educateur", "activite_planifiee"]
CHAMPS_RADIO = {"estimee": "radio_estimee", "audience": "radio_audience"}  # formulaire v7
CSV_PLANIF = "activites_planifiees.csv"  # nom du fichier joint à la fiche v8 (select_one_from_file)
NON_PLANIFIEE = "non_planifiee"
JOURS_LISTE = 60  # la liste proposée dans la fiche garde les activités prévues depuis 60 jours au plus
ENTETES_PLANIF = ["code", "volet", "organisation", "province", "ville", "zone_sante", "aire_sante", "site",
                  "date_prevue", "titre", "personnes", "statut_validation", "date_soumission"]
# Fiche v11 (11/12/2026) : Tshikaji n'est plus une ville mais une zone de santé de Kananga.
# Les fiches plus anciennes qui ont choisi la « ville » Tshikaji sont rattachées à Kananga.
VILLES_CORRIGEES = {"tshikaji": "Kananga"}
STATUTS = {"validation_status_approved": "Approuvée", "validation_status_not_approved": "Non approuvée",
           "validation_status_on_hold": "En attente"}


def lire_json(chemin):
    with open(os.path.join(RACINE, chemin), encoding="utf-8") as fh:
        return json.load(fh)


CIBLES_COLONNES = ["sensibilises", "au_moins_1_methode", "orientes_ssaaj", "apc", "depistes_ist", "depistes_vih"]


def nombre_csv(x):
    x = re.sub(r"\s", "", x or "").replace(",", ".")
    return float(x) if re.fullmatch(r"\d+(\.\d+)?", x) else None


def lire_cibles(chemin="config/cibles_organisation.csv"):
    """Cibles de toute la campagne, par organisation ET par volet (décision du 11/12/2026 : plus de cibles par province).
    CSV : organisation, volet, sensibilises, nouvelles_utilisatrices, anciennes_utilisatrices, orientes_ssaaj,
    depistes_ist, depistes_vih (case vide = pas de cible ; pas de cible APC : l'APC se calcule depuis les quantités).
    La cible « au moins une méthode » = nouvelles + anciennes utilisatrices (la fiche Kobo ne les distingue pas ;
    choix de Laps du 15/12/2026). L'ancien format avec la colonne au_moins_1_methode est encore lu.
    Sortie : [organisation, volet, sens, méthode (nouvelles + anciennes), orientés, APC (None), IST, VIH, anciennes utilisatrices]."""
    chemin = os.path.join(RACINE, chemin)
    if not os.path.exists(chemin):
        return []
    sortie = []
    with open(chemin, encoding="utf-8-sig", newline="") as fh:
        for l in csv.DictReader(fh):
            o = (l.get("organisation") or "").strip()
            if o:
                if "nouvelles_utilisatrices" in l:  # cible méthodes = nouvelles + anciennes (choix de Laps, 15/12/2026)
                    nv, an = nombre_csv(l.get("nouvelles_utilisatrices")), nombre_csv(l.get("anciennes_utilisatrices"))
                    l["au_moins_1_methode"] = str((nv or 0) + (an or 0)) if nv is not None or an is not None else ""
                sortie.append([o, (l.get("volet") or "").strip()] + [nombre_csv(l.get(c)) for c in CIBLES_COLONNES]
                              + [nombre_csv(l.get("anciennes_utilisatrices"))])
    return sortie


def lire_engagements(chemin="config/engagements.csv"):
    """Engagements spécifiques (hors canevas, jamais additionnés aux totaux).
    CSV : organisation, volet, type, engagement, cible, source, realise_hors_kobo, remarque.
    type = service (engagement en plus de la sensibilisation) ou public (public spécifique déjà compté dans les totaux).
    source = un champ de la fiche Kobo (ex. diag_grossesse_total, filles_meres_total, eng_counseling),
    « champ@eng_public_fotham=code » (somme du champ sur les fiches de ce public), « rapport:rap_… » (rapports mensuels)
    ou « hors_kobo » (le réalisé est alors saisi à la main dans realise_hors_kobo).
    Sortie : [organisation, volet, engagement, cible, source, réalisé hors Kobo, remarque, type]."""
    chemin = os.path.join(RACINE, chemin)
    if not os.path.exists(chemin):
        return []
    def num(x):
        x = (x or "").strip().replace(" ", "").replace("\u202f", "").replace(",", ".")
        return float(x) if re.fullmatch(r"\d+(\.\d+)?", x) else None
    sortie = []
    with open(chemin, encoding="utf-8-sig", newline="") as fh:
        for l in csv.DictReader(fh):
            if not (l.get("organisation") or "").strip() or not (l.get("engagement") or "").strip():
                continue
            sortie.append([l["organisation"].strip(), (l.get("volet") or "").strip(), l["engagement"].strip(),
                           num(l.get("cible")), (l.get("source") or "hors_kobo").strip() or "hors_kobo",
                           num(l.get("realise_hors_kobo")), (l.get("remarque") or "").strip(),
                           (l.get("type") or "service").strip() or "service"])
    return sortie


def nombre(x):
    if x is None or x == "":
        return None
    try:
        return float(str(x).replace(",", "."))
    except ValueError:
        return None


def appel(url, jeton):
    req = urllib.request.Request(url, headers={"Authorization": "Token " + jeton, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode("utf-8"))


def lire_kobo(serveur, uid, jeton):
    base = f"{serveur.rstrip('/')}/api/v2/assets/{uid}"
    actif = appel(base + "/?format=json", jeton)
    contenu = actif.get("content") or {}
    libelles = {}
    for c in contenu.get("choices", []):
        l = c.get("label")
        l = l[0] if isinstance(l, list) and l else l
        libelles.setdefault(c.get("list_name"), {})[c.get("name")] = l or c.get("name")
    liste_du_champ = {}
    for q in contenu.get("survey", []):
        nom = q.get("name") or q.get("$autoname")
        liste = q.get("select_from_list_name")
        if not liste and re.match(r"^select_one\s+", q.get("type", "")):
            liste = q["type"].split()[1]
        if nom and liste:
            liste_du_champ[nom] = liste
    fiches, url = [], base + "/data/?format=json&limit=1000"
    while url:
        page = appel(url, jeton)
        for s in page.get("results", []):
            f = {k.split("/")[-1]: v for k, v in s.items()}
            f["_codes"] = dict(f)  # valeurs brutes (codes des listes), utiles pour la liste des activités planifiées
            for champ, liste in liste_du_champ.items():
                if f.get(champ) is not None and f[champ] in libelles.get(liste, {}):
                    f[champ] = libelles[liste][f[champ]]
            if str(f["_codes"].get("ville") or "").lower() in VILLES_CORRIGEES:
                f["ville"] = VILLES_CORRIGEES[str(f["_codes"]["ville"]).lower()]
            vs = s.get("_validation_status") or {}
            f["statut_validation"] = STATUTS.get(vs.get("uid"), "Non vérifiée")
            f["id_soumission"] = s.get("_id")
            f["rootUuid"] = s.get("meta/rootUuid") or s.get("_uuid")
            f["date_soumission"] = s.get("_submission_time", "")
            fiches.append(f)
        url = page.get("next")
    lie = any(str(q.get("type", "")).startswith("select_one_from_file") and CSV_PLANIF in str(q)
              for q in contenu.get("survey", []))
    return fiches, lie


def code_planif(f):
    """Code stable d'une activité planifiée : P- + 8 premiers caractères de l'identifiant Kobo d'origine
    (le formulaire Planification affiche le même code à l'agent)."""
    u = str(f.get("rootUuid") or f.get("_uuid") or f.get("instanceID") or "").replace("uuid:", "")
    return "P-" + u[:8] if u else ""


def construire_planif(plans):
    lignes = []
    for f in plans:
        date = str(f.get("date_prevue") or "")[:10]
        lignes.append([code_planif(f), f.get("volet") or "", f.get("organisation") or "", f.get("province") or "",
                       f.get("ville") or "", f.get("zone_sante") or "", f.get("aire_sante") or "", f.get("site") or "",
                       date if re.fullmatch(r"\d{4}-\d{2}-\d{2}", date) else "", f.get("titre_activite") or "",
                       f.get("personnes_impliquees") or "", f.get("statut_validation"),
                       str(f.get("date_soumission") or "")[:16]])
    return lignes


def csv_planif(plans, fiches):
    """Contenu de activites_planifiees.csv : name, label + colonnes de filtre (codes Kobo)."""
    import io
    deja = {str(f.get("activite_planifiee") or "") for f in fiches}
    limite = (dt.date.today() - dt.timedelta(days=JOURS_LISTE)).isoformat()
    sortie = io.StringIO()
    w = csv.writer(sortie, lineterminator="\n")
    w.writerow(["name", "label", "volet", "organisation", "date_prevue", "province", "ville", "zone_sante"])
    w.writerow([NON_PLANIFIEE, "Activité non planifiée (absente de la liste)", "", "", "", "", "", ""])
    retenues = []
    for f in plans:
        c, b = code_planif(f), f["_codes"]
        date = str(b.get("date_prevue") or "")[:10]
        if not c or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date) or date < limite:
            continue
        j, m, a = date[8:10], date[5:7], date[0:4]
        lib = f"{j}/{m}/{a} · {f.get('titre_activite') or 'Sans titre'} · {f.get('site') or ''}".strip(" ·")
        if c in deja:
            lib += " (déjà rapportée)"
        retenues.append([date, c, lib + f" [{c}]", b.get("volet") or "", b.get("organisation") or "",
                         b.get("province") or "", b.get("ville") or "", b.get("zone_sante") or ""])
    for r in sorted(retenues):
        w.writerow(r[1:4] + [r[4], r[0]] + r[5:])
    return sortie.getvalue()


def publier_csv_kobo(serveur, uid, jeton, contenu):
    """Remplace activites_planifiees.csv dans le projet de la fiche, puis redéploie (seulement s'il a changé)."""
    import requests
    base = f"{serveur.rstrip('/')}/api/v2/assets/{uid}"
    h = {"Authorization": "Token " + jeton}
    r = requests.get(base + "/files/?format=json&file_type=form_media", headers=h, timeout=60)
    r.raise_for_status()
    anciens = [x for x in r.json().get("results", []) if (x.get("metadata") or {}).get("filename") == CSV_PLANIF]
    for x in anciens:
        lien = x.get("content")
        if lien and requests.get(lien, headers=h, timeout=60).content.decode("utf-8-sig") == contenu:
            print("Liste des activités planifiées inchangée dans Kobo.")
            return
    for x in anciens:
        requests.delete(f"{base}/files/{x['uid']}/", headers=h, timeout=60).raise_for_status()
    r = requests.post(base + "/files/", headers=h, timeout=120,
                      data={"file_type": "form_media", "description": "default",
                            "metadata": json.dumps({"filename": CSV_PLANIF})},
                      files={"content": (CSV_PLANIF, contenu.encode("utf-8"), "text/csv")})
    r.raise_for_status()
    actif = requests.get(base + "/?format=json", headers=h, timeout=60).json()
    if actif.get("version_id") != actif.get("deployed_version_id"):
        print("ATTENTION : la fiche a un brouillon non déployé dans Kobo. La nouvelle liste des activités planifiées "
              "est déposée mais ne sera visible qu'après « Redéployer » dans Kobo.")
        return
    r = requests.patch(base + "/deployment/", headers=h, timeout=120,
                       data={"version_id": actif["version_id"], "active": True})
    r.raise_for_status()
    print("Liste des activités planifiées mise à jour dans Kobo et fiche redéployée.")


def construire(fiches, facteurs):
    entetes = ["id_soumission", "source", "date_soumission", "date_activite", "statut_validation"] + CHAMPS_TEXTE
    for g, _ in GROUPES:
        entetes += [f"{g}_{sx}{a}" for a in AGES for sx in SEXES] + [g + "_total"]
    entetes += ["q_" + m for m in METHODES_APC] + ["apc_" + m for m in METHODES_APC]
    entetes += ["apc_total", "apc_nb_manquants", "apc_statut", "nb_alertes", "alertes", "radio_estimee", "radio_audience"]
    entetes += CHAMPS_ENGAGEMENT + [CHAMP_PUBLIC]
    lignes = []
    for f in fiches:
        date = str(f.get("date_activite") or "")[:10]
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
            date = ""
        ligne = [f.get("id_soumission"), "Kobo", str(f.get("date_soumission") or "")[:16], date, f.get("statut_validation")]
        ligne += ["" if f.get(c) is None else str(f.get(c)) for c in CHAMPS_TEXTE]
        tot = {}
        for g, _ in GROUPES:
            s = 0
            for a in AGES:
                for sx in SEXES:
                    v = nombre(f.get(f"{g}_{sx}{a}")) or 0
                    ligne.append(v)
                    s += v
            tot[g] = s
            ligne.append(s)
        apc_total, manquants, apc = 0, 0, []
        for m in METHODES_APC:
            q = nombre(f.get("q_" + m))
            ligne.append("" if q is None else q)
            if q is None:
                manquants += 1
                apc.append("")
            else:
                a = q * facteurs.get(m, 0)
                apc.append(round(a, 4))
                apc_total += a
        ligne += apc + [round(apc_total, 4), manquants, "Partiel" if manquants else "Complet"]
        alertes = []
        if tot["orient_nb"] > tot["sens_tot"]:
            alertes.append("Orientés > sensibilisés")
        if any((nombre(f.get(f"filles_meres_f{a}")) or 0) > (nombre(f.get(f"sens_tot_f{a}")) or 0) for a in AGES):
            alertes.append("Filles mères > filles et femmes sensibilisées")
        for c in ("eng_public_landu", "eng_preservatifs_pers", "eng_handicap"):  # sous-groupes des sensibilisés
            if (nombre(f.get(c)) or 0) > tot["sens_tot"]:
                alertes.append({"eng_public_landu": "Public de Landu", "eng_preservatifs_pers": "Personnes ayant reçu des préservatifs",
                                "eng_handicap": "Jeunes vivant avec un handicap"}[c] + " > sensibilisés")
        if tot["offre_tot"] > tot["sens_tot"]:
            alertes.append("Au moins 1 méthode > sensibilisés")
        # Les 8 thématiques répartissent le total, case par case (fiche v12, demande du 11/12/2026).
        ecarts = []
        for a in AGES:
            for sx in SEXES:
                tt = nombre(f.get(f"sens_tot_{sx}{a}")) or 0
                st = sum(nombre(f.get(f"{g}_{sx}{a}")) or 0 for g, _ in GROUPES if g.startswith("sens_") and g != "sens_tot")
                if st != tt:
                    ecarts.append(("25+" if a == "25p" else f"{a[:2]}-{a[2:]}") + f" {sx.upper()}")
        if ecarts:
            alertes.append("Somme des thématiques ≠ total sensibilisés (" + ", ".join(ecarts) + ")")
        for g, lib in GROUPES:
            if g.startswith("sens_") and g != "sens_tot" and tot[g] > tot["sens_tot"]:
                alertes.append(lib + " > total sensibilisés")
            if g.startswith("offre_") and g != "offre_tot" and tot[g] > tot["offre_tot"]:
                alertes.append(lib + " > total au moins 1 méthode")
        for g, lib in GROUPES:
            if g in METHODES_FEMININES and any(nombre(f.get(f"{g}_m{a}")) for a in AGES):
                alertes.append(lib + " : cases M remplies (méthode féminine)")
        if not date:
            alertes.append("Date d'activité absente")
        est = f.get(CHAMPS_RADIO["estimee"])
        estimee = "" if est in (None, "") else ("Oui" if re.fullmatch(r"(?i)oui|yes|true|1", str(est).strip()) else "Non")
        aud = nombre(f.get(CHAMPS_RADIO["audience"]))
        ligne += [len(alertes), " ; ".join(alertes), estimee, aud if estimee == "Oui" and aud is not None else ""]
        ligne += [nombre(f.get(c)) or 0 for c in CHAMPS_ENGAGEMENT]
        ligne.append(str((f.get("_codes") or f).get(CHAMP_PUBLIC) or ""))
        lignes.append(ligne)
    return entetes, lignes


def est_rapport(f):
    return str((f.get("_codes") or f).get("type_saisie") or "") == RAPPORT


def construire_rapports(rapports):
    """Rapports mensuels (fiche v18) : un seul par organisation et par mois, le plus récent l'emporte."""
    garde = {}
    for f in sorted(rapports, key=lambda x: str(x.get("date_soumission") or "")):
        mois = str(f.get("rap_mois") or "")[:7]
        if not re.fullmatch(r"\d{4}-\d{2}", mois):
            continue
        garde[(f.get("organisation"), mois)] = ([f.get("id_soumission"), f.get("volet") or "", f.get("organisation") or "",
                                                mois, f.get("statut_validation"), str(f.get("date_soumission") or "")[:16]]
                                               + [nombre(f.get(c)) or 0 for c in CHAMPS_RAPPORT])
    return sorted(garde.values(), key=lambda l: (str(l[2]), l[3]))


def chiffrer(donnees, mdp):
    clair = zlib.compress(json.dumps(donnees, ensure_ascii=False, separators=(",", ":")).encode("utf-8"), 9)
    return chiffrer_octets(clair, mdp, 1)


def chiffrer_octets(clair, mdp, z=0):
    """Format paaf-enc-1. z = 1 si le contenu est déjà compressé zlib (données JSON), 0 pour un fichier .xlsx (déjà zippé)."""
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
    sel, iv = os.urandom(16), os.urandom(12)
    cle = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=sel, iterations=ITERATIONS).derive(mdp.encode("utf-8"))
    b64 = lambda b: base64.b64encode(b).decode("ascii")
    return {"format": "paaf-enc-1", "kdf": "PBKDF2-SHA256", "iter": ITERATIONS, "z": z,
            "salt": b64(sel), "iv": b64(iv), "ct": b64(AESGCM(cle).encrypt(iv, clair, None))}


def classeur_suivi(donnees, empreinte, mdp):
    """Classeur de suivi Excel rempli (outils/classeur_suivi.py), chiffré dans sortie/suivi.enc.
    Le workflow le publie sur la branche fichier-suivi (un seul commit, remplacé à chaque fois : pas d'historique
    qui grossit), seulement si sortie/empreinte_suivi.txt a changé. Une erreur ici ne bloque pas les données de l'appli."""
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import classeur_suivi as cs
        h = hashlib.sha256(empreinte.encode())
        for f in (cs.MODELE, os.path.join("outils", "classeur_suivi.py")):
            with open(os.path.join(RACINE, f), "rb") as fh:
                h.update(fh.read())
        maj = dt.datetime.now(dt.timezone(dt.timedelta(hours=1))).strftime("%Y-%m-%dT%H:%M:%S+01:00")
        xlsx = cs.remplir(donnees["entetes"], donnees["lignes"], donnees.get("planification"), donnees.get("rapports"),
                          donnees.get("debut"), donnees.get("fin"), maj, RACINE,
                          donnees.get("cibles_organisation"))
        dossier = os.path.join(RACINE, "sortie")
        os.makedirs(dossier, exist_ok=True)
        with open(os.path.join(dossier, "suivi.enc"), "w", encoding="ascii") as fh:
            json.dump(dict(chiffrer_octets(xlsx, mdp, 0), maj=maj), fh)
        with open(os.path.join(dossier, "empreinte_suivi.txt"), "w") as fh:
            fh.write(h.hexdigest() + "\n")
        print(f"Classeur de suivi : {len(donnees['lignes'])} fiches, {len(xlsx) // 1024} Ko (sortie/suivi.enc).")
    except Exception as e:
        print(f"ATTENTION : classeur de suivi non produit ({type(e).__name__} : {e}).")


def main():
    p = lire_json("config/parametres.json")
    mdp = os.environ.get("TTPF_MOT_DE_PASSE", "")
    if len(mdp) < 8:
        print("En attente de configuration : ajoutez le secret TTPF_MOT_DE_PASSE (8 caractères minimum). Rien n'a été publié.")
        return
    jeton, uid = os.environ.get("KOBO_TOKEN", ""), os.environ.get("KOBO_UID", "") or p.get("kobo_uid", "")
    demo = "--demo" in sys.argv or not jeton
    if demo:
        d = lire_json("app/src/main/assets/donnees.json")
        entetes, lignes, mode = d["entetes"], d["lignes"], "DÉMO"
        lignes_rapports = []
    else:
        if not uid:
            sys.exit("Identifiant du projet Kobo absent : secret KOBO_UID ou « kobo_uid » dans config/parametres.json.")
        serveur = os.environ.get("KOBO_SERVER") or p.get("serveur_kobo") or "https://kf.kobotoolbox.org"
        fiches, fiche_liee = lire_kobo(serveur, uid, jeton)
        if p.get("exclure_non_approuvees", True):
            fiches = [f for f in fiches if f["statut_validation"] != "Non approuvée"]
        rapports = [f for f in fiches if est_rapport(f)]
        fiches = [f for f in fiches if not est_rapport(f)]  # un rapport mensuel n'est pas une activité
        entetes, lignes = construire(fiches, p["facteurs_apc"])
        lignes_rapports = construire_rapports(rapports)
        print(f"{len(lignes)} fiches d'activité, {len(lignes_rapports)} rapport(s) mensuel(s).")
        mode = "Kobo"
        uid_planif = os.environ.get("KOBO_UID_PLANIF", "") or p.get("kobo_uid_planif", "")
        if uid_planif:
            plans, _ = lire_kobo(serveur, uid_planif, jeton)
            plans = [f for f in plans if f["statut_validation"] != "Non approuvée"]
            planif = construire_planif(plans)
            print(f"{len(planif)} activités planifiées lues.")
            if fiche_liee:
                try:
                    publier_csv_kobo(serveur, uid, jeton, csv_planif(plans, fiches))
                except Exception as e:  # la mise à jour du tableau de bord continue même si Kobo refuse
                    print(f"ATTENTION : liste des activités planifiées non déposée dans Kobo ({e}).")
            else:
                print("La fiche déployée n'a pas encore la question « Activité planifiée » (v8) : liste non déposée.")
        else:
            planif = None
            print("Secret KOBO_UID_PLANIF absent : planification non lue.")
    donnees = {"version": 1, "mode": mode, "debut": p["debut"], "fin": p["fin"], "entetes": entetes, "lignes": lignes,
               "cibles_organisation": lire_cibles(), "engagements": lire_engagements(),
               "rapports": {"entetes": ENTETES_RAPPORT, "lignes": lignes_rapports}}
    if not demo and planif is not None:
        donnees["planification"] = {"entetes": ENTETES_PLANIF, "lignes": planif}
    empreinte = hashlib.sha256(json.dumps(donnees, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()
    classeur_suivi(donnees, empreinte, mdp)
    chemin_emp = os.path.join(RACINE, "donnees", "empreinte.txt")
    os.makedirs(os.path.dirname(chemin_emp), exist_ok=True)
    ancienne = open(chemin_emp).read().strip() if os.path.exists(chemin_emp) else ""
    if ancienne == empreinte and "--forcer" not in sys.argv:
        print(f"Aucun changement ({len(lignes)} fiches, mode {mode}) : fichier conservé.")
        return
    donnees["maj"] = dt.datetime.now(dt.timezone(dt.timedelta(hours=1))).strftime("%Y-%m-%dT%H:%M:%S+01:00")
    with open(os.path.join(RACINE, "donnees", "donnees.enc"), "w", encoding="ascii") as fh:
        json.dump(chiffrer(donnees, mdp), fh)
    with open(chemin_emp, "w") as fh:
        fh.write(empreinte + "\n")
    print(f"OK : {len(lignes)} fiches (mode {mode}) chiffrées dans donnees/donnees.enc")


if __name__ == "__main__":
    main()
