"""Section Roles et permissions des parametres."""
from html import escape

import streamlit as st

import permissions as p
import ui

CSS = """<style>
.rl-t{font-size:1.5rem;font-weight:800;color:#0b1446}
[class*="st-key-rl_card_"] button{width:100%;min-height:100px;justify-content:flex-start;text-align:left;
 padding:1rem 1.6rem;border-radius:16px;background:#fff;border:1px solid #e6ebf2;color:#0b1446}
[class*="st-key-rl_card_"] button[kind="primary"]{background:#e8f9ec;border-color:#a9e3b6;color:#0b1446}
[class*="st-key-rl_card_"] button p{font-size:1rem;line-height:1.6}
.st-key-rl_add button{border:1px solid #008F3D;color:#008F3D;border-radius:14px}
.st-key-rl_table{border:1px solid #e6ebf2;border-radius:16px;background:#fff;overflow:hidden;gap:0}
.st-key-rl_head{background:#e6f8ea;padding:.7rem 1.4rem}
[class*="st-key-rl_row_"]{border-top:1px solid #e6ebf2;padding:.25rem 1.4rem}
.rl-c{font-weight:800;color:#0b1446;text-align:center}.rl-f{color:#0b1446}
[class*="st-key-rl_row_"] [data-testid="stCheckbox"]{display:flex;justify-content:center}
.st-key-rl_save button{background:#008F3D;border:none;border-radius:14px;min-height:54px;padding:0 2.5rem}
</style>"""


def _executer(action, texte):
    try:
        action()
    except p.ErreurMetier as err:
        st.error(str(err))
    else:
        ui.message(texte)
        st.rerun()


@st.dialog("Ajouter un rôle")
def _ajouter(c):
    nom = st.text_input("Nom du rôle", max_chars=32)
    description = st.text_area("Description", max_chars=120)
    st.caption("Le rôle est créé sans aucune permission : activez-les ensuite dans le tableau.")
    if st.button("Créer le rôle", type="primary"):
        def action():
            st.session_state.rl_choix = p.creer_role(c, nom, description)
        _executer(action, "Rôle créé")


@st.dialog("Modifier le rôle")
def _modifier(c, r):
    nom = st.text_input("Nom du rôle", r["name"], max_chars=32, disabled=r["systeme"])
    description = st.text_area("Description", r["description"], max_chars=120)
    if st.button("Enregistrer", type="primary"):
        _executer(lambda: p.modifier_role(c, r["_id"], nom, description), "Rôle modifié")


@st.dialog("Supprimer le rôle")
def _supprimer(c, r):
    st.warning(f"Supprimer définitivement le rôle « {r['name']} » ?")
    if st.button("Confirmer la suppression", type="primary"):
        _executer(lambda: p.supprimer_role(c, r["_id"]), "Rôle supprimé")


def section(c):
    st.html(CSS)
    ordre = list(p.SYSTEME)
    roles = {r["_id"]: r for r in sorted(c.base.roles.find(), key=lambda r: (
        ordre.index(r["_id"]) if r["_id"] in ordre else len(ordre), r["name"].lower()))}
    choisi = st.session_state.get("rl_choix")
    if choisi not in roles:
        choisi = st.session_state.rl_choix = "Admin"

    a, b = st.columns([4, 1], vertical_alignment="center")
    a.html('<div class="rl-t">Rôles disponibles</div>')
    if b.button("Ajouter un rôle", key="rl_add", width="stretch"):
        _ajouter(c)
    colonnes = st.columns(4)
    for i, (cle, r) in enumerate(roles.items()):
        with colonnes[i % 4]:
            if st.button(f"**{r['name']}**  \n{r['description']}", key=f"rl_card_{i}", width="stretch",
                         type="primary" if cle == choisi else "secondary"):
                st.session_state.rl_choix = cle
                st.rerun()
    st.divider()

    r = roles[choisi]
    a, b, d = st.columns([4, 1, 1], vertical_alignment="center")
    a.html('<div class="rl-t">Permissions par rôle</div>')
    if b.button("Modifier", key="rl_edit", type="tertiary"):
        _modifier(c, r)
    if not r["systeme"] and d.button("Supprimer", key="rl_del", type="tertiary"):
        _supprimer(c, r)

    # les 4 roles systeme, plus le role personnalise selectionne
    affiches = ordre + ([choisi] if choisi not in ordre else [])
    largeurs = [2.2] + [1.5] * len(affiches)
    changements = {}
    with st.container(key="rl_table"):
        with st.container(key="rl_head"):
            cols = st.columns(largeurs)
            cols[0].html('<div class="rl-c" style="text-align:left">Fonctionnalité</div>')
            for col, cle in zip(cols[1:], affiches):
                marque = "text-decoration:underline;color:#008F3D" if cle == choisi else ""
                col.html(f'<div class="rl-c" style="{marque}">{escape(roles[cle]["name"])}</div>')
        for module, libelle in p.MODULES.items():
            with st.container(key=f"rl_row_{module}"):
                cols = st.columns(largeurs, vertical_alignment="center")
                cols[0].html(f'<div class="rl-f">{libelle}</div>')
                for col, cle in zip(cols[1:], affiches):
                    actuel = p.peut(c.base, cle, module)
                    valeur = col.toggle(f"{cle} {libelle}", actuel, label_visibility="collapsed",
                                        key=f"rl_{cle}_{module}_{roles[cle]['updated_at'].timestamp()}",
                                        disabled=module not in p.modifiables(cle))
                    if valeur != actuel:
                        changements.setdefault(cle, {})[module] = valeur
    with st.container(horizontal=True, horizontal_alignment="right"):
        if st.button("Enregistrer les modifications", key="rl_save", type="primary"):
            if changements:
                _executer(lambda: p.enregistrer_permissions(c, changements), "Permissions enregistrées")
            else:
                st.toast("Aucune modification à enregistrer.")
