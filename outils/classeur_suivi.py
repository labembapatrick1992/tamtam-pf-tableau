# -*- coding: utf-8 -*-
"""
Classeur de suivi Excel rempli automatiquement (appli 2.4).

À chaque passage, le robot (outils/kobo_vers_appli.py) part du modèle modeles/Suivi_sensibilisation_360_Tam_Tam_PF_v11.xlsx
et remplit :
  - l'onglet Saisie : une ligne par fiche Kobo d'activité (à partir de la ligne 4 ; la ligne 3 reste l'EXEMPLE non compté) ;
  - l'onglet Planification : une ligne par activité planifiée (à partir de la ligne 5 ; la ligne 4 reste l'EXEMPLE) ;
  - l'onglet Rapports mensuels : un rapport par organisation et par mois (COSUS, fiche v18), jamais compté comme activité.
Les formules (totaux, APC, alertes, synthèses, tableau de bord) et les listes de validation du modèle sont gardées :
seules les cellules blanches « à saisir » sont remplies. Au-delà de 500 fiches, les plages sont agrandies.
La période des synthèses et du tableau de bord est réglée sur toute la campagne (config/parametres.json).

Le fichier est ensuite chiffré (même format et même mot de passe que donnees.enc) : le dépôt est public.
"""
import datetime as dt, io, os, re

MODELE = os.path.join("modeles", "Suivi_sensibilisation_360_Tam_Tam_PF_v11.xlsx")

AGES = ["1014", "1519", "2024", "25p"]
CASES = [f"{sx}{a}" for a in AGES for sx in ("f", "m")]  # ordre des colonnes du classeur : 10-14 F, 10-14 M, 15-19 F…
CASES_F = [f"f{a}" for a in AGES]
# Onglet Saisie : [première colonne, préfixe du champ, cases]
BLOCS = [("P", "sens_tot", CASES), ("Y", "sens_esc", CASES), ("AH", "sens_pf", CASES), ("AQ", "sens_ist", CASES),
         ("AZ", "sens_vih", CASES), ("BI", "sens_acces", CASES), ("BR", "sens_consent", CASES), ("CA", "sens_peas", CASES),
         ("CJ", "sens_plainte", CASES), ("CS", "offre_preserv", CASES), ("DB", "offre_implant", CASES),
         ("DK", "offre_coc", CASES), ("DT", "offre_pop", CASES), ("EC", "offre_depo", CASES), ("EL", "offre_sayana", CASES),
         ("EU", "offre_jadelle", CASES), ("FD", "offre_collier", CASES), ("FM", "offre_tot", CASES), ("FV", "orient_nb", CASES),
         ("GZ", "diag_grossesse", CASES_F), ("HE", "diag_syphilis", CASES), ("HN", "diag_vih", CASES),
         ("HW", "filles_meres", CASES_F), ("IB", "diag_autres_ist", CASES)]
QUANTITES = ("GE", ["q_preserv", "q_coc", "q_pop", "q_depo", "q_sayana", "q_jadelle", "q_implanon", "q_collier"])
ENGAGEMENTS = ("IL", ["eng_counseling", "eng_public_landu", "eng_pec_ist", "eng_preservatifs_pers", "eng_handicap"])
TEXTES = {"A": "organisation", "F": "pair_educateur", "G": "province", "H": "ville", "I": "zone_sante", "J": "aire_sante",
          "K": "site", "L": "canal", "M": "canal_autre"}
PUBLICS_FOTHAM = {"commercantes_lufu": "Femmes commerçantes et travailleuses du marché de Lufu",
                  "jeunes_hommes_lufu": "Jeunes hommes, travailleurs et transporteurs de Lufu",
                  "villages_circuits": "Ado et jeunes des villages des circuits retenus",
                  "filles_sourdes": "Adolescentes et jeunes filles sourdes et malentendantes", "autre": "Autre public"}
LIGNE_FICHE, LIGNE_PLAN, LIGNE_RAPPORT = 4, 5, 5   # premières lignes à remplir
DERNIERE = 503                                     # dernière ligne des plages du modèle (Saisie et Planification)
DERNIERE_RAPPORT = 64


def volet(v):
    v = str(v or "").strip()
    return "Campagne 360°" if v.startswith("Campagne 360") else v


def date_xl(x):
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})", str(x or ""))
    return dt.datetime(int(m[1]), int(m[2]), int(m[3])) if m else None


def texte(x):
    return str(x).strip() or None if x not in (None, "") else None


