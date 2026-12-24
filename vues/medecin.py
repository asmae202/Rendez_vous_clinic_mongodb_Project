"""Interface MEDECIN : agenda du jour (A3) et de la semaine, consultation, dossier du patient (A4)."""
from datetime import date, datetime, timedelta
from html import escape as e

import streamlit as st

import ui
from donnees_reference import SPECIALITES
from schema import APRES_MIDI, MATIN
from services import TYPES_DOCUMENT, verifier_fichier
from vues.commun import age

# Style propre a l'espace medecin. Il n'est charge que sur ces pages :
# les autres espaces gardent le theme commun (ui.py).
STYLE = """<style>
[data-testid="stAppViewContainer"]{background:#f4f6f8}
[data-testid="stAppViewContainer"]::after{display:none}
.stMainBlockContainer{max-width:1220px;padding-bottom:3rem}
.st-key-nav,[class*="st-key-carte"]{background:#fff;border:1px solid #e4e8ee;border-radius:14px;box-shadow:0 1px 2px rgba(16,24,40,.04)}
[class*="st-key-carte"]{padding:1.15rem 1.25rem}
.st-key-nav button,button[kind="primary"],button[kind="secondary"]{border-radius:9px!important}
.md-h{font-size:1.6rem;font-weight:750;letter-spacing:-.02em;color:#0f1b2d;line-height:1.2}
.md-s{color:#667085;font-size:.93rem}
.md-t{font-weight:700;font-size:1rem;color:#0f1b2d;margin-bottom:.35rem}
.md-k{display:grid;grid-template-columns:repeat(4,1fr);gap:.8rem}
.md-k>div{background:#fff;border:1px solid #e4e8ee;border-radius:14px;padding:.8rem 1.1rem}
.md-k span{color:#667085;font-size:.82rem}.md-k b{display:block;font-size:1.65rem;font-weight:750;color:#0f1b2d;line-height:1.25}
.md-bar{height:6px;border-radius:99px;background:#e9edf2;margin-top:.45rem;overflow:hidden}.md-bar i{display:block;height:100%;background:#0b8a5c}
.md-next{display:flex;flex-wrap:wrap;gap:.6rem 2.2rem;align-items:center;background:#0f3d32;color:#fff;border-radius:14px;padding:.9rem 1.3rem}
.md-next small{display:block;color:#a9d5c6;font-size:.75rem;text-transform:uppercase;letter-spacing:.05em}
.md-next b{font-size:1.05rem}.md-next .h{font-size:1.7rem;font-weight:750;font-variant-numeric:tabular-nums}
.md-al{background:#fef3f2;border:1px solid #fecdca;border-radius:9px;padding:.55rem .8rem;color:#912018;font-size:.9rem}
.md-ok{background:#f4f6f8;border-radius:9px;padding:.55rem .8rem;color:#667085;font-size:.9rem}
.md-pat{display:flex;align-items:center;gap:.8rem}
.md-av{width:46px;height:46px;border-radius:12px;background:#e3f4ed;color:#07694a;display:flex;align-items:center;justify-content:center;font-weight:750;flex:none}
.md-pat b{color:#0f1b2d;font-size:1.08rem;display:block;line-height:1.25}
.md-p{display:flex;flex-wrap:wrap;gap:.8rem 2.6rem}.md-p small{display:block;color:#667085;font-size:.78rem}.md-p b{color:#0f1b2d;font-weight:650}
.st-key-liste_rdv button{justify-content:flex-start;text-align:left;border:1px solid #e4e8ee;min-height:3.1rem;font-variant-numeric:tabular-nums}
.st-key-liste_rdv button>div{justify-content:flex-start;width:100%}
.st-key-liste_rdv button[kind="secondary"]:hover{border-color:#0b8a5c;background:#f3faf7;color:#0f1b2d}
.st-key-liste_rdv button[kind="primary"]{background:#e9f7f1;color:#0f1b2d;border:1.5px solid #0b8a5c}
.st-key-liste_rdv button[kind="primary"]:hover{background:#ddf2e9;color:#0f1b2d}
.md-w{display:grid;grid-template-columns:56px repeat(6,minmax(112px,1fr));min-width:760px;font-size:.82rem}
.md-w>div{border-bottom:1px solid #eef1f4;border-left:1px solid #eef1f4;min-height:38px;padding:3px}
.md-w .hh{border-left:none;color:#667085;padding-top:9px;font-variant-numeric:tabular-nums}
.md-w .jj{text-align:center;font-weight:700;color:#0f1b2d;padding:.45rem 0;border-left:none}.md-w .jj.on{color:#0b8a5c;background:#e9f7f1;border-radius:9px 9px 0 0}
.md-ev{border-radius:6px;padding:5px 7px;border-left:3px solid;font-weight:650;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.md-CONFIRME{background:#ecfdf3;border-color:#12a150;color:#07633f}.md-EN_ATTENTE{background:#fff7e6;border-color:#f0a500;color:#7a4d00}
.md-TERMINE{background:#eff6ff;border-color:#3b82f6;color:#134f86}.md-ABSENT{background:#f2f4f7;border-color:#98a2b3;color:#475467}
.md-tl{border-left:2px solid #dbe2e8;margin-left:.45rem;padding-left:1.3rem}
.md-ev2{position:relative;padding-bottom:1.2rem}.md-ev2:last-child{padding-bottom:0}
.md-ev2::before{content:"";position:absolute;left:-1.72rem;top:.3rem;width:11px;height:11px;border-radius:50%;background:#fff;border:3px solid #0b8a5c}
.md-ev2 .d{color:#667085;font-size:.82rem}.md-ev2 .x{color:#0f1b2d;font-weight:700;font-size:1.02rem}
.md-med{display:inline-block;background:#f2f4f7;border-radius:7px;padding:.18rem .55rem;margin:.25rem .3rem 0 0;font-size:.85rem;color:#344054}
.md-n{color:#475467;font-size:.9rem;margin-top:.3rem}
@media(max-width:760px){.md-k{grid-template-columns:repeat(2,1fr)}}
</style>"""


