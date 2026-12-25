"""Admin : page Specialites medicales (collection specialites)."""
import csv
import io
from html import escape as e

import streamlit as st

import ui
from donnees_reference import SPECIALITES
from vues.parametres import HERO_CSS, IC, cartes

ORIGINE = dict(SPECIALITES)      # diagnostics et medicaments deja prevus par le projet
# nom : (icone Material, description)
PREVUES = {
    "Cardiologie": ("cardiology", "Diagnostic et traitement des maladies cardiaques."),
    "Dermatologie": ("dermatology", "Prise en charge des maladies de la peau."),
    "Orthopédie": ("orthopedics", "Traitement des troubles de l’appareil locomoteur."),
    "Neurologie": ("neurology", "Diagnostic et suivi des maladies du système nerveux."),
    "Gynécologie": ("gynecology", "Suivi de la santé reproductive de la femme."),
    "Pneumologie": ("pulmonology", "Diagnostic et traitement des maladies respiratoires."),
    "Gastro-entérologie": ("gastroenterology", "Prise en charge des maladies digestives."),
    "Ophtalmologie": ("ophthalmology", "Diagnostic et traitement des maladies de la vision.")}
ICONES = ["stethoscope", "pediatrics", "dentistry", "psychology"] + [x[0] for x in PREVUES.values()]
CSS = """<style>
[class*="st-key-spe_"]{background:#fff;border-radius:18px;border-bottom:3px solid #0a9b48;padding:1rem;box-shadow:0 8px 24px rgba(16,80,60,.08)}
.cf-sn{font-weight:800;font-size:1.15rem;color:#101a33}.cf-sd{color:#56617a;min-height:3.2em}
.st-key-spe_nouveau,.st-key-spe_nouveau_btn{background:none;border:none;box-shadow:none}
.st-key-nouvelle button{background:#08904a;border-color:#08904a;border-radius:28px;min-height:52px}
</style>"""
IC["stetho"] = '<path d="M5 3v6a5 5 0 0 0 10 0V3M10 14v2a5 5 0 0 0 10 0v-2"/><circle cx="20" cy="12" r="2"/>'


def synchroniser(base):
    """Cree la collection au premier lancement, puis met a jour la liste utilisee par les autres pages."""
    if not base.parametres.find_one({"_id": "specialites_init"}):
        for nom in list(ORIGINE) + list(PREVUES) + base.medecins.distinct("specialite"):
            icone, texte = PREVUES.get(nom, ("stethoscope", ORIGINE.get(nom, ("",))[0]))
            base.specialites.update_one({"_id": nom}, {"$setOnInsert": {
                "description": texte, "icone": icone, "actif": True}}, upsert=True)
        base.parametres.update_one({"_id": "specialites_init"}, {"$set": {"fait": True}}, upsert=True)
    docs = {d["_id"]: d for d in base.specialites.find()}
    ordre = [n for n in ORIGINE if n in docs] + sorted(n for n in docs if n not in ORIGINE)
    SPECIALITES.clear()
    SPECIALITES.update({n: ORIGINE.get(n, (docs[n]["description"], [], [])) for n in ordre})


def _utilisee(base, nom):
    return (base.medecins.count_documents({"specialite": nom}, limit=1)
            or base.rendez_vous.count_documents({"medecin.specialite": nom}, limit=1)
            or base.consultations.count_documents({"specialite": nom}, limit=1))


@st.dialog("Spécialité")
def _editer(base, x=None):
    fige = bool(x and _utilisee(base, x["_id"]))
    nom = st.text_input("Nom *", x["_id"] if x else "", disabled=fige, max_chars=40)
    if fige:
        st.caption("Le nom est utilisé par des médecins ou des rendez-vous : il ne peut plus changer.")
    texte = st.text_area("Description *", x["description"] if x else "", max_chars=160)
    icone = st.selectbox("Icône", ICONES, index=ICONES.index(x["icone"]) if x and x["icone"] in ICONES else 0)
    if st.button("Enregistrer", type="primary"):
        nom = nom.strip()
        autres = [d["_id"].lower() for d in base.specialites.find({}, {"_id": 1}) if not x or d["_id"] != x["_id"]]
        if not nom or not texte.strip():
            st.error("Le nom et la description sont obligatoires.")
        elif nom.lower() in autres:
            st.error("Cette spécialité existe déjà.")
        else:
            base.specialites.update_one({"_id": nom}, {"$set": {
                "description": texte.strip(), "icone": icone, "actif": x["actif"] if x else True}}, upsert=True)
            if x and x["_id"] != nom:
                base.specialites.delete_one({"_id": x["_id"]})
            ui.message("Spécialité enregistrée")
            st.rerun()


@st.dialog("Supprimer la spécialité")
def _supprimer(base, nom):
    if _utilisee(base, nom):
        st.warning("Impossible : des médecins, rendez-vous ou consultations l’utilisent. Désactivez-la plutôt.")
    else:
        st.write(f"Supprimer définitivement « {nom} » ?")
        if st.button("Supprimer", type="primary"):
            base.specialites.delete_one({"_id": nom})
            ui.message("Spécialité supprimée")
            st.rerun()


def _basculer(base, nom, cle):
    base.specialites.update_one({"_id": nom}, {"$set": {"actif": st.session_state[cle]}})


