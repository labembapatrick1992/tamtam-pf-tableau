# -*- coding: utf-8 -*-
"""
Kobo -> appli Tam Tam PF, sans Google Sheet.

Lancé chaque heure par GitHub Actions (.github/workflows/donnees.yml) :
  1. lit les fiches du formulaire Kobo (API v2, jeton dans le secret KOBO_TOKEN) ;
  2. remplace les codes des listes par leurs libellés, recalcule les totaux âge x sexe,
     les APC (facteurs de config/parametres.json : Jadelle 3,8, Implanon 2,5...) et les incohérences ;
  3. ajoute les cibles (config/cibles_organisation.csv, config/cibles_province.csv) ;
  4. compresse et chiffre le tout avec le mot de passe de l'équipe (secret TTPF_MOT_DE_PASSE),
     au même format que l'appli PAAF : donnees/donnees.enc.

Le fichier n'est réécrit que si les données ont changé (donnees/empreinte.txt).
Sans jeton Kobo (ou avec --demo), il chiffre les 180 fiches fictives de l'appli : utile pour tester.

Variables d'environnement : KOBO_SERVER (défaut https://kf.kobotoolbox.org), KOBO_UID, KOBO_TOKEN, TTPF_MOT_DE_PASSE.
Bibliothèque : pip install cryptography
"""
import base64, csv, datetime as dt, hashlib, json, os, re, sys, urllib.request, zlib

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ITERATIONS = 200_000

AGES = ["1014", "1519", "2024"]
SEXES = ["f", "m"]
GROUPES = [  # [préfixe du champ Kobo, libellé]
    ("sens_tot", "Total personnes sensibilisées"), ("sens_esc", "ESC et SSR"), ("sens_pf", "PF et méthodes modernes"),
    ("sens_ist", "IST"), ("sens_vih", "VIH"), ("sens_acces", "Accès aux services PF/SSR"), ("sens_consent", "Consentement libre"),
    ("sens_peas", "PEAS, violences, discrimination"), ("sens_plainte", "Canaux de plainte"),
    ("offre_tot", "Total ayant reçu au moins une méthode"), ("offre_preserv", "Préservatifs"), ("offre_implant", "Implant"),
    ("offre_coc", "COC"), ("offre_pop", "POP"), ("offre_depo", "Depo-Provera"), ("offre_sayana", "Sayana Press"),
    ("offre_jadelle", "Jadelle"), ("offre_collier", "Collier du cycle"), ("orient_nb", "Personnes orientées SSAAJ"),
]
METHODES_APC = ["preserv", "coc", "pop", "depo", "sayana", "jadelle", "implanon", "collier"]
CHAMPS_TEXTE = ["volet", "organisation", "province", "ville", "zone_sante", "aire_sante", "site", "canal",
                "canal_autre", "code_activite", "pair_educateur"]
CHAMPS_RADIO = {"estimee": "radio_estimee", "audience": "radio_audience"}  # formulaire v7
STATUTS = {"validation_status_approved": "Approuvée", "validation_status_not_approved": "Non approuvée",
           "validation_status_on_hold": "En attente"}


def lire_json(chemin):
    with open(os.path.join(RACINE, chemin), encoding="utf-8") as fh:
        return json.load(fh)


def lire_cibles(chemin):
    """CSV : nom, sensibilises, au_moins_1_methode, orientes_ssaaj, apc (cases vides = pas de cible)."""
    sortie = []
    with open(os.path.join(RACINE, chemin), encoding="utf-8-sig", newline="") as fh:
        for ligne in csv.reader(fh):
            if not ligne or not ligne[0].strip() or ligne[0].strip().lower() in ("nom", "organisation", "province"):
                continue
            valeurs = []
            for x in (ligne[1:5] + [""] * 4)[:4]:
                x = x.strip().replace(" ", "").replace(" ", "").replace(",", ".")
                valeurs.append(float(x) if re.fullmatch(r"\d+(\.\d+)?", x) else None)
            sortie.append([ligne[0].strip()] + valeurs)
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
            for champ, liste in liste_du_champ.items():
                if f.get(champ) is not None and f[champ] in libelles.get(liste, {}):
                    f[champ] = libelles[liste][f[champ]]
            vs = s.get("_validation_status") or {}
            f["statut_validation"] = STATUTS.get(vs.get("uid"), "Non vérifiée")
            f["id_soumission"] = s.get("_id")
            f["date_soumission"] = s.get("_submission_time", "")
            fiches.append(f)
        url = page.get("next")
    return fiches


