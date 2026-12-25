"""Section Sauvegarde et restauration des parametres."""
from datetime import datetime, time

import streamlit as st

import copies
import ui

CSS = """<style>
[class*="st-key-sv_c"]{background:#fff;border-radius:18px;padding:1.1rem;min-height:200px;box-shadow:0 8px 24px rgba(16,80,60,.08)}
.st-key-sv_c0{background:#e4f8ea}
.st-key-sv_liste{background:#fff;border-radius:18px;padding:1.1rem}
.st-key-sv_entete{background:#e1f6e9;border-radius:10px;padding:.4rem .8rem}
[class*="st-key-sv_l_"]{border-bottom:1px solid #e3e9f2;padding:0 .8rem .3rem}
.st-key-sv_creer button{background:#08804a;border-color:#08804a;border-radius:28px}
.st-key-sv_c1 button,.st-key-sv_c2 button{border:1px solid #08804a;color:#08804a;border-radius:28px}
[class*="st-key-sv_dl"] button{background:#dcf5e5;border:none;color:#07694a}
[class*="st-key-sv_rm"] button{background:#fde5e5;border:none;color:#c81e1e}
</style>"""


def _titre(icone, titre, texte):
    st.markdown(f"### :green[:material/{icone}:] {titre}\n{texte}")


@st.dialog("Restaurer une sauvegarde")
def _restaurer(base):
    f = st.file_uploader("Fichier de sauvegarde (.gz)", ["gz"])
    st.warning("Les données actuelles seront remplacées. Une copie de l’état actuel est faite juste avant. "
               "Personne ne doit utiliser l’application pendant la restauration.")
    sur = st.checkbox("Je confirme la restauration")
    if st.button("Restaurer", type="primary", disabled=not (f and sur)):
        try:
            with st.spinner("Restauration en cours, ne fermez pas la page..."):
                copies.restaurer(base, f.getvalue())
        except Exception as err:
            st.error(f"Échec : {err}")
        else:
            st.cache_data.clear()
            ui.message("Base restaurée")
            st.rerun()


@st.dialog("Sauvegarde automatique")
def _configurer(base, heure):
    h = st.time_input("Heure de la sauvegarde quotidienne", time.fromisoformat(heure))
    st.caption("La tâche Windows doit être enregistrée et le PC allumé.")
    if st.button("Enregistrer", type="primary"):
        base.parametres.update_one({"_id": "sauvegarde"}, {"$set": {"heure": f"{h:%H:%M}"}}, upsert=True)
        st.rerun()


@st.dialog("Supprimer la sauvegarde")
def _supprimer(chemin):
    st.write(f"Supprimer définitivement {chemin.name} ?")
    if st.button("Supprimer", type="primary"):
        chemin.unlink(missing_ok=True)
        st.rerun()


def _basculer(base):
    base.parametres.update_one({"_id": "sauvegarde"}, {"$set": {"auto": st.session_state.sv_auto}}, upsert=True)


def section(c):
    base = c.base
    if st.session_state.get("role") != "Admin":
        st.error("Réservé à l’administrateur.")
        return
    st.html(CSS)
    reglage = base.parametres.find_one({"_id": "sauvegarde"}) or {}
    a, b, d = st.columns(3, gap="medium")
    with a, st.container(key="sv_c0"):
        _titre("database", "Sauvegarder", "Créer une copie de la base de données.")
        if st.button("Créer une sauvegarde", key="sv_creer", icon=":material/download:", type="primary", width="stretch"):
            with st.spinner("Sauvegarde en cours..."):
                chemin = copies.creer(base)
            ui.message(f"Sauvegarde créée : {chemin.name}")
            st.rerun()
    with b, st.container(key="sv_c1"):
        _titre("upload", "Restaurer", "Restaurer la base à partir d’un fichier.")
        if st.button("Choisir un fichier", icon=":material/folder_open:", width="stretch"):
            _restaurer(base)
    with d, st.container(key="sv_c2"):
        _titre("event_repeat", "Sauvegarde automatique", "Planifier des sauvegardes périodiques.")
        x, y = st.columns(2, vertical_alignment="center")
        st.session_state.sv_auto = reglage.get("auto", False)
        x.toggle("Activée", key="sv_auto", on_change=_basculer, args=(base,))
        if y.button("Configurer", icon=":material/settings:", width="stretch"):
            _configurer(base, reglage.get("heure", "23:00"))
    fichiers = sorted(copies.DOSSIER.glob("*.gz"), reverse=True) if copies.DOSSIER.exists() else []
    with st.container(key="sv_liste"):
        _titre("history", "Historique des sauvegardes", "")
        largeurs = [.4, 3.4, 1.6, .9, 1.4, .6, .6]
        with st.container(key="sv_entete"):
            for col, t in zip(st.columns(largeurs), ["#", "Nom du fichier", "Date et heure", "Taille", "Type", "Actions", ""]):
                col.markdown(f"**{t}**" if t else "")
        if not fichiers:
            st.info("Aucune sauvegarde pour le moment.")
        for n, p in enumerate(fichiers[:8], 1):
            infos = p.stat()
            genre = "Automatique" if p.stem.endswith("automatique") else (
                "Avant restauration" if p.stem.endswith("restauration") else "Manuelle")
            with st.container(key=f"sv_l_{n}"):
                k = st.columns(largeurs, vertical_alignment="center")
                k[0].write(str(n))
                k[1].markdown(f":green[:material/database:] {p.name}")
                k[2].write(f"{datetime.fromtimestamp(infos.st_mtime):%d/%m/%Y %H:%M}")
                k[3].write(f"{infos.st_size / 1e6:.1f} Mo")
                k[4].markdown(f":green-badge[{genre}]")
                k[5].download_button("", p.read_bytes(), p.name, "application/gzip", key=f"sv_dl{n}",
                                     icon=":material/download:", help="Télécharger")
                if k[6].button("", key=f"sv_rm{n}", icon=":material/delete:", help="Supprimer"):
                    _supprimer(p)
