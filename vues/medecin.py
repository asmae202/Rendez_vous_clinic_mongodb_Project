"""Interface MEDECIN : tableau de bord, agenda (A3), comptes rendus, dossiers patients (A4) et profil."""
from datetime import date, datetime, timedelta
from html import escape as e
from urllib.parse import quote

import streamlit as st

import ui
from donnees_reference import SPECIALITES
from schema import APRES_MIDI, MATIN
from services import TYPE_COMPTE_RENDU, TYPES_DOCUMENT, verifier_fichier
from vues.commun import age

PAR_PAGE = 8
FILTRES = {"Tous": None, "En attente": "EN_ATTENTE", "Confirmé": "CONFIRME", "Terminé": "TERMINE",
           "Annulé": "ANNULE", "Absent": "ABSENT"}

# icones dessinees en traits (memes dessins que le reste du theme)
TRAITS = {
    "accueil": '<path d="M3 11l9-8 9 8M5 10v10h5v-6h4v6h5V10"/>',
    "agenda": '<rect x="3" y="5" width="18" height="16" rx="3"/><path d="M3 10h18M8 3v4M16 3v4"/>',
    "rapport": '<rect x="5" y="4" width="14" height="17" rx="2"/><path d="M9 4V3h6v1M9 11h6M9 15h4"/>',
    "patients": '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20c0-4 3-6 6.5-6s6.5 2 6.5 6M16 5a3.5 3.5 0 0 1 0 6.5M18 14.5c2.2.8 3.5 2.7 3.5 5.5"/>',
    "profil": '<circle cx="12" cy="8" r="4"/><path d="M4 21c0-5 4-7 8-7s8 2 8 7"/>',
    "horloge": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    "coche": '<circle cx="12" cy="12" r="9"/><path d="M8 12l3 3 5-6"/>',
}


def _svg(nom, couleur="#0b8a5c", taille=28):
    return ui.image_svg(f'<g fill="none" stroke="{couleur}" stroke-width="1.9" stroke-linecap="round" '
                        f'stroke-linejoin="round">{TRAITS[nom]}</g>', "0 0 24 24", taille, taille)


def _url(nom, couleur):
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{couleur}" '
           f'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">{TRAITS[nom]}</svg>')
    return f'url("data:image/svg+xml,{quote(svg)}")'


MENU = {"Tableau-de-bord": "accueil", "Mon-agenda": "agenda", "Comptes-rendus": "rapport",
        "Dossiers-patients": "patients", "Profil": "profil"}

