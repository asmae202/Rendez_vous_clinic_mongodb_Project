"""Connexion unique : le role du compte decide de l'interface. Mots de passe haches."""
import hashlib
import hmac
import os
import re

import streamlit as st
from pymongo.errors import DuplicateKeyError

import ui

PREMIERE_PAGE = {
    "Patient": "Accueil",
    "Médecin": "Tableau de bord",
    "Secrétaire": "Dashboard",
    "Admin": "Dashboard"
}

def hacher(mot_de_passe, sel):
    return hashlib.pbkdf2_hmac("sha256", mot_de_passe.encode(), sel, 200_000)


def normaliser(texte):
    texte = texte.strip()
    return texte.upper() if re.fullmatch(r"[pPmM]\d+", texte) else texte.lower()


def _chiffres(telephone):
    return re.sub(r"\D", "", telephone)[-9:]


def _entrer(identifiant, role):
    st.session_state.compte_id = identifiant
    st.session_state.role = role
    st.session_state.page = PREMIERE_PAGE[role]
    st.rerun()


def deconnecter():
    st.session_state.clear()
    st.rerun()


def page(c):
    st.html("""<style>
    .st-key-carte_connexion{padding:2.4rem 2.2rem}
    .cx-img{position:relative;height:500px;border-radius:24px;overflow:hidden;box-shadow:0 8px 30px rgba(16,80,60,.12)}
    .cx-img img{width:100%;height:100%;object-fit:cover}
    .cx-img div{position:absolute;left:0;right:0;bottom:0;padding:3.5rem 1.8rem 1.6rem;color:#fff;
     background:linear-gradient(transparent,rgba(4,70,46,.92))}
    .cx-img b{display:block;font-size:1.9rem;line-height:1.15;margin-bottom:.4rem}
    .cx-t{font-size:2rem;font-weight:800;color:#101a33}.cx-s{color:#56617a;margin-bottom:.6rem}
    </style>""")
    gauche, droite = st.columns([1.15, 1], gap="large", vertical_alignment="center")
    gauche.html('<div class="cx-img"><img src="app/static/accueil.jpg" alt=""><div><b>Votre santé, simplement.</b>'
                'Rendez-vous, agenda et dossiers au même endroit.</div></div>')
    with droite, st.container(key="carte_connexion"):
        st.html('<div class="cx-t">Bienvenue</div><div class="cx-s">Connectez-vous à votre espace.</div>')
        with st.form("connexion"):
            identifiant = normaliser(st.text_input("Identifiant", placeholder="Votre identifiant",
                                                   icon=":material/person:"))
            mdp = st.text_input("Mot de passe", type="password", placeholder="Votre mot de passe",
                                icon=":material/lock:")
            if st.form_submit_button("Se connecter", type="primary", width="stretch"):
                compte = c.base.comptes.find_one({"_id": identifiant})
                if compte and hmac.compare_digest(hacher(mdp, compte["sel"]), compte["hash"]):
                    _entrer(identifiant, compte.get("role", "Patient"))
                st.error("Identifiant ou mot de passe incorrect.")
        with st.expander("Mot de passe oublié ?"), st.form("oubli"):
            st.caption("Réservé aux patients. Le personnel s'adresse à l'administrateur.")
            numero_o = normaliser(st.text_input("Numéro patient", placeholder="P00001", key="o_num"))
            tel_o = st.text_input("Téléphone enregistré à la clinique", key="o_tel")
            mdp_o = st.text_input("Nouveau mot de passe (8 caractères minimum)", type="password", key="o_mdp")
            if st.form_submit_button("Changer le mot de passe", width="stretch"):
                p = c.patient(numero_o)
                if len(mdp_o) < 8:
                    st.error("Le mot de passe doit avoir au moins 8 caractères.")
                elif not p or _chiffres(tel_o) != _chiffres(p["telephone"]):
                    st.error("Le numéro patient et le téléphone ne correspondent pas.")
                else:
                    sel = os.urandom(16)
                    r = c.base.comptes.update_one({"_id": numero_o},
                                                  {"$set": {"sel": sel, "hash": hacher(mdp_o, sel)}})
                    if r.matched_count:
                        st.success("Mot de passe changé. Connectez-vous avec le nouveau.")
                    else:
                        st.error("Aucun compte : utilisez « Activer mon compte ».")
        with st.expander("Première visite ? Activer mon compte"), st.form("inscription"):
            numero = normaliser(st.text_input("Numéro patient", placeholder="P00001", key="n_num"))
            tel = st.text_input("Téléphone enregistré à la clinique", key="n_tel")
            nouveau = st.text_input("Mot de passe (8 caractères minimum)", type="password", key="n_mdp")
            if st.form_submit_button("Activer mon compte", width="stretch"):
                p = c.patient(numero)
                if len(nouveau) < 8:
                    st.error("Le mot de passe doit avoir au moins 8 caractères.")
                elif not p or _chiffres(tel) != _chiffres(p["telephone"]):
                    st.error("Le numéro patient et le téléphone ne correspondent pas.")
                else:
                    sel = os.urandom(16)
                    try:
                        c.base.comptes.insert_one({"_id": numero, "role": "Patient", "sel": sel,
                                                   "hash": hacher(nouveau, sel)})
                    except DuplicateKeyError:
                        st.error("Ce compte existe déjà. Utilisez « Se connecter ».")
                    else:
                        _entrer(numero, "Patient")