def _entete(titre, sous):
    st.html(f'<div class="md-h">{e(titre)}</div><div class="md-s">{e(sous)}</div>')


def _sous_titre(texte):
    st.html(f'<div class="md-t">{e(texte)}</div>')


def _allergies(liste):
    if liste:
        st.html(f'<div class="md-al"><b>Allergies :</b> {e(", ".join(liste))}</div>')
    else:
        st.html('<div class="md-ok">Aucune allergie connue</div>')


def _patient(nom, sous):
    initiales = "".join(m[0] for m in nom.split()[:2]).upper()
    st.html(f'<div class="md-pat"><div class="md-av">{e(initiales)}</div><div><b>{e(nom)}</b>'
            f'<span class="md-s">{e(sous)}</span></div></div>')


def _traitement(medicaments):
    return "".join(f'<span class="md-med">{e(m["nom"])} · {m["duree_jours"]} j</span>' for m in medicaments)


def _champ_fichier(cle, libelle):
    fichier = st.file_uploader(libelle, type=["pdf", "png", "jpg", "jpeg"], key=f"fichier_{cle}")
    type_document = st.selectbox("Type du document", TYPES_DOCUMENT, key=f"type_{cle}") if fichier else None
    return type_document, fichier


def _liste_documents(c, patient_id, documents):
    for x in documents:
        m = x["metadata"]
        a, b = st.columns([3, 1], vertical_alignment="center")
        auteur = m["medecin"]["nom"] if m.get("medecin") else "Déposé par le patient"
        a.html(f'<b>{e(x["filename"])}</b><div class="md-s">{e(m["type"])} · '
               f'{ui.date_fr(x["uploadDate"], court=True)} · {e(auteur)}</div>')
        b.download_button("Télécharger", c.lire_document(x["_id"], patient_id, st.session_state.compte_id),
                          file_name=x["filename"], mime=m["mime"], key=f"dl_{x['_id']}", width="stretch",
                          icon=":material/download:")