def construire(fiches, facteurs):
    entetes = ["id_soumission", "source", "date_soumission", "date_activite", "statut_validation"] + CHAMPS_TEXTE
    for g, _ in GROUPES:
        entetes += [f"{g}_{sx}{a}" for a in AGES for sx in SEXES] + [g + "_total"]
    entetes += ["q_" + m for m in METHODES_APC] + ["apc_" + m for m in METHODES_APC]
    entetes += ["apc_total", "apc_nb_manquants", "apc_statut", "nb_alertes", "alertes", "radio_estimee", "radio_audience"]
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
        if tot["offre_tot"] > tot["sens_tot"]:
            alertes.append("Au moins 1 méthode > sensibilisés")
        for g, lib in GROUPES:
            if g.startswith("sens_") and g != "sens_tot" and tot[g] > tot["sens_tot"]:
                alertes.append(lib + " > total sensibilisés")
            if g.startswith("offre_") and g != "offre_tot" and tot[g] > tot["offre_tot"]:
                alertes.append(lib + " > total au moins 1 méthode")
        if not date:
            alertes.append("Date d'activité absente")
        est = f.get(CHAMPS_RADIO["estimee"])
        estimee = "" if est in (None, "") else ("Oui" if re.fullmatch(r"(?i)oui|yes|true|1", str(est).strip()) else "Non")
        aud = nombre(f.get(CHAMPS_RADIO["audience"]))
        ligne += [len(alertes), " ; ".join(alertes), estimee, aud if estimee == "Oui" and aud is not None else ""]
        lignes.append(ligne)
    return entetes, lignes


def chiffrer(donnees, mdp):
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
    clair = zlib.compress(json.dumps(donnees, ensure_ascii=False, separators=(",", ":")).encode("utf-8"), 9)
    sel, iv = os.urandom(16), os.urandom(12)
    cle = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=sel, iterations=ITERATIONS).derive(mdp.encode("utf-8"))
    b64 = lambda b: base64.b64encode(b).decode("ascii")
    return {"format": "paaf-enc-1", "kdf": "PBKDF2-SHA256", "iter": ITERATIONS, "z": 1,
            "salt": b64(sel), "iv": b64(iv), "ct": b64(AESGCM(cle).encrypt(iv, clair, None))}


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
    else:
        if not uid:
            sys.exit("Identifiant du projet Kobo absent : secret KOBO_UID ou « kobo_uid » dans config/parametres.json.")
        serveur = os.environ.get("KOBO_SERVER") or p.get("serveur_kobo") or "https://kf.kobotoolbox.org"
        fiches = lire_kobo(serveur, uid, jeton)
        if p.get("exclure_non_approuvees", True):
            fiches = [f for f in fiches if f["statut_validation"] != "Non approuvée"]
        entetes, lignes = construire(fiches, p["facteurs_apc"])
        mode = "Kobo"
    donnees = {"version": 1, "mode": mode, "debut": p["debut"], "fin": p["fin"], "entetes": entetes, "lignes": lignes,
               "cibles_organisation": lire_cibles("config/cibles_organisation.csv"),
               "cibles_province": lire_cibles("config/cibles_province.csv")}
    if demo:  # cibles fictives tant que les vraies ne sont pas saisies (même règle que l'ancien script)
        for cle, base in (("cibles_organisation", 3000), ("cibles_province", 9000)):
            if all(v is None for l in donnees[cle] for v in l[1:]):
                donnees[cle] = [[l[0], base + 200 * i, round(base / 4), round(base / 5), round(base / 6)] for i, l in enumerate(donnees[cle])]
    empreinte = hashlib.sha256(json.dumps(donnees, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()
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
