"""Theme CliniqueFlow : styles et petits composants d'affichage."""
from html import escape as e
from urllib.parse import quote

import streamlit as st

MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre",
        "novembre", "décembre"]
JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
STATUTS = {
    "CONFIRME": ("Confirmé", "vert"),
    "EN_ATTENTE": ("En attente", "jaune"),
    "TERMINE": ("Terminé", "bleu"),
    "ABSENT": ("Absent", "gris"),
    "ANNULE": ("Annulé", "rouge"),
    "REJETE": ("Rejeté", "rouge")
}


def image_svg(contenu, vue, largeur, hauteur):
    """Streamlit retire les balises svg du HTML : on passe donc par une image."""
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vue}">{contenu}</svg>'
    return f'<img src="data:image/svg+xml,{quote(svg)}" width="{largeur}" height="{hauteur}" alt="" style="display:inline-block">'


LOGO = image_svg("""<path d="M24 42C10 32 2 24 2 14A12 12 0 0 1
24 8a12 12 0 0 1 22 6c0 10-8 18-22 28Z" fill="#008F3D"/><path d="M5 22h10l4-9 7 18 5-12 3 3h9" fill="none" stroke="#fff"
stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>""", "0 0 48 44", 38, 35)
COCHE = image_svg('<path d="M5 12.5l5 5L19 7" fill="none" stroke="#fff" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>', "0 0 24 24", 40, 40)

