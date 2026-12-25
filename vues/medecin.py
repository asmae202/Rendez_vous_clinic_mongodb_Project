"""Interface MEDECIN : tableau de bord, agenda (A3), comptes rendus, dossiers patients (A4) et profil."""
from datetime import date, datetime
from html import escape as e
from urllib.parse import quote

import streamlit as st

import ui
from donnees_reference import SPECIALITES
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
.cf-adm{position:relative;height:118px;margin:0 -3rem;display:flex;align-items:center;padding-left:4.4rem;overflow:hidden}
.cf-adm img{position:absolute;right:0;top:0;height:100%;width:62%;object-fit:cover;-webkit-mask-image:linear-gradient(90deg,transparent,#000 18%);mask-image:linear-gradient(90deg,transparent,#000 18%)}
.cf-adm div{position:relative;border-left:5px solid #0b8a5c;padding-left:1.1rem;color:#26314a}
.cf-adm b{display:block;font-size:2rem;line-height:1.15;color:#101a33}
.cf-feuille{position:fixed;bottom:0;pointer-events:none;z-index:0;width:4.3vw;mix-blend-mode:multiply}
.cf-feuille.g{left:0;-webkit-mask-image:radial-gradient(ellipse at 0 100%,#000 50%,transparent 80%);mask-image:radial-gradient(ellipse at 0 100%,#000 50%,transparent 80%)}
.cf-feuille.d{right:0;-webkit-mask-image:radial-gradient(ellipse at 100% 100%,#000 50%,transparent 80%);mask-image:radial-gradient(ellipse at 100% 100%,#000 50%,transparent 80%)}
.cf-kpi{display:flex;align-items:center;gap:1rem}
.cf-kpi .i{width:60px;height:60px;border-radius:50%;display:flex;align-items:center;justify-content:center;flex:none}
.cf-kpi .v{font-size:1.75rem;font-weight:800;color:#101a33;line-height:1.1}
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
def _page(c, titre, sous=""):
    """Style, feuilles et bandeau. Renvoie la fiche du medecin connecte."""
    st.html(STYLE)
    st.html('<img class="cf-feuille g" src="app/static/feuille_g.jpg" alt="">'
            '<img class="cf-feuille d" src="app/static/feuille_d.jpg" alt="">')
    moi = c.medecin(st.session_state.compte_id)
    st.html(f'<div class="cf-adm"><img src="app/static/admin_hero.jpg" alt=""><div><b>{e(titre.format(nom=moi["nom"]))}</b>'
            f'{e(sous or moi["nom"] + " · " + moi["specialite"])}</div></div>')
    return moi


def _section(titre, icone):
    st.html(f'<div class="cf-sec">{_svg(icone)}{e(titre)}</div>')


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


def _carte_rdv(c, r, prefixe):
    """Une ligne : date, patient, service, statut et les boutons permis par le statut."""
    medecin_id, nom = st.session_state.compte_id, r["patient"]["nom"]
    ouvert = r["statut"] in ("EN_ATTENTE", "CONFIRME")
    with st.container(key=f"carte_{prefixe}_{r['_id']}"):
        a, b, x = st.columns([2.6, .7, 2.2], vertical_alignment="center")
        a.html(f'<div class="md-rdv"><div class="md-date"><b>{r["date"].day:02d}</b>{r["date"].month:02d}</div>'
               f'<div><strong>{e(nom)}</strong>{ui.date_fr(r["date"], court=True)} à {r["heure"]} · '
               f'{e(r["medecin"]["specialite"])}</div></div>')
        b.html(ui.badge(r["statut"]))
        with x, st.container(horizontal=True, horizontal_alignment="right", gap="small"):
            if r["statut"] == "EN_ATTENTE" and st.button("Confirmer", key=f"{prefixe}_ok_{r['_id']}",
                                                         icon=":material/check_box:"):
                _confirmer(f"Confirmer le rendez-vous de {nom} ?",
                           lambda: c.confirmer_par_medecin(r["_id"], medecin_id), "Rendez-vous confirmé")
            if ouvert and not _commence(r) and st.button("Annuler", key=f"{prefixe}_non_{r['_id']}",
                                                         icon=":material/cancel:"):
                _confirmer(f"Annuler le rendez-vous de {nom} ? Le créneau sera libéré.",
                           lambda: c.annuler_par_medecin(r["_id"], medecin_id), "Rendez-vous annulé")
            if st.button("Détail", key=f"{prefixe}_det_{r['_id']}", icon=":material/visibility:"):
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

    gauche, droite = st.columns([1, 1.25], gap="medium")
    with gauche:
        with st.container(key="carte_infos"):
            _section("Informations", "profil")
            st.html(ui.badge(r["statut"]))
            ui.details([("Patient", p["nom"]), ("Identifiant", pid), ("Âge", f"{age(p)} ans"),
                        ("Téléphone", p["telephone"]), ("Service", r["medecin"]["specialite"]),
                        ("Date", ui.date_fr(r["date"])), ("Heure", r["heure"]), ("Motif", r.get("motif") or "—")])
            if p["allergies"]:
                st.html(f'<div class="md-al"><b>Allergies :</b> {e(", ".join(p["allergies"]))}</div>')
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
    moi = _page(c, "Bonjour, {nom}", ui.date_fr(date.today()))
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
    for r in liste:
        _carte_rdv(c, r, "jour")


def agenda(c):
    moi = _page(c, "Mon agenda")
    if _detail_demande(c):
        return
    a, b = st.columns([3, 1], vertical_alignment="center")
    statut = a.pills("Statut", list(FILTRES), default="Tous", key="statut_agenda", label_visibility="collapsed") or "Tous"
    periode = b.segmented_control("Période", ["À venir", "Passés"], default="À venir", key="periode",
                                  label_visibility="collapsed") or "À venir"
    if st.session_state.get("filtre_vu") != (statut, periode):       # nouveau filtre : retour page 1
        st.session_state.filtre_vu, st.session_state.n_agenda = (statut, periode), 0
    liste, total = c.mes_rdv(moi["_id"], FILTRES[statut], periode == "Passés",
                             st.session_state.get("n_agenda", 0), PAR_PAGE)
    st.html(f'<div class="md-s">{ui.nombre(total)} rendez-vous</div>')
    if not liste:
        with st.container(key="carte_vide"):
            st.info("Aucun rendez-vous avec ce filtre.")
        return
    for r in liste:
        _carte_rdv(c, r, "ag")
    _pagination("n_agenda", total, PAR_PAGE)


def comptes_rendus(c):
    moi = _page(c, "Comptes rendus")
    if _detail_demande(c):
        return
    liste, total = c.rdv_a_rediger(moi["_id"], st.session_state.get("n_cr", 0), PAR_PAGE)
    with st.container(key="carte_liste_cr"):
        _section(f"Consultations ({ui.nombre(total)})", "rapport")
        for r in liste:
            a, b, x, y = st.columns([2.4, 1, 1, 1.2], vertical_alignment="center")
            a.html(ui.personne(r["patient"]["nom"], f"{ui.date_fr(r['date'], court=True)} à {r['heure']}", 38))
            b.html(ui.badge(r["statut"]))
            x.html('<span class="cf-b vert">Rédigé</span>' if r["redige"] else '<span class="cf-b jaune">Non rédigé</span>')
            if y.button("Voir / Modifier" if r["redige"] else "Rédiger", key=f"cr_{r['_id']}", width="stretch",
                        type="secondary" if r["redige"] else "primary"):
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
        st.html(f'<div class="md-s">{e(p["nom"])} · {age(p)} ans · {e(p["telephone"])}</div>')
        if p["allergies"]:
            st.html(f'<div class="md-al"><b>Allergies :</b> {e(", ".join(p["allergies"]))}</div>')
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
        ancien = st.text_input("Mot de passe actuel", type="password")
        nouveau = st.text_input("Nouveau mot de passe (8 caractères minimum)", type="password")
        confirmation = st.text_input("Confirmer le nouveau mot de passe", type="password")
        if st.form_submit_button("Modifier le mot de passe", type="primary"):
            if nouveau != confirmation:
                st.error("Les deux nouveaux mots de passe sont différents.")
            else:
                c.changer_mot_de_passe(moi["_id"], ancien, nouveau)
                st.success("Mot de passe modifié.")
