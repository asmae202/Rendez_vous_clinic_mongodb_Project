"""Securite du compte : double authentification (TOTP, RFC 6238) et sessions actives."""
import base64
import hashlib
import hmac
import io
import os
import secrets
import struct
import time
from datetime import datetime, timedelta
from html import escape as e
from urllib.parse import quote

import streamlit as st

import audit
import ui

DUREE_SESSION = timedelta(hours=12)


# ---------------- TOTP ----------------
def nouveau_secret():
    return base64.b32encode(os.urandom(20)).decode()


def code_totp(secret, pas):
    h = hmac.new(base64.b32decode(secret), struct.pack(">Q", pas), hashlib.sha1).digest()
    i = h[-1] & 15
    return f"{(struct.unpack('>I', h[i:i + 4])[0] & 0x7FFFFFFF) % 1_000_000:06d}"


def pas_valide(secret, code, dernier=0):
    """Pas de 30 s correspondant au code (tolerance +/- 30 s), sinon None. Un code ne sert qu'une fois."""
    code = code.strip().replace(" ", "")
    actuel = int(time.time()) // 30
    for pas in (actuel - 1, actuel, actuel + 1):
        if pas > dernier and hmac.compare_digest(code_totp(secret, pas).encode(), code.encode()):
            return pas
    return None


def verifier_compte(base, compte_id, code):
    """Verifie un code pour un compte protege ; 5 erreurs bloquent 5 minutes. Retourne une erreur ou None."""
    u = base.comptes.find_one({"_id": compte_id}) or {}
    if u.get("totp_bloque", datetime.min) > datetime.now():
        return "Trop d’essais. Réessayez dans quelques minutes."
    pas = pas_valide(u["totp_secret"], code, u.get("totp_dernier", 0))
    if pas:
        base.comptes.update_one({"_id": compte_id}, {"$set": {"totp_dernier": pas, "totp_echecs": 0}})
        return None
    echecs = u.get("totp_echecs", 0) + 1
    champs = {"totp_echecs": echecs}
    if echecs >= 5:
        champs = {"totp_echecs": 0, "totp_bloque": datetime.now() + timedelta(minutes=5)}
    base.comptes.update_one({"_id": compte_id}, {"$set": champs})
    return "Code incorrect."


# ---------------- Sessions ----------------
def suivre(base):
    """Enregistre la session de cet onglet ; deconnecte si elle a ete revoquee."""
    if not st.session_state.get("role"):
        return
    maintenant = datetime.now()
    sid = st.session_state.get("sid")
    if not sid:
        base.sessions.delete_many({"vu": {"$lt": maintenant - DUREE_SESSION}})
        sid = st.session_state.sid = secrets.token_urlsafe(24)
        base.sessions.insert_one({
            "_id": sid, "compte_id": st.session_state.compte_id, "debut": maintenant, "vu": maintenant,
            "appareil": st.context.headers.get("User-Agent", ""),
            "ip": getattr(st.context, "ip_address", None) or "localhost"})
    elif not base.sessions.update_one({"_id": sid}, {"$set": {"vu": maintenant}}).matched_count:
        st.session_state.clear()
        st.rerun()


def _appareil(agent):
    navigateur = next((n for c, n in (("Edg/", "Edge"), ("Firefox/", "Firefox"), ("Chrome/", "Chrome"),
                                      ("Safari/", "Safari")) if c in agent), "Navigateur inconnu")
    systeme = next((n for c, n in (("Android", "Android"), ("iPhone", "iPhone"), ("Windows", "Windows"),
                                   ("Mac OS", "macOS"), ("Linux", "Linux")) if c in agent), "système inconnu")
    return f"{navigateur} sur {systeme}"


# ---------------- Fenetres ----------------
def _fermer():
    st.session_state.pop("totp_attente", None)
    st.rerun()


@st.dialog("Activer l’authentification à deux facteurs", on_dismiss="rerun")
def _activer(c):
    import segno  # pip install segno

    moi = st.session_state.compte_id
    secret = st.session_state.setdefault("totp_attente", nouveau_secret())
    uri = f"otpauth://totp/CliniqueFlow:{quote(moi)}?secret={secret}&issuer=CliniqueFlow"
    image = io.BytesIO()
    segno.make(uri, error="h").save(image, kind="png", scale=5, border=2)
    qr = base64.b64encode(image.getvalue()).decode()
    g, d = st.columns([1.4, 1], vertical_alignment="center")
    g.markdown("**:green-badge[1] Scannez le QR code**  \nOuvrez Google Authenticator et scannez ce code.\n\n"
               "**:green-badge[2] Entrez le code de vérification**  \n"
               "Saisissez le code à 6 chiffres généré par l’application.")
    d.html(f'<div class="cf-qr"><img src="data:image/png;base64,{qr}" alt="QR code"><i>{ui.LOGO}</i></div>'
           '<style>.cf-qr{position:relative;width:180px;margin:auto}.cf-qr>img{width:100%;display:block}'
           '.cf-qr i{position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);width:34px;height:34px;'
           'background:#fff;display:flex;align-items:center;justify-content:center}'
           '.cf-qr i svg,.cf-qr i img{width:30px;height:30px}</style>')
    with st.form("f_2fa", border=False):
        code = st.text_input("Code à 6 chiffres", max_chars=6, placeholder="Code à 6 chiffres",
                             icon=":material/verified_user:", label_visibility="collapsed")
        a, b = st.columns(2)
        annuler = a.form_submit_button("Annuler", width="stretch")
        ok = b.form_submit_button("Activer", type="primary", width="stretch")
    if annuler:
        _fermer()
    if ok:
        pas = pas_valide(secret, code)
        if not pas:
            audit.log_activity("MODIFICATION", "SECURITE", "Activation de la double authentification.", "FAILED")
            st.error("Code incorrect. Vérifiez l’heure du téléphone et réessayez.")
        else:
            c.base.comptes.update_one({"_id": moi}, {"$set": {
                "totp_secret": secret, "totp_actif": True, "totp_dernier": pas, "totp_echecs": 0}})
            audit.log_activity("MODIFICATION", "SECURITE", "Activation de la double authentification.")
            c.journaliser(f"Double authentification activée : {moi}", "settings")
            ui.message("Double authentification activée")
            _fermer()