# Theme de l'espace medecin, le meme que celui de l'administrateur. Charge sur ces pages seulement.
STYLE = """<style>
.stMainBlockContainer{max-width:1440px;padding:0 3rem 5rem}
.st-key-nav{border-radius:0;box-shadow:0 0 0 100vmax #fff;clip-path:inset(0 -100vmax);padding:.75rem 0}
.stMainBlockContainer [data-testid="stVerticalBlock"]{gap:.8rem}
.cf-logo span::after{content:"Gestion clinique intelligente";display:block;font-size:.72rem;font-weight:500;letter-spacing:0;color:#26314a}
[class*="st-key-menu_"] button::before{content:"";width:18px;height:18px;margin-right:.45rem;flex:none;background:no-repeat center/contain}
[class*="st-key-carte"]{padding:.95rem 1.2rem}
.cf-adm{position:relative;height:118px;margin-top:.8rem;display:flex;align-items:center;padding-left:1.4rem;overflow:hidden;background:#fff;border-radius:18px}
.cf-adm img{position:absolute;right:0;top:0;height:100%;width:62%;object-fit:cover;-webkit-mask-image:linear-gradient(90deg,transparent,#000 18%);mask-image:linear-gradient(90deg,transparent,#000 18%)}
.cf-adm div{position:relative;border-left:5px solid #0b8a5c;padding-left:1.1rem;color:#26314a}
.cf-adm b{display:block;font-size:2rem;line-height:1.15;color:#101a33}
.cf-kpi{display:flex;align-items:center;gap:1rem}
.cf-kpi .i{width:60px;height:60px;border-radius:50%;display:flex;align-items:center;justify-content:center;flex:none}
.cf-kpi .v{font-size:1.75rem;font-weight:800;color:#101a33;line-height:1.1}
.cf-tm{margin-top:1rem;color:#56617a}.cf-tm b{display:block;font-size:1.65rem;line-height:1.2;color:#101a33}
.md-k{display:grid;grid-template-columns:repeat(4,1fr);gap:.8rem}.md-k>div{background:#fff;border-radius:14px;padding:.75rem 1.1rem;box-shadow:0 4px 16px rgba(16,80,60,.06)}
.md-k span{color:#56617a;font-size:.82rem}.md-k b{display:block;font-size:1.55rem;color:#101a33;line-height:1.25}
.md-bar{height:6px;border-radius:99px;background:#e2f6ed;margin-top:.4rem;overflow:hidden}.md-bar i{display:block;height:100%;background:#0b8a5c}
.md-next{display:flex;flex-wrap:wrap;gap:.6rem 2.4rem;align-items:center;background:#0f3d32;color:#fff;border-radius:14px;padding:.85rem 1.3rem}
.md-next small{display:block;color:#a9d5c6;font-size:.75rem;text-transform:uppercase}.md-next .h{font-size:1.65rem;font-weight:750}
[class*="st-key-liste_jour"] button{justify-content:flex-start;border-radius:12px!important;min-height:3rem}
[class*="st-key-liste_jour"] button>div{justify-content:flex-start;width:100%}
[class*="st-key-liste_jour"] button[kind="primary"]{background:#e2f6ed;color:#101a33;border-color:#0b8a5c}
.md-w{display:grid;grid-template-columns:56px repeat(6,minmax(112px,1fr));min-width:760px;font-size:.82rem}
.md-w>div{border-bottom:1px solid #eef1f4;border-left:1px solid #eef1f4;min-height:38px;padding:3px}
.md-w .hh{border-left:none;color:#56617a;padding-top:9px}
.md-w .jj{text-align:center;font-weight:700;color:#101a33;padding:.45rem 0;border-left:none}.md-w .jj.on{color:#0b8a5c;background:#e2f6ed;border-radius:9px 9px 0 0}
.md-ev{border-radius:6px;padding:5px 7px;border-left:3px solid;font-weight:650;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.md-CONFIRME{background:#ecfdf3;border-color:#12a150;color:#07633f}.md-EN_ATTENTE{background:#fff7e6;border-color:#f0a500;color:#7a4d00}
.md-TERMINE{background:#eff6ff;border-color:#3b82f6;color:#134f86}.md-ABSENT{background:#f2f4f7;border-color:#98a2b3;color:#475467}
[data-testid="stAppViewContainer"]{background:#f5f7f8}
[data-testid="stAppViewContainer"]::after,[data-testid="stAppViewContainer"]::before{display:none}
.st-key-burger{position:absolute;left:.6rem;top:1.15rem;z-index:20;width:auto}
.st-key-burger button{border:1px solid #e3e8ec;border-radius:8px!important;background:#fff;min-height:2.4rem}
.st-key-nav{padding-left:.4rem}
.st-key-nav .cf-logo{margin-left:1.3rem}
.st-key-carte_semaine button>div{justify-content:flex-start;width:100%}
[class*="st-key-carte"]{border:1px solid #e3e8ec!important;border-radius:10px!important;box-shadow:none!important}
.st-key-carte_entete{position:sticky;top:0;z-index:15;background:#fff}
.cf-pat{display:flex;flex-wrap:wrap;align-items:center;gap:.4rem 2.2rem}.cf-pat small{display:block;color:#56617a;font-size:.75rem}.cf-pat b{color:#101a33}
.cf-th{color:#56617a;font-size:.76rem;font-weight:700;text-transform:uppercase}
[class*="st-key-ligne_"]{border-top:1px solid #edf0f2;padding:.3rem 0}
[class*="st-key-ligne_"] button{min-height:2rem;padding:.15rem .7rem}
.st-key-carte_semaine [data-testid="stVerticalBlock"]{gap:0}
.st-key-carte_semaine [data-testid="stHorizontalBlock"]{gap:4px;border-top:1px solid #edf0f2;min-height:2.3rem;align-items:center}
.st-key-carte_semaine button{justify-content:flex-start;min-height:1.95rem;padding:0 .5rem;border:0;border-left:3px solid;border-radius:5px!important;font-size:.8rem}
.st-key-carte_semaine button p{font-size:.8rem;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
[class*="st-key-w_CONFIRME"] button{background:#e7f7ee;border-color:#12a150;color:#07633f}
[class*="st-key-w_EN_ATTENTE"] button{background:#fff4dc;border-color:#f0a500;color:#7a4d00}
[class*="st-key-w_TERMINE"] button{background:#e8f1fd;border-color:#3b82f6;color:#134f86}
[class*="st-key-w_ABSENT"] button{background:#eef0f3;border-color:#98a2b3;color:#475467}
.cf-sec{display:flex;align-items:center;gap:.7rem;font-weight:750;font-size:1.2rem;color:#101a33}
.md-date{width:64px;height:64px;border-radius:14px;background:#e2f6ed;color:#07694a;display:flex;flex-direction:column;align-items:center;justify-content:center;line-height:1.15;flex:none}
.md-date b{font-size:1.25rem}
.md-rdv{display:flex;align-items:center;gap:1.1rem;color:#56617a}.md-rdv strong{display:block;color:#101a33;font-size:1.08rem}
.md-s{color:#56617a;font-size:.9rem}
.md-al{background:#fde3e6;color:#9b1c31;border-radius:10px;padding:.5rem .8rem;font-size:.92rem}
.md-txt{color:#26314a;white-space:pre-wrap}.md-txt small{display:block;color:#56617a;font-weight:650;margin-top:.5rem}
[class*="st-key-carte_pat"] button,[class*="st-key-carte_rdvs"] button{justify-content:flex-start;border-radius:12px!important;text-align:left}
[class*="st-key-carte_pat"] button>div,[class*="st-key-carte_rdvs"] button>div{justify-content:flex-start;width:100%}
[class*="st-key-carte_pat"] button[kind="secondary"],[class*="st-key-carte_rdvs"] button[kind="secondary"]{border-color:#e6eef0}
[class*="st-key-carte_pat"] button[kind="primary"],[class*="st-key-carte_rdvs"] button[kind="primary"]{background:#e2f6ed;color:#07633f;border-color:#0b8a5c}
""" + "".join(
    f'.st-key-menu_{cle} button::before{{background-image:{_url(ic, "#101a33")}}}'
    f'.st-key-menu_{cle} button[kind="primary"]::before{{background-image:{_url(ic, "#ffffff")}}}'
    for cle, ic in MENU.items()) + "</style>"