CSS = """
<style>
[data-testid="stHeader"]{display:none}
[data-testid="stAppViewContainer"]{background:#F4F7FB}
.stMainBlockContainer{max-width:1240px;padding:1.1rem 1.5rem 7rem;position:relative;z-index:1}
h1,h2,h3{letter-spacing:-.02em;color:#101a33}
/* barre de navigation */
.st-key-nav{background:#fff;border-radius:22px;padding:.55rem 1.1rem;box-shadow:0 6px 24px rgba(16,80,60,.07)}
.st-key-nav button{border-radius:999px!important;border:none;box-shadow:none;font-weight:600;white-space:nowrap}
.st-key-nav button[kind="secondary"]{background:transparent;color:#101a33}
.st-key-nav button[kind="secondary"]:hover{background:#e6f6ef;color:#008F3D}
.cf-logo{display:flex;align-items:center;gap:.55rem;font-weight:800;font-size:1.3rem;letter-spacing:-.03em;color:#101a33;white-space:nowrap}
.cf-logo b{color:#008F3D;font-weight:800}
/* cartes : tout conteneur dont la cle commence par carte */
[class*="st-key-carte"]{background:#fff;border-radius:20px;padding:1.25rem 1.35rem;box-shadow:0 8px 30px rgba(16,80,60,.07)}
button[kind="primary"],button[kind="primaryFormSubmit"]{border-radius:999px;font-weight:600;background:#008F3D;border-color:#008F3D}
button[kind="primary"]:hover,button[kind="primaryFormSubmit"]:hover{background:#00722F;border-color:#00722F}
button[kind="secondary"],button[kind="secondaryFormSubmit"]{border-radius:999px;font-weight:600}
[data-testid="stForm"]{border:none;padding:0}
/* bandeau */
.cf-hero{position:relative;min-height:180px;display:flex;align-items:center;gap:1.1rem;border-radius:24px;overflow:hidden;padding:1.2rem .4rem}
.cf-hero.grand{min-height:200px}
.cf-hero>div{position:relative}
.cf-hero .t{font-size:2.1rem;font-weight:800;letter-spacing:-.03em;line-height:1.12;color:#101a33}
.cf-hero.grand .t{font-size:3rem}.cf-hero .t em{font-style:normal;color:#008F3D}
.cf-hero .s{color:#56617a;margin-top:.45rem;font-size:1.05rem}
.cf-titre{border-left:5px solid #008F3D;padding-left:.7rem;font-weight:750;font-size:1.25rem;margin:.2rem 0 .5rem;color:#101a33}
/* tableaux */
.cf-scroll{overflow-x:auto}
.cf-t{width:100%;border-collapse:collapse;font-size:.95rem}
.cf-t th{background:#f3f7f9;text-align:left;padding:.7rem .8rem;font-weight:650;color:#101a33;white-space:nowrap}
.cf-t th:first-child{border-radius:12px 0 0 12px}.cf-t th:last-child{border-radius:0 12px 12px 0}
.cf-t td{padding:.65rem .8rem;border-bottom:1px solid #edf2f4;color:#26314a}
.cf-t tr:last-child td{border-bottom:none}.cf-t .n{text-align:right;font-variant-numeric:tabular-nums}
.cf-av{display:inline-flex;align-items:center;justify-content:center;border-radius:50%;background:#d6f2e6;color:#07694a;font-weight:700;flex:none}
.cf-p{display:flex;align-items:center;gap:.7rem}.cf-p b{color:#101a33;font-weight:700;line-height:1.25}.cf-p small{display:block;color:#56617a;font-size:.88rem}
.cf-b{display:inline-block;border-radius:9px;padding:.2rem .6rem;font-size:.85rem;font-weight:650;white-space:nowrap;margin:.08rem .15rem .08rem 0}
.vert{background:#dcf7e8;color:#07633f}.jaune{background:#fff1cf;color:#7a4d00}.bleu{background:#e0effc;color:#134f86}
.gris{background:#e9edf1;color:#48536a}.rouge{background:#fde3e6;color:#9b1c31}
/* chiffres */
.cf-k{display:flex;align-items:center;gap:.9rem}.cf-k .i{width:50px;height:50px;border-radius:15px;background:#e2f6ed;display:flex;align-items:center;justify-content:center}
.cf-k .v{font-size:1.65rem;font-weight:800;line-height:1.05;color:#101a33;font-variant-numeric:tabular-nums}.cf-k .l{color:#56617a}
/* planning */
.cf-w{display:grid;grid-template-columns:58px repeat(6,minmax(105px,1fr));font-size:.85rem;min-width:720px}
.cf-w>div{border-bottom:1px solid #edf2f4;border-right:1px solid #edf2f4;min-height:36px;padding:2px}
.cf-w .h{color:#56617a;border-right:none;padding:8px 4px 0;font-variant-numeric:tabular-nums}
.cf-w .j{text-align:center;font-weight:650;padding:.5rem 0;color:#101a33}.cf-w .j.on{background:#dff5eb;border-radius:12px 12px 0 0;color:#07633f}
.cf-w .f{background:#f5f8f9}
.cf-ev{border-radius:7px;padding:4px 7px;font-weight:650;line-height:1.2;border-left:4px solid currentColor;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
/* etapes */
.cf-e{display:flex;align-items:center;gap:.6rem;flex-wrap:wrap;font-weight:600;color:#56617a}.cf-e span{display:flex;align-items:center;gap:.5rem}
.cf-e i{font-style:normal;width:28px;height:28px;border-radius:50%;display:flex;align-items:center;justify-content:center;background:#e2ebee;color:#48536a}
.cf-e .ok{color:#101a33}.cf-e .ok i{background:#008F3D;color:#fff}.cf-e hr{width:46px;border:none;border-top:2px solid #b7dccd;margin:0}
.cf-d{display:flex;justify-content:space-between;gap:1rem;padding:.6rem 0;border-bottom:1px solid #edf2f4}.cf-d span{color:#56617a}.cf-d b{text-align:right;color:#101a33}
@media(max-width:760px){.cf-hero.grand .t{font-size:2.1rem}}
</style>
"""

