"""Connexion des patients. Mots de passe haches, collection "comptes"."""
import hashlib
import hmac
import os
import re

import streamlit as st
from pymongo.errors import DuplicateKeyError

import ui


def _hacher(mot_de_passe, sel):
    return hashlib.pbkdf2_hmac("sha256", mot_de_passe.encode(), sel, 200_000)


def _chiffres(telephone):
    return re.sub(r"\D", "", telephone)[-9:]


def _entrer(numero):
    st.session_state.patient_connecte = numero
    st.session_state.page = "Accueil"
    st.rerun()


def deconnecter():
    st.session_state.pop("patient_connecte", None)
    st.session_state.pop("dernier_rdv", None)
    st.session_state.page = "Accueil"
    st.rerun()


def page(c):
    ui.hero("Votre espace patient", "Connectez-vous pour gérer vos rendez-vous.", "profil")
    _, centre, _ = st.columns([1, 1.6, 1])
    with centre, st.container(key="carte_connexion"):
        entree, nouveau = st.tabs(["Se connecter", "Première connexion"])
        with entree, st.form("connexion"):
            numero = st.text_input("Numéro patient", placeholder="P00001").strip().upper()
            mdp = st.text_input("Mot de passe", type="password")
            if st.form_submit_button("Se connecter", type="primary", width="stretch"):
                compte = c.base.comptes.find_one({"_id": numero})
                if compte and hmac.compare_digest(_hacher(mdp, compte["sel"]), compte["hash"]):
                    _entrer(numero)
                st.error("Numéro ou mot de passe incorrect.")
        with nouveau, st.form("inscription"):
            numero = st.text_input("Numéro patient", placeholder="P00001", key="n_num").strip().upper()
            tel = st.text_input("Téléphone enregistré à la clinique", key="n_tel")
            mdp = st.text_input("Choisissez un mot de passe (8 caractères minimum)", type="password", key="n_mdp")
            if st.form_submit_button("Créer mon mot de passe", type="primary", width="stretch"):
                p = c.patient(numero)
                if len(mdp) < 8:
                    st.error("Le mot de passe doit avoir au moins 8 caractères.")
                elif not p or _chiffres(tel) != _chiffres(p["telephone"]):
                    st.error("Le numéro patient et le téléphone ne correspondent pas.")
                else:
                    sel = os.urandom(16)
                    try:
                        c.base.comptes.insert_one({"_id": numero, "sel": sel, "hash": _hacher(mdp, sel)})
                    except DuplicateKeyError:
                        st.error("Ce compte existe déjà. Utilisez « Se connecter ».")
                    else:
                        _entrer(numero)