# ----------------------------------------------------------------- composants
def _page(c, titre, sous="", bandeau=False):
    """Style, feuilles et bandeau. Renvoie la fiche du medecin connecte."""
    st.html(STYLE)
    cache = st.session_state.get("menu_cache", False)
    if st.button("", key="burger", icon=":material/menu:", help="Afficher le menu" if cache else "Cacher le menu"):
        st.session_state.menu_cache = not cache
        st.rerun()
    if cache:
        st.html('<style>[class*="st-key-menu_"]{display:none}</style>')
    moi = c.medecin(st.session_state.compte_id)
    titre, sous = e(titre.format(nom=moi["nom"])), e(sous or moi["nom"] + " · " + moi["specialite"])
    if bandeau:
        st.html(f'<div class="cf-adm"><img src="app/static/admin_hero.jpg" alt=""><div><b>{titre}</b>{sous}</div></div>')
    else:
        st.html(f'<div class="cf-tm"><b>{titre}</b>{sous}</div>')
    return moi


def _section(titre, icone):
    st.html(f'<div class="cf-sec">{_svg(icone)}{e(titre)}</div>')


def _entete_patient(p, champs=()):
    """Bandeau patient, qui reste visible quand on fait defiler la page."""
    infos = [("Patient", p["nom"]), ("Identifiant", p["_id"]), ("Âge", f"{age(p)} ans"),
             ("Téléphone", p["telephone"]), *champs]
    alerte = f'<span class="md-al"><b>Allergies :</b> {e(", ".join(p["allergies"]))}</span>' if p["allergies"] else ""
    st.html('<div class="cf-pat">' + "".join(f"<div><small>{e(t)}</small><b>{e(str(v))}</b></div>" for t, v in infos)
            + alerte + "</div>")


def _kpi(cle, icone, couleur, fond, valeur, libelle):
    with st.container(key=f"carte_k_{cle}"):
        st.html(f'<div class="cf-kpi"><div class="i" style="background:{fond}">{_svg(icone, couleur, 32)}</div>'
                f'<div><div class="v">{ui.nombre(valeur)}</div><div>{libelle}</div></div></div>')


def _commence(r):
    return datetime.combine(r["date"].date(), datetime.strptime(r["heure"], "%H:%M").time()) <= datetime.now()


def _ouvrir(r):
    st.session_state.detail = (st.session_state.page, r["_id"])
    st.rerun()


def _detail_demande(c):
    """Si un rendez-vous est ouvert depuis la page courante, on affiche son detail."""
    ouvert = st.session_state.get("detail")
    if ouvert and ouvert[0] == st.session_state.page:
        _detail(c, ouvert[1])
        return True
    return False


@st.dialog("Confirmation")
def _confirmer(question, action, succes):
    st.write(question)
    a, b = st.columns(2)
    if a.button("Non", width="stretch"):
        st.rerun()
    if b.button("Oui", type="primary", width="stretch"):
        action()
        ui.message(succes)
        st.rerun()


COLONNES = [1.3, 2, 1.6, 1, 2.2]


def _entetes(colonnes, titres):
    for col, t in zip(st.columns(colonnes), titres):
        col.html(f'<div class="cf-th">{t}</div>')


