"""Section Sauvegarde et restauration des parametres (meme style que la page Consultations)."""
from datetime import time

import streamlit as st

import audit
import copies
import ui
from vues.admin_patients import _cellule, _numeros

PAR_PAGE = 5
LARGEURS = [1.8, .9, 1.4, 1, .9]
GENRES = {"manuelle": "Manuelle", "automatique": "Automatique", "avant_restauration": "Avant restauration"}
CSS = """<style>
.st-key-sv_creer_carte,.st-key-sv_restaurer_carte,.st-key-carte_liste{background:#fff;border-radius:18px;padding:1rem 1.1rem}
.st-key-sv_creer_carte,.st-key-sv_restaurer_carte{min-height:290px}
.st-key-carte_liste [data-testid="stVerticalBlock"]{gap:.25rem}
.st-key-entete{background:#eaf6f1;border-radius:10px;padding:.2rem .6rem}
[class*="st-key-ligne_"]{border-bottom:1px solid #edf2f4;padding:.2rem .6rem}
.cf-c{display:flex;align-items:center;height:36px;white-space:nowrap;overflow:hidden;color:#0b1446}
[class*="st-key-act_"] button{width:38px;min-height:34px;height:34px;padding:0;border:none;border-radius:10px;background:#e2f6ed;color:#008F3D}
[class*="st-key-act_del"] button{background:#fde6e8;color:#c62828}
.st-key-pagination button{min-width:40px;min-height:40px;border-radius:10px}
</style>"""


@st.dialog("Restaurer la sauvegarde")
def _restaurer(base, contenu):
    st.warning("Les données actuelles seront remplacées. Une copie de l’état actuel est faite juste avant. "
               "Personne ne doit utiliser l’application pendant la restauration.")
    if st.button("Confirmer la restauration", type="primary"):
        try:
            with st.spinner("Restauration en cours, ne fermez pas la page..."):
                copies.restaurer(base, contenu)
        except Exception as err:
            audit.log_activity("RESTAURATION", "SAUVEGARDE", "Restauration des données.", "FAILED")
            st.error(f"Échec : {err}")
        else:
            audit.log_activity("RESTAURATION", "SAUVEGARDE", "Restauration des données.")
            st.cache_data.clear()
            ui.message("Base restaurée")
            st.rerun()


@st.dialog("Supprimer la sauvegarde")
def _supprimer(base, nom):
    st.write(f"Supprimer définitivement {nom} ?")
    if st.button("Supprimer", type="primary"):
        copies.supprimer(base, nom)
        audit.log_activity("SUPPRESSION", "SAUVEGARDE", f"Suppression d’une sauvegarde ({nom}).", entity_id=nom)
        st.rerun()


def _automatique(base):
    reglage = base.parametres.find_one({"_id": "sauvegarde"}) or {}
    a, b = st.columns(2, vertical_alignment="center")
    active = a.toggle("Sauvegarde automatique", reglage.get("auto", False))
    heure = b.time_input("Heure", time.fromisoformat(reglage.get("heure", "23:00")),
                         disabled=not active, label_visibility="collapsed")
    nouveau = {"auto": active, "heure": f"{heure:%H:%M}"}
    if nouveau != {"auto": reglage.get("auto", False), "heure": reglage.get("heure", "23:00")}:
        base.parametres.update_one({"_id": "sauvegarde"}, {"$set": nouveau}, upsert=True)
        audit.log_activity("MODIFICATION", "SAUVEGARDE", "Réglage de la sauvegarde automatique.")