THEME = """<style>
/* Theme commun CliniqueFlow. "html body" donne la priorite sur les styles propres aux pages. */
:root{--cf-vert:#008F3D;--cf-vert-fonce:#00722F;--cf-vert-clair:#E6F5EC;--cf-fond:#F4F7FB;--cf-texte:#101A33;--cf-bord:#E3E9F2;--cf-ombre:0 2px 10px rgba(16,26,51,.05)}
html body .stApp,html body [data-testid="stAppViewContainer"],html body [data-testid="stMain"]{background:var(--cf-fond)}
html body div[class*="st-key-carte"][class]:not(.st-key-carte_evolution):not(.st-key-carte_repartition):not(.st-key-carte_rdv):not(.st-key-carte_taches),html body div[class*="st-key-np_carte_"][class],html body div[class*="st-key-sec_"][class],
html body .st-key-rl_table,html body .st-key-hi_filtres,html body .hi-zone,
html body .st-key-sv_creer_carte,html body .st-key-sv_restaurer_carte{background:#fff;border:1px solid var(--cf-bord)!important;border-radius:12px!important;box-shadow:var(--cf-ombre)!important}
html body .st-key-nav{border-radius:0;box-shadow:var(--cf-ombre);border-bottom:1px solid var(--cf-bord)}
html body .st-key-nav button p{font-size:.95rem!important}
html body button[kind="primary"],html body button[kind="primaryFormSubmit"]{border-radius:10px}
html body .st-key-nav button[kind="primary"]{background:var(--cf-vert);color:#fff;border-radius:999px}
/* menu lateral Parametres : identique sur les 7 pages */
html body .st-key-carte_pmenu button{height:46px;min-height:46px;justify-content:flex-start;padding:0 .75rem;border:none;border-left:4px solid transparent;border-radius:8px!important;box-shadow:none;background:transparent;color:var(--cf-texte)}
html body .st-key-carte_pmenu button>div{justify-content:flex-start;gap:.65rem;flex-wrap:nowrap}
html body .st-key-carte_pmenu button p{font-size:.93rem!important;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
html body .st-key-carte_pmenu [data-testid="stIconMaterial"]{display:inline-block;font-size:20px;width:20px}
html body .st-key-carte_pmenu button[kind="primary"]{background:var(--cf-vert-clair);border-left-color:var(--cf-vert);color:var(--cf-texte)}
html body .st-key-carte_pmenu button:hover{background:var(--cf-vert-clair)}
/* menu Parametres fixe pendant le defilement (grand ecran) */
@media(min-width:1001px){
 [data-testid="stColumn"]:has(.st-key-carte_pmenu){position:sticky;top:84px;align-self:flex-start;max-height:calc(100vh - 100px);overflow-y:auto}
}
/* tablette : le menu passe au-dessus du contenu */
@media(max-width:1000px){
 [data-testid="stHorizontalBlock"]:has(>[data-testid="stColumn"] .st-key-carte_pmenu){flex-wrap:wrap}
 [data-testid="stHorizontalBlock"]:has(>[data-testid="stColumn"] .st-key-carte_pmenu)>[data-testid="stColumn"]{flex:1 1 100%!important;width:100%!important;min-width:100%!important}
}
/* barre de navigation et tableaux : defilement au lieu de debordement */
@media(max-width:1100px){html body .st-key-nav{overflow-x:auto}}
@media(max-width:640px){html body .stMainBlockContainer{padding-left:1rem;padding-right:1rem}}
html body .st-key-rl_table,html body .st-key-carte_liste{overflow-x:auto}
.st-key-rl_table [data-testid="stHorizontalBlock"],.st-key-carte_liste [data-testid="stHorizontalBlock"]{flex-wrap:nowrap;min-width:640px}
.st-key-rl_table [data-testid="stColumn"],.st-key-carte_liste [data-testid="stColumn"]{min-width:0!important}
</style>"""
CSS += THEME

ICONES = {
    "patients": '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20c0-4 3-6 6.500-6s6.500 2 6.500 6M16 5a3.500 3.500 0 0 1 0 6.500M18 14.500c2.200.8 3.500 2.700 3.500 5.500"/>',
    "medecins": '<path d="M6 3H4v6a5 5 0 0 0 10 0V3h-2M9 14v2a5 5 0 0 0 10 0v-2"/><circle cx="19" cy="11.500" r="2.200"/>',
    "calendrier": '<rect x="3" y="5" width="18" height="16" rx="3"/><path d="M3 10h18M8 3v4M16 3v4M9 15l2 2 4-4"/>',
    "coeur": '<path d="M12 20.500C5 15.500 3 12 3 8.500A4.700 4.700 0 0 1 12 6.500a4.700 4.700 0 0 1 9 2c0 3.500-2 7-9 12Z"/><path d="M4 12h4l2-3 3 6 2-3h4"/>',
}


def icone(nom, taille=28):
    dessin = (f'<g fill="none" stroke="#008F3D" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
              f'{ICONES[nom]}</g>')
    return image_svg(dessin, "0 0 24 24", taille, taille)


def date_fr(d, court=False):
    if court:
        return f"{d.day:02d}/{d.month:02d}/{d.year}"
    return f"{JOURS[d.weekday()].capitalize()} {d.day} {MOIS[d.month - 1]} {d.year}"