def _ligne_rdv(c, r):
    """Une ligne de tableau : heure, patient, motif, statut et les actions permises."""
    medecin_id, nom = st.session_state.compte_id, r["patient"]["nom"]
    with st.container(key=f"ligne_{r['_id']}"):
        a, b, m, d, x = st.columns(COLONNES, vertical_alignment="center")
        a.html(f'<b>{r["heure"]}</b> <span class="md-s">· {r["date"]:%d/%m}</span>')
        b.html(f"<b>{e(nom)}</b>")
        m.html(f'<span class="md-s">{e(r.get("motif") or "—")}</span>')
        d.html(ui.badge(r["statut"]))
        with x, st.container(horizontal=True, horizontal_alignment="right", gap="small"):
            if r["statut"] == "EN_ATTENTE" and st.button("Confirmer", key=f"l_ok_{r['_id']}"):
                _confirmer(f"Confirmer le rendez-vous de {nom} ?",
                           lambda: c.confirmer_par_medecin(r["_id"], medecin_id), "Rendez-vous confirmé")
            if r["statut"] in ("EN_ATTENTE", "CONFIRME") and not _commence(r) and st.button("Annuler", key=f"l_non_{r['_id']}"):
                _confirmer(f"Annuler le rendez-vous de {nom} ? Le créneau sera libéré.",
                           lambda: c.annuler_par_medecin(r["_id"], medecin_id), "Rendez-vous annulé")
            if st.button("Détail", key=f"l_det_{r['_id']}", icon=":material/visibility:"):
                _ouvrir(r)