def _documents(c, patient_id, medecin_id):
    with st.container(key="carte_documents"):
        documents = c.documents_patient(patient_id, medecin_id)
        _sous_titre(f"Documents du patient ({len(documents)})")
        if documents:
            _liste_documents(c, patient_id, documents)
        else:
            st.caption("Aucun document.")
    with st.container(key="carte_ajout"):
        _sous_titre("Ajouter un document")
        numero = st.session_state.get("envois", 0)     # nouveau champ vide apres chaque envoi
        type_document, fichier = _champ_fichier(f"{patient_id}_{numero}", "PDF ou image, 5 Mo au maximum")
        if fichier and st.button("Enregistrer le document", type="primary", icon=":material/upload:"):
            c.ajouter_document(patient_id, medecin_id, type_document, fichier.name, fichier.getvalue())
            st.session_state.envois = numero + 1
            ui.message("Document ajouté au dossier")
            st.rerun()


def _rendez_vous(c, patient_id, medecin_id):
    with st.container(key="carte_rdv"):
        liste = c.historique_rdv(patient_id, medecin_id)
        ui.tableau(["Date", "Heure", "Motif", "Statut"], [[
            ui.date_fr(r["date"], court=True), r["heure"], e(r.get("motif") or "—"), ui.badge(r["statut"])]
            for r in liste])


def compte(c):
    """Modifier son propre mot de passe."""
    st.html(STYLE)
    moi = c.medecin(st.session_state.compte_id)
    _entete("Mon compte", f"{moi['nom']} · {moi['specialite']}")
    with st.container(key="carte_compte"), st.form("mot_de_passe", clear_on_submit=True, border=False):
        _sous_titre("Changer mon mot de passe")
        ancien = st.text_input("Mot de passe actuel", type="password")
        nouveau = st.text_input("Nouveau mot de passe (8 caractères minimum)", type="password")
        confirmation = st.text_input("Confirmer le nouveau mot de passe", type="password")
        if st.form_submit_button("Modifier le mot de passe", type="primary"):
            if nouveau != confirmation:
                st.error("Les deux nouveaux mots de passe sont différents.")
            else:
                c.changer_mot_de_passe(st.session_state.compte_id, ancien, nouveau)
                st.success("Mot de passe modifié.")


def _saisie(specialite, cle, ancienne=None):
    """Champs d'une consultation, avec une duree par medicament. Sert a creer et a corriger."""
    _, diagnostics, medicaments = SPECIALITES[specialite]
    ancienne = ancienne or {"diagnostic": None, "medicaments": [], "notes": ""}
    compte_rendu = st.text_area("Contenu de la consultation", ancienne.get("compte_rendu", ""), max_chars=2000,
                                key=f"cr_{cle}")
    durees = {m["nom"]: m["duree_jours"] for m in ancienne["medicaments"]}
    d = ancienne["diagnostic"]
    options = list(diagnostics) + ([d] if d and d not in diagnostics else [])
    diagnostic = st.selectbox("Diagnostic *", options, index=options.index(d) if d else None,
                              accept_new_options=True, placeholder="Choisir ou écrire", key=f"diag_{cle}")
    choisis = st.multiselect("Médicaments", list(dict.fromkeys([*medicaments, *durees])), default=list(durees),
                             accept_new_options=True, placeholder="Choisir ou écrire", key=f"meds_{cle}")
    traitement = [{"nom": m, "duree_jours": int(st.number_input(
        f"Durée de {m} (jours)", 1, 365, int(durees.get(m, 7)), key=f"duree_{cle}_{m}"))} for m in choisis]
    notes = st.text_area("Observations", ancienne["notes"], max_chars=500, key=f"notes_{cle}")
    return diagnostic or "", traitement, notes, compte_rendu


