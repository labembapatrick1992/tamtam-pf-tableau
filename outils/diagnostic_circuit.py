"""Diagnostic en lecture seule du circuit Kobo -> appli (n'écrit rien, ne publie rien). Sortie agrégée."""
import os, sys, collections, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kobo_vers_appli as k

p = k.lire_json("config/parametres.json")
jeton, uid = os.environ["KOBO_TOKEN"], os.environ.get("KOBO_UID") or p.get("kobo_uid")
serveur = os.environ.get("KOBO_SERVER") or p.get("serveur_kobo") or "https://kf.kobotoolbox.org"
actif = k.appel(f"{serveur.rstrip('/')}/api/v2/assets/{uid}/?format=json", jeton)
print("Fiche Kobo :", "déployée" if actif.get("has_deployment") else "NON déployée",
      "| version déployée :", actif.get("deployment__active") , actif.get("deployed_version_id"),
      "| version du formulaire :", (actif.get("content") or {}).get("settings", {}).get("version"),
      "| soumissions annoncées :", actif.get("deployment__submission_count"))
noms = {q.get("name") for q in (actif.get("content") or {}).get("survey", [])}
print("Questions présentes : type_saisie", "type_saisie" in noms, "| eng_counseling", "eng_counseling" in noms,
      "| diag_autres_ist_f1519", "diag_autres_ist_f1519" in noms)
villes = sorted({c.get("name") for c in (actif.get("content") or {}).get("choices", []) if "kalehe" in str(c.get("name")).lower() or str(c.get("name")).startswith("zs6226") or "kalonge" in str(c.get("name")).lower()})
print("Choix Kalehe/Kalonge dans la fiche déployée :", villes)
fiches, lie = k.lire_kobo(serveur, uid, jeton)
print("Soumissions lues :", len(fiches), "| liste planif liée :", lie)
C = collections.Counter
print("Statuts :", dict(C(f["statut_validation"] for f in fiches)))
print("Versions de formulaire des soumissions :", dict(C(str(f.get("__version__")) for f in fiches)))
print("Type de saisie :", dict(C(str(f["_codes"].get("type_saisie")) for f in fiches)))
print("Par organisation :", dict(C(str(f.get("organisation")) for f in fiches)))
print("Par province/ville/ZS :", dict(C(f"{f.get('province')} / {f.get('ville')} / {f.get('zone_sante')}" for f in fiches)))
print("Dates d'activité :", sorted(str(f.get("date_activite") or f.get("date") or "")[:10] for f in fiches))
garde = [f for f in fiches if f["statut_validation"] != "Non approuvée" and not k.est_rapport(f)]
ent, lignes = k.construire(garde, p["facteurs_apc"])
print("Lignes produites pour l'appli :", len(lignes))
cols_eng = [c for c in ent if c.startswith("eng_") or "vih" in c or "autres_ist" in c or "filles_meres" in c]
print("Colonnes engagements/VIH/IST/filles mères dans donnees :", len(cols_eng), cols_eng[:12])
for c in cols_eng:
    i = ent.index(c); s = sum((l[i] or 0) for l in lignes if isinstance(l[i], (int, float)))
    if s: print("  total", c, "=", s)
for c in ("sens_tot_total", "total_sensibilises", "sensibilises"):
    if c in ent:
        i = ent.index(c); print("Total", c, "=", sum((l[i] or 0) for l in lignes if isinstance(l[i], (int, float))))
print("Entêtes (début) :", ent[:25])
up = os.environ.get("KOBO_UID_PLANIF")
if up:
    plans, _ = k.lire_kobo(serveur, up, jeton)
    print("Planifications :", len(plans), "| par ville/ZS :", dict(C(f"{f.get('ville')} / {f.get('zone_sante')}" for f in plans)))