def _pagination(cle, total, taille):
    pages = max(1, -(-total // taille))
    n = min(st.session_state.get(cle, 0), pages - 1)
    with st.container(horizontal=True, horizontal_alignment="center", vertical_alignment="center"):
        if st.button("Précédent", key=f"{cle}_p", disabled=n == 0):
            st.session_state[cle] = n - 1
            st.rerun()
        st.caption(f"Page {n + 1} sur {ui.nombre(pages)}")
        if st.button("Suivant", key=f"{cle}_s", disabled=n >= pages - 1):
            st.session_state[cle] = n + 1
            st.rerun()


def _documents(c, patient_id, documents, prefixe):
    """Liste de documents avec telechargement (pas de suppression)."""
    for x in documents:
        m = x["metadata"]
        a, b = st.columns([3, 1.2], vertical_alignment="center")
        auteur = m["medecin"]["nom"] if m.get("medecin") else "Envoyé par le patient"
        a.html(f'<b>{e(m.get("titre") or x["filename"])}</b><div class="md-s">{e(m["type"])} · '
               f'{ui.date_fr(x["uploadDate"], court=True)} · {e(auteur)}</div>')
        b.download_button("Télécharger", c.lire_document(x["_id"], patient_id, st.session_state.compte_id),
                          file_name=x["filename"], mime=m["mime"], key=f"{prefixe}_{x['_id']}",
                          width="stretch", icon=":material/download:")


def _texte_compte_rendu(x):
    meds = "".join(f'<span class="cf-b vert">{e(m["nom"])} · {m["duree_jours"]} j</span>' for m in x["medicaments"])
    parties = [("Contenu", e(x.get("compte_rendu", ""))), ("Diagnostic", e(x["diagnostic"])),
               ("Traitement", meds), ("Observation", e(x["notes"]))]
    st.html('<div class="md-txt">' + "".join(f"<small>{t}</small>{v}" for t, v in parties if v) + "</div>")


# ----------------------------------------------------------------- detail d'un rendez-vous
def _detail(c, rdv_id):
    medecin_id = st.session_state.compte_id
    r = c.rdv_du_medecin(rdv_id, medecin_id)
    p = c.patient(r["patient"]["_id"])
    pid = p["_id"]
    if st.button("Retour", icon=":material/arrow_back:"):
        del st.session_state.detail
        st.rerun()
    consultation = c.consultation_du_rdv(r)
    documents = c.documents_patient(pid, medecin_id) if r["statut"] != "ANNULE" else []
    du_patient = [x for x in documents if not x["metadata"].get("medecin")]
    medicaux = [x for x in documents if x["metadata"].get("medecin")]

    with st.container(key="carte_entete"):
        _entete_patient(p)
    gauche, droite = st.columns([1, 1.25], gap="medium")
    with gauche:
        with st.container(key="carte_infos"):
            _section("Rendez-vous", "agenda")
            st.html(ui.badge(r["statut"]))
            ui.details([("Service", r["medecin"]["specialite"]),
                        ("Date", ui.date_fr(r["date"])), ("Heure", r["heure"]), ("Motif", r.get("motif") or "—")])
            if r["statut"] in ("EN_ATTENTE", "CONFIRME") and _commence(r):
                if st.button("Patient absent", icon=":material/person_off:", width="stretch"):
                    _confirmer(f"Marquer {p['nom']} absent ? Cette action est définitive.",
                               lambda: c.marquer_absent(rdv_id, medecin_id), "Patient marqué absent")
        with st.container(key="carte_docs_patient"):
            _section("Documents du patient", "patients")
            if du_patient:
                _documents(c, pid, du_patient, "dp")
            else:
                st.caption("Le patient n'a envoyé aucun document.")
        with st.container(key="carte_docs_medicaux"):
            _section("Documents médicaux", "rapport")
            if medicaux:
                _documents(c, pid, medicaux, "dm")
            else:
                st.caption("Aucun document médical.")
            if r["statut"] != "ANNULE":
                numero = st.session_state.get("envois", 0)
                with st.expander("Ajouter un document"):
                    nom = st.text_input("Nom du document", key=f"nom_{rdv_id}_{numero}")
                    genre = st.selectbox("Type", TYPES_DOCUMENT, key=f"type_{rdv_id}_{numero}")
                    f = st.file_uploader("PDF, JPG ou PNG, 10 Mo maximum", type=["pdf", "png", "jpg", "jpeg"],
                                         key=f"doc_{rdv_id}_{numero}")
                    if st.button("Enregistrer le document", type="primary", disabled=not f):
                        c.ajouter_document(pid, medecin_id, genre, f.name, f.getvalue(), rdv_id=rdv_id, titre=nom)
                        st.session_state.envois = numero + 1
                        ui.message("Document ajouté")
                        st.rerun()
    with droite, st.container(key="carte_compte_rendu"):
        _section("Compte rendu", "rapport")
        _compte_rendu(c, r, consultation)


def _compte_rendu(c, r, x):
    """Un seul compte rendu par rendez-vous : on le cree (et on termine) ou on le modifie."""
    medecin_id, rdv_id, pid = st.session_state.compte_id, r["_id"], r["patient"]["_id"]
    if r["statut"] in ("ANNULE", "ABSENT"):
        st.info("Pas de compte rendu pour un rendez-vous annulé ou manqué.")
        return
    if not x and not _commence(r):
        st.info(f"Le compte rendu sera possible le {ui.date_fr(r['date'], court=True)} à {r['heure']}.",
                icon=":material/lock_clock:")
        return
    if x:
        _texte_compte_rendu(x)
        if x.get("modifications"):
            st.caption(f"Modifié {len(x['modifications'])} fois.")
    _, diagnostics, medicaments = SPECIALITES[r["medecin"]["specialite"]]
    ancien = x or {"diagnostic": "", "medicaments": [], "notes": ""}
    durees = {m["nom"]: m["duree_jours"] for m in ancien["medicaments"]}
    cle = f"{rdv_id}_{len(ancien.get('modifications', []))}"
    with st.expander("Modifier le compte rendu" if x else "Rédiger le compte rendu", expanded=not x):
        contenu = st.text_area("Contenu *", ancien.get("compte_rendu", ""), max_chars=2000, key=f"cr_{cle}")
        d = ancien["diagnostic"]
        options = list(diagnostics) + ([d] if d and d not in diagnostics else [])
        diagnostic = st.selectbox("Diagnostic", options, index=options.index(d) if d else None,
                                  accept_new_options=True, placeholder="Choisir ou écrire", key=f"diag_{cle}") or ""
        choisis = st.multiselect("Traitement", list(dict.fromkeys([*medicaments, *durees])), default=list(durees),
                                 accept_new_options=True, placeholder="Médicaments", key=f"meds_{cle}")
        traitement = [{"nom": m, "duree_jours": int(st.number_input(
            f"Durée de {m} (jours)", 1, 365, int(durees.get(m, 7)), key=f"duree_{cle}_{m}"))} for m in choisis]
        observation = st.text_area("Observation", ancien["notes"], max_chars=500, key=f"obs_{cle}")
        fichier = st.file_uploader("Fichier joint (facultatif)" + (" : remplace l'ancien" if x else ""),
                                   type=["pdf", "png", "jpg", "jpeg"], key=f"cr_f_{cle}")
        if x:
            valider = st.button("Enregistrer les modifications", type="primary", icon=":material/save:")
        else:
            with st.popover("Terminer la consultation", icon=":material/check:", width="stretch"):
                st.write("Le rendez-vous passera à « Terminé ». C'est définitif.")
                valider = st.button("Oui, enregistrer et terminer", type="primary")
        if not valider:
            return
        if not contenu.strip():
            st.error("Le contenu est obligatoire.")
            return
        if fichier:                                  # controle AVANT d'enregistrer
            verifier_fichier(fichier.name, fichier.getvalue())
        if x:
            inchange = (contenu.strip(), diagnostic.strip(), traitement, observation.strip()) == (
                x.get("compte_rendu", ""), x["diagnostic"], x["medicaments"], x["notes"])
            if not (inchange and fichier):
                c.modifier_consultation(x, medecin_id, diagnostic, traitement, observation, contenu)
            consultation_id = x["_id"]
        else:
            consultation_id = c.terminer_consultation(rdv_id, medecin_id, diagnostic, traitement, observation, contenu)
        if fichier:
            c.remplacer_fichier_compte_rendu(pid, medecin_id, consultation_id, rdv_id, fichier.name, fichier.getvalue())
        ui.message("Compte rendu enregistré")
        st.rerun()


# ----------------------------------------------------------------- les pages
def tableau_de_bord(c):
    moi = _page(c, "Bonjour, {nom}", ui.date_fr(date.today()), bandeau=True)
    if _detail_demande(c):
        return
    n = c.chiffres_medecin(moi["_id"])
    k = st.columns(3)
    with k[0]:
        _kpi("j", "horloge", "#08804f", "#e2f6ed", n["jour"], "RDV aujourd'hui")
    with k[1]:
        _kpi("v", "agenda", "#5b35d5", "#ece6ff", n["a_venir"], "RDV à venir")
    with k[2]:
        _kpi("t", "coche", "#e8740c", "#fff0df", n["termines"], "Consultations terminées")
    a, b = st.columns([4, 1], vertical_alignment="center")
    with a:
        _section("RDV du jour", "agenda")
    if b.button("Mon agenda complet", icon=":material/arrow_forward:", type="tertiary"):
        ui.aller("Mon agenda")
    liste = c.agenda_du_jour(moi["_id"], date.today())
    if not liste:
        with st.container(key="carte_vide"):
            st.info("Aucun rendez-vous aujourd'hui.")
    if liste:
        with st.container(key="carte_table_jour"):
            _entetes(COLONNES, ["Heure", "Patient", "Motif", "Statut", ""])
            for r in liste:
                _ligne_rdv(c, r)


ICONES = {"CONFIRME": ":green[:material/schedule:]", "EN_ATTENTE": ":orange[:material/hourglass_top:]",
          "TERMINE": ":blue[:material/check_circle:]", "ABSENT": ":gray[:material/person_off:]",
          "ANNULE": ":red[:material/cancel:]"}


def _jour(c, medecin_id, d):
    """Compteurs, prochain patient, puis la liste du jour a gauche et le patient choisi a droite."""
    tout = c.agenda_du_jour(medecin_id, d, avec_annules=True)
    liste = [r for r in tout if r["statut"] != "ANNULE"]          # les compteurs ignorent les annules
    ouverts = [r for r in liste if r["statut"] in ("CONFIRME", "EN_ATTENTE")]
    faits = sum(r["statut"] == "TERMINE" for r in liste)
    part = round(100 * (len(liste) - len(ouverts)) / len(liste)) if liste else 0
    st.html('<div class="md-k">'
            f'<div><span>Rendez-vous</span><b>{len(liste)}</b></div><div><span>À voir</span><b>{len(ouverts)}</b></div>'
            f'<div><span>Terminés</span><b>{faits}</b></div>'
            f'<div><span>Journée traitée</span><b>{part} %</b><div class="md-bar"><i style="width:{part}%"></i></div></div></div>')
    if not tout:
        with st.container(key="carte_vide"):
            st.info("Aucun rendez-vous ce jour-là. Choisissez une autre date.")
        return
    if ouverts and d == date.today():
        r = ouverts[0]
        st.html(f'<div class="md-next"><div class="h">{r["heure"]}</div>'
                f'<div><small>{"À recevoir" if _commence(r) else "Prochain patient"}</small><b>{e(r["patient"]["nom"])}</b></div>'
                f'<div><small>Motif</small><b>{e(r.get("motif") or "Non précisé")}</b></div>'
                f'<div><small>Allergies</small><b>{e(", ".join(r["allergies"]) or "Aucune connue")}</b></div></div>')
    gauche, droite = st.columns([1, 1.1], gap="medium")
    with gauche, st.container(key="carte_agenda"):
        _section(ui.date_fr(d), "agenda")
        filtre = st.pills("Filtre", list(FILTRES), default="Tous", key="filtre_jour",
                          label_visibility="collapsed") or "Tous"
        visibles = [r for r in tout if not FILTRES[filtre] or r["statut"] == FILTRES[filtre]]
        ids = [r["_id"] for r in visibles]
        if st.session_state.get("rdv_choisi") not in ids:
            a_voir = [r["_id"] for r in visibles if r["statut"] in ("CONFIRME", "EN_ATTENTE")]
            st.session_state.rdv_choisi = (a_voir or ids or [None])[0]
        with st.container(key="liste_jour", gap="small"):
            for r in visibles:
                alerte = "  :red[:material/warning:]" if r["allergies"] else ""
                if st.button(f"{ICONES[r['statut']]}  **{r['heure']}** · {r['patient']['nom']} · "
                             f"{r.get('motif') or '—'}{alerte}", key=f"j_{r['_id']}", width="stretch",
                             type="primary" if r["_id"] == st.session_state.rdv_choisi else "secondary"):
                    st.session_state.rdv_choisi = r["_id"]
                    st.rerun()
        if not visibles:
            st.caption("Aucun rendez-vous dans ce filtre.")
    with droite, st.container(key="carte_consultation"):
        choisi = next((r for r in visibles if r["_id"] == st.session_state.rdv_choisi), None)
        if not choisi:
            st.caption("Sélectionnez un rendez-vous dans la liste.")
            return
        _panneau(c, medecin_id, choisi)


def _panneau(c, medecin_id, r):
    """Patient choisi : actions permises par le statut, puis compte rendu."""
    nom = r["patient"]["nom"]
    st.html(ui.personne(nom, f"{r['heure']} · {r.get('motif') or 'Motif non précisé'} · {r['telephone']}", 44))
    if r["allergies"]:
        st.html(f'<div class="md-al"><b>Allergies :</b> {e(", ".join(r["allergies"]))}</div>')
    with st.container(horizontal=True, gap="small"):
        if st.button("Détail et documents", key=f"pan_det_{r['_id']}", icon=":material/visibility:"):
            _ouvrir(r)
        if r["statut"] == "EN_ATTENTE" and st.button("Confirmer", key=f"pan_ok_{r['_id']}", icon=":material/check_box:"):
            _confirmer(f"Confirmer le rendez-vous de {nom} ?",
                       lambda: c.confirmer_par_medecin(r["_id"], medecin_id), "Rendez-vous confirmé")
        if r["statut"] in ("EN_ATTENTE", "CONFIRME"):
            if not _commence(r):
                if st.button("Annuler", key=f"pan_non_{r['_id']}", icon=":material/cancel:"):
                    _confirmer(f"Annuler le rendez-vous de {nom} ? Le créneau sera libéré.",
                               lambda: c.annuler_par_medecin(r["_id"], medecin_id), "Rendez-vous annulé")
            elif st.button("Patient absent", key=f"pan_abs_{r['_id']}", icon=":material/person_off:"):
                _confirmer(f"Marquer {nom} absent ? Cette action est définitive.",
                           lambda: c.marquer_absent(r["_id"], medecin_id), "Patient marqué absent")
    complet = c.rdv_du_medecin(r["_id"], medecin_id)
    _compte_rendu(c, complet, c.consultation_du_rdv(complet))


def _semaine(c, medecin_id, d):
    lundi = d - timedelta(days=d.weekday())
    liste = c.rdv_semaine(medecin_id, lundi, ["EN_ATTENTE", "CONFIRME", "TERMINE", "ABSENT"])
    jours = [lundi + timedelta(days=i) for i in range(6)]         # la clinique est fermee le dimanche
    cases = {(r["date"].date(), r["heure"]): r for r in liste}
    with st.container(key="carte_semaine"):
        _section(f"Semaine du {ui.date_fr(lundi).lower()} · {len(liste)} rendez-vous", "agenda")
        largeurs = [.45] + [1] * 6
        _entetes(largeurs, [""] + [f"{ui.JOURS[j.weekday()][:3]} {j.day}" + (" •" if j == date.today() else "")
                                   for j in jours])
        for h in MATIN + APRES_MIDI:
            colonnes = st.columns(largeurs, vertical_alignment="center")
            colonnes[0].html(f'<span class="md-s">{h}</span>')
            for col, j in zip(colonnes[1:], jours):
                r = cases.get((j, h))
                if r and col.button(r["patient"]["nom"], key=f"w_{r['statut']}_{r['_id']}", width="stretch",
                                    help=r.get("motif") or None):
                    _ouvrir(r)
    st.caption("Cliquez sur un rendez-vous pour l'ouvrir. Vert : confirmé · Orange : en attente · "
               "Bleu : terminé · Gris : absent")


def agenda(c):
    moi = _page(c, "Mon agenda")
    if _detail_demande(c):
        return
    a, _, b = st.columns([1, 2, 1], vertical_alignment="bottom")
    vue = a.segmented_control("Vue", ["Semaine", "Jour"], default="Semaine", key="vue_agenda") or "Semaine"
    d = b.date_input("Date", date.today(), format="DD/MM/YYYY")
    (_jour if vue == "Jour" else _semaine)(c, moi["_id"], d)


def comptes_rendus(c):
    moi = _page(c, "Comptes rendus")
    if _detail_demande(c):
        return
    liste, total = c.rdv_a_rediger(moi["_id"], st.session_state.get("n_cr", 0), PAR_PAGE)
    with st.container(key="carte_liste_cr"):
        _section(f"Consultations ({ui.nombre(total)})", "rapport")
        _entetes([2.4, 1, 1, 1.2], ["Patient", "Statut", "Compte rendu", ""])
        for r in liste:
            a, b, x, y = st.container(key=f"ligne_cr_{r['_id']}").columns([2.4, 1, 1, 1.2], vertical_alignment="center")
            a.html(ui.personne(r["patient"]["nom"], f"{ui.date_fr(r['date'], court=True)} à {r['heure']}", 38))
            b.html(ui.badge(r["statut"]))
            x.html('<span class="cf-b vert">Rédigé</span>' if r["redige"] else '<span class="cf-b jaune">Non rédigé</span>')
            if y.button("Voir / Modifier" if r["redige"] else "Rédiger", key=f"cr_{r['_id']}",
                        icon=":material/visibility:" if r["redige"] else ":material/edit:"):
                _ouvrir(r)
        if not liste:
            st.info("Aucune consultation pour le moment.")
    _pagination("n_cr", total, PAR_PAGE)


def dossiers(c):
    """Trois colonnes : mes patients, leurs rendez-vous, puis compte rendu et documents (lecture seule)."""
    moi = _page(c, "Dossiers patients", "Patients de votre agenda")
    medecin_id = moi["_id"]
    patients = c.mes_patients(medecin_id)
    a, b, x = st.columns([1, 1, 1.5], gap="medium")
    with a, st.container(key="carte_pat"):
        _section("Mes patients", "patients")
        texte = st.text_input("Rechercher", placeholder="Nom ou numéro...", label_visibility="collapsed").strip().lower()
        trouves = [p for p in patients if texte in p["nom"].lower() or texte in p["_id"].lower()]
        st.caption(f"{ui.nombre(len(trouves))} patients" + (" · affichez les autres avec la recherche" if len(trouves) > PAR_PAGE else ""))
        for p in trouves[:PAR_PAGE]:
            if st.button(f"**{p['nom']}** · {p['_id']}", key=f"p_{p['_id']}", width="stretch",
                         type="primary" if st.session_state.get("dossier") == p["_id"] else "secondary"):
                st.session_state.dossier = p["_id"]
                st.rerun()
    pid = st.session_state.get("dossier")
    if pid not in {p["_id"] for p in trouves}:
        with b, st.container(key="carte_rdvs"):
            st.info("Choisissez un patient.")
        return
    rdvs = c.historique_rdv(pid, medecin_id)
    ids = [r["_id"] for r in rdvs]
    if st.session_state.get("dossier_rdv") not in ids:
        termines = [r["_id"] for r in rdvs if r["statut"] == "TERMINE"]
        st.session_state.dossier_rdv = (termines or ids or [None])[0]
    with b, st.container(key="carte_rdvs"):
        _section("Rendez-vous", "agenda")
        for r in rdvs[:PAR_PAGE]:
            if st.button(f"**{ui.date_fr(r['date'], court=True)}** · {r['heure']} · {ui.STATUTS[r['statut']][0]}",
                         key=f"h_{r['_id']}", width="stretch",
                         type="primary" if r["_id"] == st.session_state.dossier_rdv else "secondary"):
                st.session_state.dossier_rdv = r["_id"]
                st.rerun()
    with x, st.container(key="carte_detail_rdv"):
        _section("Détail du RDV", "rapport")
        p = c.patient(pid)
        _entete_patient(p)
        onglet_cr, onglet_docs = st.tabs(["Compte rendu", "Documents"])
        with onglet_cr:
            r = next((r for r in rdvs if r["_id"] == st.session_state.dossier_rdv), None)
            consultation = r and c.consultation_du_rdv(r)
            if consultation:
                _texte_compte_rendu(consultation)
            else:
                st.caption("Aucun compte rendu pour ce rendez-vous.")
        with onglet_docs:
            documents = c.documents_patient(pid, medecin_id)
            if documents:
                _documents(c, pid, documents, "dos")
            else:
                st.caption("Aucun document.")


def profil(c):
    moi = _page(c, "Mon profil")
    a, b = st.columns(2, gap="medium")
    with a, st.container(key="carte_fiche_medecin"):
        _section("Mes informations", "profil")
        ui.details([("Nom", moi["nom"]), ("Identifiant", moi["_id"]), ("Spécialité", moi["specialite"]),
                    ("Expérience", f"{moi.get('experience', '—')} ans")])
        telephone = st.text_input("Téléphone", moi.get("telephone", ""))
        if st.button("Modifier le téléphone", type="primary"):
            c.changer_telephone_medecin(moi["_id"], telephone)
            ui.message("Téléphone modifié")
            st.rerun()
    with b, st.container(key="carte_compte"), st.form("mot_de_passe", clear_on_submit=True, border=False):
        _section("Changer mon mot de passe", "coche")
        nouveau = st.text_input("Nouveau mot de passe (8 caractères minimum)", type="password")
        confirmation = st.text_input("Confirmer le nouveau mot de passe", type="password")
        if st.form_submit_button("Modifier le mot de passe", type="primary"):
            if nouveau != confirmation:
                st.error("Les deux nouveaux mots de passe sont différents.")
            else:
                c.changer_mot_de_passe(moi["_id"], nouveau)
                st.success("Mot de passe modifié.")