def _formulaire(c, r):
    """Terminer la consultation : statut TERMINE + nouvelle consultation, dans une transaction."""
    medecin_id = st.session_state.compte_id
    saisie = _saisie(r["medecin"]["specialite"], r["_id"])
    type_document, fichier = _champ_fichier(f"rdv_{r['_id']}", "Joindre un fichier (facultatif)")
    if st.button("Terminer la consultation", key=f"fin_{r['_id']}", type="primary",
                 icon=":material/check:", width="stretch"):
        if fichier:                       # fichier controle AVANT d'enregistrer la consultation
            verifier_fichier(fichier.name, fichier.getvalue())
        consultation_id = c.terminer_consultation(r["_id"], medecin_id, *saisie)
        if fichier:
            c.ajouter_document(r["patient"]["_id"], medecin_id, type_document, fichier.name, fichier.getvalue(),
                               consultation_id)
        ui.message("Consultation enregistrée")
        st.rerun()
    with st.popover("Patient absent", width="stretch", icon=":material/person_off:"):
        st.write(f"Marquer {r['patient']['nom']} absent au rendez-vous de {r['heure']} ? "
                 "Cette action est définitive.")
        if st.button("Oui, marquer absent", key=f"abs_{r['_id']}", type="primary"):
            c.marquer_absent(r["_id"], medecin_id)
            ui.message("Patient marqué absent")
            st.rerun()


def _commence(r):
    return datetime.combine(r["date"].date(), datetime.strptime(r["heure"], "%H:%M").time()) <= datetime.now()


ICONES = {"CONFIRME": ":green[:material/schedule:]", "EN_ATTENTE": ":orange[:material/hourglass_top:]",
          "TERMINE": ":blue[:material/check_circle:]", "ABSENT": ":gray[:material/person_off:]",
          "ANNULE": ":red[:material/cancel:]"}
FILTRES = {"Tous": None, "À voir": ("CONFIRME", "EN_ATTENTE"), "Terminés": ("TERMINE",), "Absents": ("ABSENT",), "Annulés": ("ANNULE",)}


def _prochain(r):
    allergies = ", ".join(r["allergies"]) or "Aucune connue"
    quand = "À recevoir" if _commence(r) else "Prochain patient"
    st.html(f'<div class="md-next"><div class="h">{r["heure"]}</div><div><small>{quand}</small><b>{e(r["patient"]["nom"])}</b></div>'
            f'<div><small>Motif</small><b>{e(r.get("motif") or "Non précisé")}</b></div>'
            f'<div><small>Allergies</small><b>{e(allergies)}</b></div></div>')


def _consultation(c, medecin_id, r, d):
    """Panneau de droite : le patient choisi, sa derniere visite et le formulaire."""
    _patient(r["patient"]["nom"], f"{r['heure']} · {r.get('motif') or 'Motif non précisé'} · {r['telephone']}")
    _allergies(r["allergies"])
    precedentes = c.historique_patient(r["patient"]["_id"], limite=1, medecin_id=medecin_id)
    if precedentes:
        x = precedentes[0]
        with st.expander(f"Dernière visite : {ui.date_fr(x['date'], court=True)} · {x['diagnostic']}"):
            st.html(_traitement(x["medicaments"]) + f'<div class="md-n">{e(x["notes"])}</div>')
    documents = c.documents_patient(r["patient"]["_id"], medecin_id) if r["statut"] != "ANNULE" else []
    if documents:
        with st.expander(f"Documents du patient ({len(documents)})"):
            _liste_documents(c, r["patient"]["_id"], documents)
    if r["statut"] == "ANNULE":
        st.info("Rendez-vous annulé.", icon=":material/cancel:")
    elif r["statut"] == "TERMINE":
        st.success("Consultation terminée.", icon=":material/check_circle:")
    elif r["statut"] == "ABSENT":
        st.info("Patient marqué absent.", icon=":material/person_off:")
    elif not _commence(r):
        st.info(f"Le formulaire s'ouvrira le {ui.date_fr(d, court=True)} à {r['heure']}.", icon=":material/lock_clock:")
    else:
        _formulaire(c, r)