def valeur(x):
    if x is None or x == "":
        return None
    if isinstance(x, (int, float)):
        return int(x) if float(x).is_integer() else x
    try:
        f = float(str(x).replace(",", "."))
        return int(f) if f.is_integer() else f
    except ValueError:
        return str(x)


def agrandir(wb, nouvelle):
    """Prolonge les plages …503 jusqu'à la ligne « nouvelle » : formules, validations, mises en forme conditionnelles,
    et recopie les formules et styles de la ligne 4 (Saisie) ou 5 (Planification) sur les nouvelles lignes."""
    from copy import copy
    from openpyxl.formula.translate import Translator
    # Dans les formules, seules les références à ligne fixe ($503) sont des fins de plage : « A503 » dans la formule
    # de la ligne 503 désigne sa propre ligne et ne doit pas bouger. Les plages des validations n'ont pas de $.
    motif = re.compile(r"(\$?[A-Z]{1,3}\$)%d(?![0-9])" % DERNIERE)
    plage = re.compile(r"([A-Z]{1,3})%d(?![0-9])" % DERNIERE)
    for ws in wb:
        for ligne in ws.iter_rows():
            for c in ligne:
                if isinstance(c.value, str) and c.value.startswith("=") and str(DERNIERE) in c.value:
                    c.value = motif.sub(lambda m: m[1] + str(nouvelle), c.value)
        for dv in ws.data_validations.dataValidation:
            dv.sqref = type(dv.sqref)(plage.sub(lambda m: m[1] + str(nouvelle), str(dv.sqref)))
            for a in ("formula1", "formula2"):
                if getattr(dv, a):
                    setattr(dv, a, motif.sub(lambda m: m[1] + str(nouvelle), getattr(dv, a)))
        cf = ws.conditional_formatting
        if len(cf):
            from openpyxl.formatting.formatting import ConditionalFormattingList
            neuf = ConditionalFormattingList()
            for p in cf:
                ref = plage.sub(lambda m: m[1] + str(nouvelle), str(p.sqref))
                for r in p.rules:
                    r.formula = [motif.sub(lambda m: m[1] + str(nouvelle), f) for f in (r.formula or [])]
                    neuf.add(ref, r)
            ws.conditional_formatting = neuf
    for nom, src in (("Saisie", 4), ("Planification", 5)):
        ws = wb[nom]
        modele = list(ws[src])
        for r in range(DERNIERE + 1, nouvelle + 1):
            for c in modele:
                d = ws.cell(row=r, column=c.column)
                if isinstance(c.value, str) and c.value.startswith("="):
                    d.value = Translator(c.value, origin=c.coordinate).translate_formula(d.coordinate)
                if c.has_style:
                    d._style = copy(c._style)


def mois_campagne(wb, d0, d1):
    """Synthèse mois : le modèle a 12 lignes de mois (5 à 16). Ajoute les mois manquants de la campagne
    (13 mois de décembre 2026 à décembre 2027) en décalant les lignes Total et Écart."""
    from copy import copy
    from openpyxl.formula.translate import Translator
    ws = wb["Synthèse mois"]
    n = (d1.year - d0.year) * 12 + d1.month - d0.month + 1
    plus = n - 12
    if plus <= 0:
        return
    dernier, total, ecart = 16, 17, 18
    ncol = ws.max_column
    garde = {r: [(ws.cell(r, c).value, copy(ws.cell(r, c)._style)) for c in range(1, ncol + 1)] for r in (total, ecart)}
    hauteurs = {r: ws.row_dimensions[r].height for r in (dernier, total, ecart)}
    for k in range(1, plus + 1):
        r = dernier + k
        for c in range(1, ncol + 1):
            src = ws.cell(dernier, c)
            d = ws.cell(r, c)
            d.value = Translator(src.value, origin=src.coordinate).translate_formula(d.coordinate) \
                if isinstance(src.value, str) and src.value.startswith("=") else src.value
            d._style = copy(src._style)
        ws.cell(r, 1).value = f"=EDATE(Paramètres!$G$4,{11 + k})"
        ws.row_dimensions[r].height = hauteurs[dernier]
    for r in (total, ecart):
        for c, (v, st) in enumerate(garde[r], start=1):
            d = ws.cell(r + plus, c)
            if isinstance(v, str) and v.startswith("="):
                v = Translator(v, origin=ws.cell(r, c).coordinate).translate_formula(d.coordinate)
                if r == ecart:  # =B17-SUM(B5:B16) -> =B18-SUM(B5:B17) (le début de la plage reste en ligne 5)
                    v = re.sub(r"SUM\(([A-Z]+)\d+:([A-Z]+)(\d+)\)", lambda m: f"SUM({m[1]}5:{m[2]}{m[3]})", v)
            d.value = v
            d._style = st
        ws.row_dimensions[r + plus].height = hauteurs[r]
    ws["A1"] = "Indicateurs par mois de la campagne (à partir de Paramètres!G4)"
    ws["A2"] = f"L'écart en bas compte les activités hors de ces {n} mois ou sans date."