def _historique(base):
    total = base[copies.HISTORIQUE].count_documents({})
    pages = max(1, -(-total // PAR_PAGE))
    n = st.session_state.sv_page = min(st.session_state.get("sv_page", 1), pages)
    liste = list(base[copies.HISTORIQUE].find().sort("date", -1).skip((n - 1) * PAR_PAGE).limit(PAR_PAGE))

    with st.container(key="carte_liste"):
        st.markdown("#### Historique des sauvegardes")
        with st.container(key="entete"):
            for col, t in zip(st.columns(LARGEURS), ["Date et heure", "Taille", "Type", "Statut", "Actions"]):
                col.html(f'<div class="cf-c"><b>{t}</b></div>')
        for x in liste:
            chemin, cle = copies.DOSSIER / x["_id"], x["_id"].replace(".", "_")
            with st.container(key=f"ligne_{cle}"):
                col = st.columns(LARGEURS, vertical_alignment="center")
                col[0].html(_cellule(f"{x['date']:%d/%m/%Y à %H:%M}"))
                col[1].html(_cellule(f"{x['taille'] / 1e6:.1f} Mo"))
                col[2].html(_cellule(GENRES.get(x["genre"], x["genre"])))
                col[3].html(f'<span class="cf-b {"vert" if x["statut"] == "Réussie" else "rouge"}">{x["statut"]}</span>')
                with col[4].container(key=f"actions_{cle}", horizontal=True, gap="small"):
                    if chemin.exists():
                        st.download_button("", chemin.read_bytes(), x["_id"], "application/gzip",
                                           key=f"act_dl_{cle}", icon=":material/download:", help="Télécharger")
                    if st.button("", key=f"act_del_{cle}", icon=":material/delete:", help="Supprimer"):
                        _supprimer(base, x["_id"])
        if not liste:
            st.info("Aucune sauvegarde pour le moment.")

    with st.container(horizontal=True, horizontal_alignment="distribute", vertical_alignment="center"):
        debut = (n - 1) * PAR_PAGE + 1 if total else 0
        st.caption(f"Affichage de {debut} à {(n - 1) * PAR_PAGE + len(liste)} sur {total} sauvegardes",
                   width="content")
        with st.container(key="pagination", horizontal=True, width="content", gap="small"):
            def aller(p):
                st.session_state.sv_page = p
            st.button("", key="sv_prec", icon=":material/chevron_left:", disabled=n == 1, on_click=aller, args=(n - 1,))
            for j, p in enumerate(_numeros(n, pages)):
                if p is None:
                    st.button("…", key=f"sv_pts_{j}", type="tertiary", disabled=True)
                else:
                    st.button(str(p), key=f"sv_page_{p}", type="primary" if p == n else "secondary",
                              on_click=aller, args=(p,))
            st.button("", key="sv_suiv", icon=":material/chevron_right:", disabled=n == pages,
                      on_click=aller, args=(n + 1,))


def section(c):
    base = c.base
    if st.session_state.get("role") != "Admin":
        st.error("Réservé à l’administrateur.")
        return
    st.html(CSS)
    copies.synchroniser(base)
    a, b = st.columns(2, gap="medium")
    with a, st.container(key="sv_creer_carte"):
        st.markdown("#### :green[:material/database:] Sauvegarde des données\n"
                    "Créez une copie de toutes les données de la clinique.")
        if st.button("Lancer une sauvegarde", icon=":material/download:", type="primary", width="stretch"):
            try:
                with st.spinner("Sauvegarde en cours..."):
                    chemin = copies.creer(base)
            except Exception as err:
                audit.log_activity("SAUVEGARDE", "SAUVEGARDE", "Sauvegarde des données.", "FAILED")
                st.error(f"Échec de la sauvegarde : {err}")
            else:
                audit.log_activity("SAUVEGARDE", "SAUVEGARDE",
                                   f"Sauvegarde des données ({chemin.stat().st_size / 1e6:.1f} Mo).", entity_id=chemin.name)
                ui.message(f"Sauvegarde créée : {chemin.name}")
                st.rerun()
        _automatique(base)
    with b, st.container(key="sv_restaurer_carte"):
        st.markdown("#### :green[:material/history:] Restauration des données\n"
                    "Restaurez vos données à partir d’une sauvegarde existante.")
        fichier = st.file_uploader("Fichier de sauvegarde (.gz)", ["gz"], label_visibility="collapsed")
        if st.button("Restaurer", icon=":material/history:", disabled=fichier is None, width="stretch"):
            _restaurer(base, fichier.getvalue())
    _historique(base)