def _jour(c, medecin_id, d):
    tout = c.agenda_du_jour(medecin_id, d, avec_annules=True)
    liste = [r for r in tout if r["statut"] != "ANNULE"]           # les compteurs ignorent les annules
    ouverts = [r for r in liste if r["statut"] in ("CONFIRME", "EN_ATTENTE")]
    faits = sum(r["statut"] == "TERMINE" for r in liste)
    absents = sum(r["statut"] == "ABSENT" for r in liste)
    part = round(100 * (faits + absents) / len(liste)) if liste else 0
    st.html('<div class="md-k">'
            f'<div><span>Rendez-vous</span><b>{len(liste)}</b></div><div><span>À voir</span><b>{len(ouverts)}</b></div>'
            f'<div><span>Terminés</span><b>{faits}</b></div>'
            f'<div><span>Journée traitée</span><b>{part} %</b><div class="md-bar"><i style="width:{part}%"></i></div></div></div>')
    if not tout:
        with st.container(key="carte_vide"):
            st.info("Aucun rendez-vous ce jour-là. Choisissez une autre date.", icon=":material/event_busy:")
        return
    if ouverts and d == date.today():
        _prochain(ouverts[0])
    gauche, droite = st.columns([1.25, 1], gap="medium")
    with gauche, st.container(key="carte_agenda"):
        st.html(f'<div class="md-t">{ui.date_fr(d)}</div>')
        filtre = st.segmented_control("Filtre", list(FILTRES), default="Tous", key="filtre_rdv",
                                      label_visibility="collapsed") or "Tous"
        visibles = [r for r in tout if not FILTRES[filtre] or r["statut"] in FILTRES[filtre]]
        ids = [r["_id"] for r in visibles]
        if st.session_state.get("rdv_choisi") not in ids:
            a_voir = [r["_id"] for r in visibles if r["statut"] in ("CONFIRME", "EN_ATTENTE")]
            st.session_state.rdv_choisi = (a_voir or ids or [None])[0]
        with st.container(key="liste_rdv", gap="small"):
            for r in visibles:
                alerte = "  :red[:material/warning:]" if r["allergies"] else ""
                if st.button(f"{ICONES[r['statut']]}  **{r['heure']}** · {r['patient']['nom']} · "
                             f"{r.get('motif') or '—'}{alerte}", key=f"rdv_{r['_id']}", width="stretch",
                             type="primary" if r["_id"] == st.session_state.rdv_choisi else "secondary"):
                    st.session_state.rdv_choisi = r["_id"]
                    st.rerun()
        if not visibles:
            st.caption("Aucun rendez-vous dans ce filtre.")
    with droite, st.container(key="carte_consultation"):
        choisi = next((r for r in visibles if r["_id"] == st.session_state.rdv_choisi), None)
        if choisi:
            _consultation(c, medecin_id, choisi, d)
        else:
            st.caption("Sélectionnez un rendez-vous dans la liste.")


def _semaine(c, medecin_id, d):
    lundi = d - timedelta(days=d.weekday())
    liste = c.rdv_semaine(medecin_id, lundi, ["EN_ATTENTE", "CONFIRME", "TERMINE", "ABSENT"])
    jours = [lundi + timedelta(days=i) for i in range(6)]          # la clinique est fermee le dimanche
    cases = {(r["date"].date(), r["heure"]): r for r in liste}
    grille = ['<div></div>'] + [f'<div class="jj{" on" if j == date.today() else ""}">{ui.JOURS[j.weekday()][:3].capitalize()} {j.day}</div>'
                                for j in jours]
    for h in MATIN + APRES_MIDI:
        grille.append(f'<div class="hh">{h}</div>')
        for j in jours:
            r = cases.get((j, h))
            grille.append(f'<div><div class="md-ev md-{r["statut"]}" title="{e(r.get("motif") or "")}">'
                          f'{e(r["patient"]["nom"])}</div></div>' if r else "<div></div>")
    with st.container(key="carte_semaine"):
        st.html(f'<div class="md-t">Semaine du {ui.date_fr(lundi).lower()} · {len(liste)} rendez-vous</div>')
        st.html(f'<div style="overflow-x:auto"><div class="md-w">{"".join(grille)}</div></div>')
        st.html("".join(f'<span class="md-ev md-{k}" style="display:inline-block;margin-right:.5rem">{t}</span>'
                        for k, (t, _) in ui.STATUTS.items() if k != "ANNULE"))


def agenda(c):
    st.html(STYLE)
    medecin_id = st.session_state.compte_id
    moi = c.medecin(medecin_id)
    a, b, x = st.columns([2.4, 1, 1], vertical_alignment="bottom")
    with a:
        _entete("Agenda", f"{moi['nom']} · {moi['specialite']}")
    vue = b.segmented_control("Vue", ["Jour", "Semaine"], default="Jour", key="vue_agenda") or "Jour"
    d = x.date_input("Date", date.today(), format="DD/MM/YYYY")
    (_jour if vue == "Jour" else _semaine)(c, medecin_id, d)