@st.dialog("Désactiver l’authentification à deux facteurs", on_dismiss="rerun")
def _desactiver(c):
    moi = st.session_state.compte_id
    with st.form("f_2fa_off", border=False):
        code = st.text_input("Code actuel de Google Authenticator", max_chars=6)
        a, b = st.columns(2)
        annuler = a.form_submit_button("Annuler", width="stretch")
        ok = b.form_submit_button("Désactiver", type="primary", width="stretch")
    if annuler:
        st.rerun()
    if ok:
        erreur = verifier_compte(c.base, moi, code)
        if erreur:
            audit.log_activity("MODIFICATION", "SECURITE", "Désactivation de la double authentification.", "FAILED")
            st.error(erreur)
        else:
            c.base.comptes.update_one({"_id": moi}, {"$set": {"totp_actif": False},
                                                     "$unset": {"totp_secret": "", "totp_dernier": ""}})
            audit.log_activity("MODIFICATION", "SECURITE", "Désactivation de la double authentification.")
            c.journaliser(f"Double authentification désactivée : {moi}", "settings")
            ui.message("Double authentification désactivée")
            st.rerun()


@st.dialog("Appareils connectés", width="large", on_dismiss="rerun")
def _appareils(c):
    requete = {"compte_id": st.session_state.compte_id, "vu": {"$gte": datetime.now() - DUREE_SESSION}}
    zone = st.container()
    for s in c.base.sessions.find(requete).sort("vu", -1):
        courante = s["_id"] == st.session_state.get("sid")
        g, d = zone.columns([4, 1], vertical_alignment="center")
        g.markdown(f"**{_appareil(s['appareil'])}**{'  :green-badge[Cette session]' if courante else ''}  \n"
                   f"{e(s['ip'])}, connexion le {s['debut']:%d/%m/%Y %H:%M}, "
                   f"dernière activité {s['vu']:%d/%m %H:%M}")
        if not courante and d.button("Déconnecter", key=f"sess_{s['_id']}"):
            c.base.sessions.delete_one({"_id": s["_id"], "compte_id": st.session_state.compte_id})
            audit.log_activity("DECONNEXION", "SECURITE", "Déconnexion d’une session à distance.")
            st.rerun(scope="fragment")


# ---------------- Page ----------------
CSS = """<style>
[class*="st-key-sec_"]{background:#fff;border:1px solid #e6ebf2;border-radius:16px;padding:1.6rem 2rem}
.cf-sec2{display:flex;align-items:center;gap:1.4rem;color:#56617a;font-size:18px}
.cf-sec2 i{flex:0 0 72px;height:72px;border-radius:14px;background:#d9fbe0;display:flex;align-items:center;justify-content:center}
.cf-sec2 b{display:block;font-size:23px;color:#101a33}
.st-key-sec_app button{border:1px solid #008F3D;color:#008F3D;border-radius:12px;min-height:46px}
</style>"""
BOUCLIER = '<path d="M12 3l8 3v5c0 5-3.500 8.500-8 10-4.500-1.500-8-5-8-10V6zM8.500 12l2.500 2.500 4.500-5"/>'
PORTABLE = '<path d="M5 5h14v10H5zM2 19h20"/>'


def _bloc(dessin, titre, texte):
    icone = ui.image_svg(f'<g fill="none" stroke="#008F3D" stroke-width="2" stroke-linecap="round" '
                         f'stroke-linejoin="round">{dessin}</g>', "0 0 24 24", 40, 40)
    st.html(f'<div class="cf-sec2"><i>{icone}</i><div><b>{titre}</b>{texte}</div></div>')


def _bascule():
    st.session_state.dlg_2fa = "on" if st.session_state.t_2fa else "off"
    st.session_state.pop("totp_attente", None)


def page(c):
    st.html(CSS)
    u = c.base.comptes.find_one({"_id": st.session_state.compte_id}) or {}
    st.session_state.t_2fa = bool(u.get("totp_actif"))
    with st.container(key="sec_2fa"):
        g, d = st.columns([8, 1], vertical_alignment="center")
        with g:
            _bloc(BOUCLIER, "Authentification à deux facteurs (2FA)",
                  "Ajouter une vérification supplémentaire lors de la connexion.")
        d.toggle("Double authentification", key="t_2fa", on_change=_bascule, label_visibility="collapsed")
    with st.container(key="sec_app"):
        g, d = st.columns([3, 1], vertical_alignment="center")
        with g:
            _bloc(PORTABLE, "Appareils connectés",
                  "Consultez et gérez les appareils qui accèdent à votre compte.")
        gerer = d.button("Gérer les appareils", icon=":material/open_in_new:", width="stretch")
    demande = st.session_state.pop("dlg_2fa", None)
    if demande == "on":
        _activer(c)
    elif demande == "off":
        _desactiver(c)
    elif gerer:
        _appareils(c)