def nombre(n):
    return f"{n:,}".replace(",", "\u202f")


def badge(statut):
    texte, couleur = STATUTS[statut]
    return f'<span class="cf-b {couleur}">{texte}</span>'


def etiquettes(liste, couleur="vert", vide="Aucune"):
    return "".join(f'<span class="cf-b {couleur}">{e(x)}</span>' for x in liste) or f'<span style="color:#56617a">{vide}</span>'


def personne(nom, sous="", taille=42):
    mots = [m for m in nom.replace("Dr.", "").split() if m]
    initiales = (mots[0][0] + mots[-1][0]).upper() if mots else "?"
    return (f'<div class="cf-p"><span class="cf-av" style="width:{taille}px;height:{taille}px;font-size:{taille * .36:.0f}px">'
            f'{e(initiales)}</span><div><b>{e(nom)}</b><small>{e(sous)}</small></div></div>')


def hero(titre, sous, image, grand=False):
    """titre peut contenir <em> : ne jamais y mettre un texte saisi par l'utilisateur."""
    st.html(f'<div class="cf-hero{" grand" if grand else ""}"><div><div class="t">{titre}</div><div class="s">{sous}</div></div></div>')


def titre(texte):
    st.html(f'<div class="cf-titre">{e(texte)}</div>')


def tableau(entetes, lignes, droite=()):
    """Tableau HTML. Les cellules sont deja du HTML : passer les donnees par e()."""
    cl = lambda i: ' class="n"' if i in droite else ""
    th = "".join(f"<th{cl(i)}>{x}</th>" for i, x in enumerate(entetes))
    tr = "".join("<tr>" + "".join(f"<td{cl(i)}>{c}</td>" for i, c in enumerate(l)) + "</tr>" for l in lignes)
    st.html(f'<div class="cf-scroll"><table class="cf-t"><thead><tr>{th}</tr></thead><tbody>{tr}</tbody></table></div>')


def chiffre(cle, nom_icone, valeur, libelle):
    with st.container(key=f"carte_k_{cle}"):
        st.html(f'<div class="cf-k"><div class="i">{icone(nom_icone)}</div><div><div class="v">{e(str(valeur))}</div>'
                f'<div class="l">{e(libelle)}</div></div></div>')


def details(paires):
    st.html("".join(f'<div class="cf-d"><span>{e(a)}</span><b>{e(str(b))}</b></div>' for a, b in paires))


# Rapports et Parametres : meme theme que la page Consultations, fond uni sans decorations.
# "html body" donne la priorite sur les styles propres a ces pages.
FOND_SIMPLE = """<style>
html body .stApp,html body [data-testid="stAppViewContainer"],html body [data-testid="stMain"]{background:#F4F7FB!important}
[data-testid="stAppViewContainer"]::before,[data-testid="stAppViewContainer"]::after,.cf-feuille{display:none!important}
html body .cf-titre{border-left:6px solid #008F3D!important;padding-left:1.5rem!important}
html body .cf-titre b{font-size:2.2rem!important;line-height:1.15!important;color:#0b1446!important}
html body .cf-titre span{font-size:1.05rem!important;color:#1c2756!important}
html body [class*="st-key-carte_"],html body [class*="st-key-np_carte_"],html body .st-key-rl_table,
html body .st-key-hi_filtres,html body .hi-zone,html body [class*="st-key-sec_"],
html body .st-key-sv_creer_carte,html body .st-key-sv_restaurer_carte{background:#fff!important;
 border:none!important;border-radius:18px!important;box-shadow:0 6px 24px rgba(16,40,80,.06)!important}
html body .st-key-rap_entete,html body .st-key-rl_head,html body .hi th{background:#eaf6f1!important}
html body [data-testid="stMain"] button[kind="primary"]{border-radius:10px!important}
html body .st-key-carte_pmenu button[kind="primary"]{border-radius:12px!important}
</style>"""


def aller(page, **etat):
    """Change de page et relance l'affichage."""
    st.session_state.page = page
    st.session_state.update(etat)
    st.rerun()


def message(texte):
    """Message affiche apres le prochain rechargement."""
    st.session_state.message = texte