def _corriger(c, patient_id, medecin_id):
    miennes = {str(x["_id"]): x for x in c.historique_patient(patient_id, medecin_id=medecin_id)}
    if not miennes:
        st.caption("Aucune consultation à corriger.")
        return
    with st.container(key="carte_correction"):
        choix = st.selectbox("Consultation", list(miennes), index=None, placeholder="Choisir une consultation",
                             format_func=lambda i: f"{ui.date_fr(miennes[i]['date'], court=True)} · {miennes[i]['diagnostic']}",
                             key=f"corr_{patient_id}")
        if not choix:
            return
        x = miennes[choix]
        modifications = x.get("modifications", [])
        if modifications:
            st.caption(f"Corrigée {len(modifications)} fois, la dernière le "
                       f"{ui.date_fr(modifications[-1]['le'], court=True)}.")
        saisie = _saisie(x["specialite"], f"{choix}_{len(modifications)}", x)
        if st.button("Enregistrer la correction", key=f"ok_{choix}", type="primary", icon=":material/save:"):
            c.modifier_consultation(x, medecin_id, *saisie)
            ui.message("Consultation corrigée, ancienne version conservée")
            st.rerun()


def _historique(liste):
    """A4 : historique des consultations du patient chez ce medecin, en frise chronologique."""
    with st.container(key="carte_dossier"):
        if not liste:
            st.info("Aucune consultation avec vous pour le moment.", icon=":material/history:")
            return
        st.html('<div class="md-tl">' + "".join(
            f'<div class="md-ev2"><div class="d">{ui.date_fr(x["date"])}</div><div class="x">{e(x["diagnostic"])}</div>'
            f'<div class="md-n">{e(x.get("compte_rendu", ""))}</div>'
            f'<div>{_traitement(x["medicaments"])}</div><div class="md-n">{e(x["notes"])}</div></div>' for x in liste) + "</div>")


def dossier(c):
    st.html(STYLE)
    medecin_id = st.session_state.compte_id
    noms = {p["_id"]: f"{p['nom']} · {p['_id']}" for p in c.mes_patients(medecin_id)}
    a, b = st.columns([1.4, 1], vertical_alignment="bottom")
    with a:
        _entete("Dossier patient", f"{ui.nombre(len(noms))} patients suivis")
    patient_id = b.selectbox("Rechercher parmi mes patients", list(noms), format_func=noms.get,
                             index=None, placeholder="Nom ou numéro patient")
    if not patient_id:
        with st.container(key="carte_vide"):
            st.info("Recherchez un patient par son nom ou son numéro pour ouvrir son dossier.", icon=":material/search:")
        return
    p = c.patient(patient_id)
    liste = c.historique_patient(patient_id, medecin_id=medecin_id)
    with st.container(key="carte_fiche"):
        _patient(p["nom"], f"{p['_id']} · {age(p)} ans · {'Femme' if p['sexe'] == 'F' else 'Homme'}")
        infos = [("Téléphone", p["telephone"]), ("Ville", p["ville"]), ("Consultations avec vous", len(liste)),
                 ("Dernière visite", ui.date_fr(liste[0]["date"], court=True) if liste else "—"),
                 ("Dernier diagnostic", liste[0]["diagnostic"] if liste else "—")]
        st.html('<div class="md-p">' + "".join(f"<div><small>{t}</small><b>{e(str(v))}</b></div>" for t, v in infos) + "</div>")
        _allergies(p["allergies"])
    historique, documents, rendez_vous, correction = st.tabs(
        ["Comptes rendus", "Documents", "Rendez-vous", "Corriger une consultation"])
    with documents:
        if patient_id in noms:
            _documents(c, patient_id, medecin_id)
    with rendez_vous:
        _rendez_vous(c, patient_id, medecin_id)
    with historique:
        _historique(liste)
    with correction:
        _corriger(c, patient_id, medecin_id)
