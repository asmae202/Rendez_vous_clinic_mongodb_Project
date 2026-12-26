"""Admin : page Specialites medicales (collection specialites)."""
from html import escape as e

import streamlit as st

import audit
import permissions

import ui
from donnees_reference import SPECIALITES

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
[data-testid="stAppViewContainer"]{background:#F4F7FB}
[data-testid="stAppViewContainer"]::after,.cf-feuille{display:none}
.stMainBlockContainer{padding-left:2rem;padding-right:2rem}
.pt-titre{border-left:6px solid #008F3D;padding-left:1.5rem;margin:.3rem 0 .2rem}
.pt-titre b{display:block;font-size:2.2rem;line-height:1.15;color:#0b1446}.pt-titre span{color:#1c2756;font-size:1.05rem}
.sp-k{background:#fff;border-radius:16px;height:84px;padding:.6rem 1.8rem;box-shadow:0 6px 24px rgba(16,40,80,.06);color:#1c2756}
.sp-k b{display:block;font-size:1.6rem;line-height:1.2;color:#0b1446}
.st-key-sp_recherche input{height:52px}
.st-key-nouvelle button{background:#008F3D;border-color:#008F3D;border-radius:999px;min-height:54px}
[class*="st-key-spe_"]{background:#fff;border-radius:18px;padding:.9rem 1.1rem;box-shadow:0 8px 24px rgba(16,40,80,.07);height:186px}
.sp-h{display:flex;justify-content:space-between;align-items:center;gap:.6rem}
.sp-h b{font-size:1.15rem;color:#0b1446;line-height:1.2}
.sp-d{color:#33415c;font-size:.9rem;line-height:1.4;height:3.4em;overflow:hidden;margin-top:.4rem;border-bottom:1px solid #e8edf3}
.sp-n{color:#0b1446;font-size:.9rem;font-weight:700;white-space:nowrap}
[class*="st-key-spe_"] button{border-radius:999px;min-height:30px;height:30px;padding:0 .6rem;border:1px solid #dfe5ef;background:#fff;color:#0b1446}
[class*="st-key-sup_"] button{background:#fdecee;border-color:#f7c5cb;color:#c62828}
[class*="st-key-spe_"] button p{font-size:.85rem}
[class*="st-key-spe_"]{gap:.4rem}
</style>"""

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
    permissions.exiger(base, "medecins", "edit")
    fige = bool(x and _utilisee(base, x["_id"]))
    nom = st.text_input("Nom *", x["_id"] if x else "", disabled=fige, max_chars=40)
    if fige:
        st.caption("Le nom est utilisé par des médecins ou des rendez-vous : il ne peut plus changer.")
    texte = st.text_area("Description *", x["description"] if x else "", max_chars=160)
    icone = st.selectbox("Icône", ICONES, index=ICONES.index(x["icone"]) if x and x["icone"] in ICONES else 0)
    actif = st.toggle("Active", x["actif"] if x else True)
    if st.button("Enregistrer", type="primary"):
        nom = nom.strip()
        autres = [d["_id"].lower() for d in base.specialites.find({}, {"_id": 1}) if not x or d["_id"] != x["_id"]]
        if not nom or not texte.strip():
            st.error("Le nom et la description sont obligatoires.")
        elif nom.lower() in autres:
            st.error("Cette spécialité existe déjà.")
        else:
            base.specialites.update_one({"_id": nom}, {"$set": {
                "description": texte.strip(), "icone": icone, "actif": actif}}, upsert=True)
            if x and x["_id"] != nom:
                base.specialites.delete_one({"_id": x["_id"]})
            audit.log_activity("MODIFICATION" if x else "CREATION", "SPECIALITES",
                               f"{'Modification' if x else 'Création'} d’une spécialité ({nom}).", entity_id=nom)
            ui.message("Spécialité enregistrée")
            st.rerun()


@st.dialog("Supprimer la spécialité")
def _supprimer(base, x):
    permissions.exiger(base, "medecins", "edit")
    nom = x["_id"]
    if _utilisee(base, nom):
        st.warning("Des médecins, rendez-vous ou consultations utilisent cette spécialité : elle ne peut pas être supprimée.")
        if x["actif"] and st.button("Désactiver la spécialité", type="primary"):
            base.specialites.update_one({"_id": nom}, {"$set": {"actif": False}})
            audit.log_activity("MODIFICATION", "SPECIALITES", f"Désactivation d’une spécialité ({nom}).", entity_id=nom)
            ui.message("Spécialité désactivée")
            st.rerun()
        if not x["actif"]:
            st.info("Elle est déjà désactivée.")
        return
    st.write(f"Supprimer définitivement « {nom} » ?")
    if st.button("Supprimer", type="primary"):
        base.specialites.delete_one({"_id": nom})
        audit.log_activity("SUPPRESSION", "SPECIALITES", f"Suppression d’une spécialité ({nom}).", entity_id=nom)
        ui.message("Spécialité supprimée")
        st.rerun()


@st.dialog("Spécialité")
def _voir(x, medecins):
    st.subheader(x["_id"])
    st.write(x["description"])
    st.write("Statut : " + ("Active" if x["actif"] else "Inactive"))
    st.write(f"**Médecins : {len(medecins)}**")
    for nom in medecins:
        st.write(nom)
    if not medecins:
        st.caption("Aucun médecin associé.")


def page(c):
    base = c.base
    st.html(CSS)
    st.html('<div class="pt-titre"><b>Gestion des spécialités</b>'
            '<span>Ajouter, consulter, modifier et gérer les spécialités médicales</span></div>')
    docs = list(base.specialites.find())
    medecins = {}
    for m in base.medecins.find({}, {"nom": 1, "specialite": 1}).sort("nom", 1):
        medecins.setdefault(m.get("specialite"), []).append(m["nom"])
    docs.sort(key=lambda d: (-len(medecins.get(d["_id"], [])), d["_id"]))

    k1, k2, q, ajout = st.columns([1.25, 1.25, 2, 1.15], vertical_alignment="center")
    k1.html(f'<div class="sp-k"><b>{len(docs)}</b>Spécialités</div>')
    associes = sum(len(medecins.get(d["_id"], [])) for d in docs)
    k2.html(f'<div class="sp-k"><b>{associes}</b>Médecins associés</div>')
    texte = q.container(key="sp_recherche").text_input(
        "Recherche", placeholder="Rechercher une spécialité...", label_visibility="collapsed",
        icon=":material/search:").strip().lower()
    if ajout.button("Ajouter une spécialité", key="nouvelle", icon=":material/add:", type="primary", width="stretch"):
        _editer(base)

    vus = [d for d in docs if texte in d["_id"].lower()]
    if st.session_state.get("spe_texte") != texte:
        st.session_state.spe_texte, st.session_state.spe_page = texte, 1
    pages = max(1, -(-len(vus) // 6))
    n = min(st.session_state.get("spe_page", 1), pages)
    lot = vus[(n - 1) * 6:n * 6]
    for debut in range(0, len(lot), 3):
        for i, (col, d) in enumerate(zip(st.columns(3, gap="medium"), lot[debut:debut + 3]), debut):
            with col, st.container(key=f"spe_{i}"):
                nom, liste = d["_id"], medecins.get(d["_id"], [])
                st.html(f'<div class="sp-h"><b>{e(nom)}</b><span class="cf-b {"vert" if d["actif"] else "gris"}">'
                        f'{"Active" if d["actif"] else "Inactive"}</span></div>'
                        f'<div class="sp-d">{e(d["description"])}</div>')
                a, b, m, s = st.columns([1.5, .8, 1.1, 1.25], vertical_alignment="center", gap="small")
                a.html(f'<div class="sp-n">Médecins : {len(liste)}</div>')
                if b.button("Voir", key=f"voir_{nom}"):
                    _voir(d, liste)
                if m.button("Modifier", key=f"mod_{nom}"):
                    _editer(base, d)
                if s.button("Supprimer", key=f"sup_{nom}"):
                    _supprimer(base, d)
    if not vus:
        st.info("Aucune spécialité trouvée.")
    if pages > 1:
        def aller(v):
            st.session_state.spe_page = v
        with st.container(horizontal=True, horizontal_alignment="right", gap="small"):
            for v in range(1, pages + 1):
                st.button(str(v), key=f"spg_{v}", type="primary" if v == n else "secondary", on_click=aller, args=(v,))