def semaines_campagne(wb, d0, d1):
    """Synthèse planification : prolonge le suivi hebdomadaire (53 semaines dans le modèle, lignes 7 à 59)
    jusqu'à la fin de la campagne."""
    from copy import copy
    from openpyxl.formula.translate import Translator
    ws = wb["Synthèse planification"]
    lundi0 = d0 - dt.timedelta(days=d0.weekday())
    n = (d1 - lundi0).days // 7 + 1
    for r in range(60, 7 + n):
        for c in range(1, 7):
            src, d = ws.cell(59, c), ws.cell(r, c)
            if d.value not in (None, ""):
                return  # ne jamais écraser une autre partie de l'onglet
            d.value = Translator(src.value, origin=src.coordinate).translate_formula(d.coordinate) \
                if isinstance(src.value, str) and src.value.startswith("=") else src.value
            d._style = copy(src._style)


def remplir(entetes, lignes, planif=None, rapports=None, debut=None, fin=None, maj=None, racine=".", cibles=None):
    """Renvoie le classeur rempli (octets .xlsx).
    cibles = sortie de lire_cibles() : [organisation, volet, sensibilisés, méthode (nouvelles + anciennes), orientés,
    APC, IST, VIH, anciennes] ; elles remplacent l'onglet Cibles du modèle (config/cibles_organisation.csv fait foi)."""
    import openpyxl
    from openpyxl.utils import column_index_from_string as ci
    wb = openpyxl.load_workbook(os.path.join(racine, MODELE))
    planif = planif or {"entetes": [], "lignes": []}
    rapports = rapports or {"entetes": [], "lignes": []}
    fiches = [dict(zip(entetes, l)) for l in lignes]
    fiches.sort(key=lambda f: (str(f.get("date_activite") or "9999"), str(f.get("organisation") or ""), str(f.get("id_soumission"))))
    plans = [dict(zip(planif["entetes"], l)) for l in planif["lignes"]]
    plans.sort(key=lambda p: (str(p.get("date_prevue") or "9999"), str(p.get("organisation") or ""), str(p.get("code"))))
    besoin = max(LIGNE_FICHE + len(fiches) - 1, LIGNE_PLAN + len(plans) - 1)
    if besoin > DERNIERE:
        agrandir(wb, besoin + 100)

    ws = wb["Saisie"]
    for i, f in enumerate(fiches):
        r = LIGNE_FICHE + i
        put = lambda col, v: ws.cell(row=r, column=ci(col) if isinstance(col, str) else col, value=v)
        for col, champ in TEXTES.items():
            put(col, texte(f.get(champ)))
        put("B", volet(f.get("volet")))
        put("C", date_xl(f.get("date_activite")))
        est = str(f.get("radio_estimee") or "").strip().lower()
        put("N", est if est in ("oui", "non") else None)
        put("O", valeur(f.get("radio_audience")))
        for col, prefixe, cases in BLOCS:
            for k, cas in enumerate(cases):
                put(ci(col) + k, valeur(f.get(f"{prefixe}_{cas}")))
        col, champs = QUANTITES
        for k, c in enumerate(champs):
            put(ci(col) + k, valeur(f.get(c)))
        plan = str(f.get("activite_planifiee") or "").strip()
        put("GY", "Non planifiée" if plan == "non_planifiee" else (plan or None))
        col, champs = ENGAGEMENTS
        for k, c in enumerate(champs):
            v = valeur(f.get(c))
            put(ci(col) + k, v if v else None)
        pub = str(f.get("eng_public_fotham") or "").strip()
        put("IQ", PUBLICS_FOTHAM.get(pub, pub) or None)

    ws = wb["Planification"]
    for i, p in enumerate(plans):
        r = LIGNE_PLAN + i
        vals = [p.get("code"), p.get("organisation"), volet(p.get("volet")), p.get("province"), p.get("ville"),
                p.get("zone_sante"), p.get("aire_sante"), p.get("site"), date_xl(p.get("date_prevue")), p.get("titre"),
                p.get("personnes")]
        for k, v in enumerate(vals):
            ws.cell(row=r, column=1 + k, value=v if isinstance(v, dt.datetime) else texte(v))

    ws = wb["Rapports mensuels"]
    raps = [dict(zip(rapports["entetes"], l)) for l in rapports["lignes"]][: DERNIERE_RAPPORT - LIGNE_RAPPORT + 1]
    for i, x in enumerate(raps):
        r = LIGNE_RAPPORT + i
        ws.cell(row=r, column=1, value=x.get("organisation") or None)
        ws.cell(row=r, column=2, value=date_xl(str(x.get("mois") or "") + "-01"))
        for col, champ in ((3, "rap_num_portee"), (5, "rap_jeunes_besoin"), (6, "rap_referes_service")):
            ws.cell(row=r, column=col, value=valeur(x.get(champ))).number_format = "# ##0"

    if cibles:
        ws = wb["Cibles"]
        for r in range(5, 25):
            for c in range(1, 8):
                ws.cell(row=r, column=c).value = None
        for i, l in enumerate(cibles[:20]):
            vals = [l[0], volet(l[1]), l[2], l[3], l[4], l[6], l[7]]
            for k, v in enumerate(vals):
                ws.cell(row=5 + i, column=1 + k, value=valeur(v) if k >= 2 else v)
        ws["A2"] = ("Cibles validées (copie de config/cibles_organisation.csv, mise à jour par le robot). Une ligne par "
                    "organisation et par volet (FOTHAM a deux lignes). « Ont reçu au moins une méthode » = nouvelles + "
                    "anciennes utilisatrices (choix de Laps du 15/12/2026). Pas de cible APC ni de cible par province. "
                    "Les synthèses ramènent la cible à la période choisie (prorata de la durée de la campagne).")

    # Période : toute la campagne (au lieu de l'année 2027 du modèle), comme l'appli depuis la 2.3
    d0, d1 = date_xl(debut), date_xl(fin)
    if d0 and d1:
        # Début de la campagne dans Paramètres!G4 : la Synthèse mois et le suivi hebdomadaire partent de décembre 2026
        wb["Paramètres"]["G4"] = d0
        wb["Paramètres"]["G3"] = "Début de la campagne (1er jour du 1er mois)"
        # Prorata des cibles = part de la durée de la campagne (et non plus d'une année civile)
        annee = "(DATE(YEAR(Paramètres!$G$4)+1,1,1)-Paramètres!$G$4)"
        duree = f"(DATE({d1.year},{d1.month},{d1.day})-DATE({d0.year},{d0.month},{d0.day})+1)"
        for s_ in wb:
            for ligne in s_.iter_rows():
                for c in ligne:
                    if isinstance(c.value, str) and annee in c.value:
                        c.value = c.value.replace(annee, duree)
        mois_campagne(wb, d0, d1)
        semaines_campagne(wb, d0, d1)
        for s in wb:
            if s.title != "Tableau de bord" and not s.title.startswith("Synthèse"):
                continue
            for ligne in s.iter_rows(max_row=10):
                for c in ligne:
                    if c.value == "=Paramètres!$G$4":
                        c.value = d0
                    elif c.value == "=DATE(YEAR(Paramètres!$G$4),12,31)":
                        c.value = d1

    a2 = wb["Tableau de bord"]["A2"]
    if isinstance(a2.value, str):
        a2.value = a2.value.replace("toute l'année de suivi", "toute la campagne")
    quand = ""
    if maj:
        try:
            quand = " le " + dt.datetime.fromisoformat(maj).strftime("%d/%m/%Y à %H:%M")
        except ValueError:
            pass
    wb["Mode d'emploi et hypothèses"]["A3"] = (
        f"Fichier produit automatiquement par le robot de l'appli{quand} : {len(fiches)} fiche(s) Kobo dans Saisie, "
        f"{len(plans)} activité(s) planifiée(s), {len(raps)} rapport(s) mensuel(s). Les fiches « Non approuvée » sont exclues. "
        f"Période des synthèses : toute la campagne. Ne pas renvoyer ce fichier dans Kobo : il est refait à chaque passage.")
    wb.calculation.fullCalcOnLoad = True  # Excel recalcule tout à l'ouverture (formules sans valeurs en cache)
    sortie = io.BytesIO()
    wb.save(sortie)
    return sortie.getvalue()