def _element(base, x, medecins, liste):
    nom = x["_id"]
    zones = st.columns([3, 2, 1.4, .6, .6], vertical_alignment="center") if liste else None
    if liste:
        infos, qui, etat, modif, suppr = zones
        infos.markdown(f":green[:material/{x['icone']}:] **{nom}**  \n{x['description']}")
    else:
        a, modif, suppr = st.columns([4, 1, 1])
        a.markdown(f"## :green-background[:green[:material/{x['icone']}:]]")
        st.html(f'<div class="cf-sn">{e(nom)}</div><div class="cf-sd">{e(x["description"])}</div>')
        qui, etat = st.columns([3, 1], vertical_alignment="center")
    if modif.button("", key=f"mod_{nom}", icon=":material/edit_square:", type="tertiary", help="Modifier"):
        _editer(base, x)
    if suppr.button("", key=f"sup_{nom}", icon=":material/delete:", type="tertiary", help="Supprimer"):
        _supprimer(base, nom)
    les_siens = medecins.get(nom, [])
    with qui.popover(f"{len(les_siens)} Médecin{'s' if len(les_siens) > 1 else ''}", icon=":material/group:"):
        for m in les_siens:
            st.write(m)
        if not les_siens:
            st.caption("Aucun médecin associé.")
    cle = f"actif_{nom}"
    st.session_state[cle] = x["actif"]
    etat.toggle("Actif", key=cle, on_change=_basculer, args=(base, nom, cle), label_visibility="visible" if liste else "collapsed")


@st.cache_data(ttl=60, show_spinner=False)
def _totaux(_base):
    patients = list(_base.rendez_vous.aggregate(
        [{"$group": {"_id": "$patient._id"}}, {"$count": "n"}], allowDiskUse=True))
    return _base.consultations.count_documents({}), patients[0]["n"] if patients else 0


def page(c):
    base = c.base
    st.html(HERO_CSS)
    st.html(CSS)
    titre, bouton = st.columns([4, 1], vertical_alignment="center")
    with titre:
        ui.hero("Spécialités médicales", "Gérez les spécialités de la clinique.", "clinique")
    if bouton.button("Nouvelle spécialité", key="nouvelle", icon=":material/add:", type="primary", width="stretch"):
        _editer(base)
    docs = list(base.specialites.find().sort("_id", 1))
    medecins = {}
    for m in base.medecins.find({}, {"nom": 1, "specialite": 1}).sort("nom", 1):
        medecins.setdefault(m.get("specialite"), []).append(m["nom"])
    f, s, x, q = st.columns([1, 1.3, 1.2, 3], vertical_alignment="center")
    with f.popover("Filtrer", icon=":material/filter_list:"):
        avec = st.radio("Médecins", ["Toutes", "Avec médecins", "Sans médecin"])
    statut = s.selectbox("Statut", ["Tous", "Actif", "Inactif"], format_func=lambda v: f"Statut : {v}",
                         label_visibility="collapsed")
    texte = q.text_input("Recherche", placeholder="Rechercher une spécialité...", label_visibility="collapsed",
                         icon=":material/search:")
    vus = [d for d in docs if texte.strip().lower() in d["_id"].lower()
           and (statut == "Tous" or d["actif"] == (statut == "Actif"))
           and (avec == "Toutes" or bool(medecins.get(d["_id"])) == (avec == "Avec médecins"))]
    sortie = io.StringIO()
    ecrire = csv.writer(sortie, delimiter=";").writerow
    ecrire(["Spécialité", "Description", "Médecins", "Statut"])
    for d in vus:
        ligne = [d["_id"], d["description"]]
        ecrire(["'" + t if t[:1] in "=+-@" else t for t in ligne]
               + [len(medecins.get(d["_id"], [])), "Actif" if d["actif"] else "Inactif"])
    x.download_button("Exporter", sortie.getvalue().encode("utf-8-sig"), "specialites.csv", "text/csv",
                      icon=":material/download:")
    consultations, patients = _totaux(base)
    cartes([("stetho", len(docs), "Spécialités"), ("patient", sum(len(medecins.get(d["_id"], [])) for d in docs), "Médecins associés"),
            ("rdv", ui.nombre(consultations), "Consultations"), ("patient", ui.nombre(patients), "Patients concernés")])
    with st.container(key="carte_specs"):
        t, v = st.columns([4, 1.3], vertical_alignment="center")
        with t:
            ui.titre("Liste des spécialités")
        vue = v.segmented_control("Affichage", ["Cartes", "Liste"], default="Cartes", label_visibility="collapsed")
        pages = max(1, -(-len(vus) // 8))
        n = min(st.session_state.get("spe_page", 1), pages)
        lot = vus[(n - 1) * 8:n * 8]
        if vue == "Liste":
            for i, d in enumerate(lot):
                with st.container(key=f"spe_{i}"):
                    _element(base, d, medecins, True)
        else:
            for debut in range(0, len(lot), 4):
                for i, (col, d) in enumerate(zip(st.columns(4), lot[debut:debut + 4]), debut):
                    with col, st.container(key=f"spe_{i}"):
                        _element(base, d, medecins, False)
        if not vus:
            st.info("Aucune spécialité trouvée.")
        info, av, num, ap = st.columns([6, .5, .8, .5], vertical_alignment="center")
        info.caption(f"Affichage de {(n - 1) * 8 + 1 if vus else 0} à {(n - 1) * 8 + len(lot)} sur {len(vus)} spécialités")
        if av.button("‹", key="spe_av", disabled=n == 1):
            st.session_state.spe_page = n - 1
            st.rerun()
        num.markdown(f"**{n} / {pages}**")
        if ap.button("›", key="spe_ap", disabled=n == pages):
            st.session_state.spe_page = n + 1
            st.rerun()
