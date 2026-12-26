"""Envoi des SMS (Twilio), des emails et rappels de rendez-vous. Jamais de faux envoi : chaque statut est reel."""
import base64
import json
import os
import re
import smtplib
import ssl
import threading
import tomllib
from datetime import date, datetime, timedelta
from email.message import EmailMessage
from pathlib import Path
from urllib import error, parse, request

from pymongo.errors import DuplicateKeyError

import audit
from connexion import jour

SECRETS = Path(__file__).parent / ".streamlit" / "secrets.toml"


def config():
    """secrets.toml, puis fichier .env, puis variables d'environnement (prioritaires)."""
    cfg = tomllib.loads(SECRETS.read_text(encoding="utf-8-sig")) if SECRETS.exists() else {}
    env = Path(__file__).parent / ".env"
    if env.exists():
        for ligne in env.read_text(encoding="utf-8-sig").splitlines():
            cle, egal, valeur = ligne.strip().partition("=")
            if egal and not cle.startswith("#"):
                cfg[cle.strip()] = valeur.strip().strip("'\"")
    cfg.update({k: v for k, v in os.environ.items() if k.startswith(("SMTP_", "SMS_", "EMAIL_"))})
    for nouveau, ancien in (("SMTP_USER", "EMAIL_EXPEDITEUR"), ("SMTP_PASSWORD", "EMAIL_MOT_DE_PASSE"),
                            ("SMS_ACCOUNT_SID", "TWILIO_SID"), ("SMS_AUTH_TOKEN", "TWILIO_TOKEN"),
                            ("SMS_FROM_NUMBER", "TWILIO_NUMERO")):
        cfg.setdefault(nouveau, cfg.get(ancien, ""))
    return cfg


def _liste(valeur):
    return [x.strip() for x in valeur.split(",") if x.strip()] if isinstance(valeur, str) else list(valeur or [])


def numero(tel):
    """06 12 34 56 78 -> +212612345678"""
    n = re.sub(r"[^\d+]", "", tel or "")
    if n.startswith("0"):
        return "+212" + n[1:]
    return n if n.startswith("+") or not n else "+" + n


def expedier_sms(tel, message):
    """(statut, erreur). ENVOYE seulement si Twilio a accepte le message."""
    cfg, n = config(), numero(tel)
    if not re.fullmatch(r"\+212[67]\d{8}", n):
        return "NUMERO_INVALIDE", "Numéro marocain absent ou invalide"
    sid, jeton, source = cfg["SMS_ACCOUNT_SID"], cfg["SMS_AUTH_TOKEN"], cfg["SMS_FROM_NUMBER"]
    if not (sid and jeton and source):
        return "NON_CONFIGURE", "SMS_ACCOUNT_SID, SMS_AUTH_TOKEN ou SMS_FROM_NUMBER manquant"
    # Protection : les donnees de demonstration contiennent des numeros qui peuvent appartenir a des inconnus
    if n not in [numero(x) for x in _liste(cfg.get("SMS_AUTORISES"))]:
        return "NON_AUTORISE", "Numéro absent de SMS_AUTORISES"
    req = request.Request(f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json",
                          parse.urlencode({"To": n, "From": source, "Body": message}).encode())
    req.add_header("Authorization", "Basic " + base64.b64encode(f"{sid}:{jeton}".encode()).decode())
    try:
        with request.urlopen(req, timeout=15) as r:
            json.load(r)
        return "ENVOYE", ""
    except error.HTTPError as err:
        return "ECHEC", f"Twilio {err.code} : {err.read().decode(errors='replace')[:200]}"
    except (OSError, ValueError) as err:
        return "ECHEC", str(err)[:200]


def expedier_email(adresse, message, objet="CliniqueFlow : notification"):
    """(statut, erreur). ENVOYE seulement si le serveur SMTP a accepte le message."""
    cfg, a = config(), (adresse or "").strip().lower()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", a):
        return "SANS_ADRESSE", "Adresse email absente ou invalide"
    if not (cfg["SMTP_USER"] and cfg["SMTP_PASSWORD"]):
        return "NON_CONFIGURE", "SMTP_USER ou SMTP_PASSWORD manquant"
    if a not in [x.lower() for x in _liste(cfg.get("EMAIL_AUTORISES"))]:
        return "NON_AUTORISE", "Adresse absente de EMAIL_AUTORISES"
    m = EmailMessage()
    m["Subject"], m["From"], m["To"] = objet, cfg["SMTP_USER"], a
    m.set_content(message)
    hote, port = cfg.get("SMTP_HOST") or "smtp.gmail.com", int(cfg.get("SMTP_PORT") or 465)
    try:
        classe = smtplib.SMTP_SSL if port == 465 else smtplib.SMTP
        with classe(hote, port, timeout=15) as serveur:
            if port != 465:
                serveur.starttls(context=ssl.create_default_context())
            serveur.login(cfg["SMTP_USER"], cfg["SMTP_PASSWORD"])
            serveur.send_message(m)
        return "ENVOYE", ""
    except (OSError, smtplib.SMTPException) as err:
        return "ECHEC", str(err)[:200]


def envoyer_sms(tel, message):
    return expedier_sms(tel, message)[0]


def envoyer_email(adresse, message):
    return expedier_email(adresse, message)[0]


def _journaliser_envois(base, destinataire, resultats):
    """Ajoute a l'historique les envois reellement tentes : accepte (ENVOYE) ou refuse (ECHEC)."""
    for canal, statut in resultats.items():
        if statut not in ("ENVOYE", "ECHEC"):      # rien n'a ete envoye (non configure, non autorise...)
            continue
        if audit._base is None:                    # script lance hors de l'application
            audit.initialiser(base)
        nom = "Email" if canal == "email" else "SMS"
        texte = f"{nom} envoyé à {destinataire}." if statut == "ENVOYE" else f"Échec de l’envoi d’un {nom} à {destinataire}."
        audit.log_activity("NOTIFICATION", "NOTIFICATIONS", texte,
                           "SUCCESS" if statut == "ENVOYE" else "FAILED", user_id="systeme")


# ---------------- Notifications du personnel (preferences par compte) ----------------
EVENEMENTS = {"rdv_nouveau": "Nouveau rendez-vous", "rdv_annule": "Rendez-vous annulé",
              "patient_nouveau": "Nouveau patient", "demande": "Demande en attente"}


def preferences(base, compte_id):
    p = base.preferences_notif.find_one({"_id": compte_id}) or {}
    return ({k: p.get("evenements", {}).get(k, True) for k in EVENEMENTS},
            {k: p.get("canaux", {}).get(k, True) for k in ("email", "sms", "app")})


def notifier_personnel(base, evenement, objet_id, details, evenement_bis=None):
    """Une notification par compte Admin / Secretaire et par evenement (l'_id empeche les doublons).
    evenement_bis sert si le compte a desactive le premier."""
    for u in base.comptes.find({"role": {"$in": ["Admin", "Secrétaire"]}, "actif": {"$ne": False}}):
        evenements, canaux = preferences(base, u["_id"])
        ev = evenement if evenements[evenement] else evenement_bis
        if not ev or not evenements[ev] or not any(canaux.values()):
            continue
        titre = EVENEMENTS[ev]
        message = f"{titre} : {details}"
        cle = f"staff-{evenement}-{objet_id}-{u['_id']}"
        try:
            base.notifications.insert_one({
                "_id": cle, "compte_id": u["_id"], "destinataire": u.get("nom") or u["_id"], "type": ev,
                "message": message, "in_app": canaux["app"], "lu": False, "date": datetime.now(), "statuts": {}})
        except DuplicateKeyError:
            continue
        envois = {}
        if canaux["email"]:
            envois["email"] = expedier_email(
                u.get("email"), f"Bonjour,\n\n{message}.\n\nConnectez-vous à CliniqueFlow pour les détails.\n",
                f"CliniqueFlow : {titre.lower()}")
        if canaux["sms"]:        # pas de nom de patient par SMS
            envois["sms"] = expedier_sms(u.get("telephone"), f"CliniqueFlow : {titre.lower()} ({objet_id}).")
        base.notifications.update_one({"_id": cle}, {"$set": {
            "statuts": {k: v[0] for k, v in envois.items()},
            "erreurs": {k: v[1] for k, v in envois.items() if v[1]},
            "dates_envoi": {k: datetime.now() for k, v in envois.items() if v[0] == "ENVOYE"}}})
        _journaliser_envois(base, u.get("nom") or u["_id"], {k: v[0] for k, v in envois.items()})


def notifier_en_fond(*args, **kwargs):
    """Les envois ne ralentissent ni ne bloquent l'operation principale."""
    def tache():
        try:
            notifier_personnel(*args, **kwargs)
        except Exception as err:
            print("Notification du personnel impossible :", err)
    threading.Thread(target=tache, daemon=True).start()


def notifier(base, cle, personne, message):
    """Site web + SMS + email. Un canal deja envoye pour cette cle n'est pas renvoye."""
    canaux = base.parametres.find_one({"_id": "canaux"}) or {}
    if canaux.get("actives", True) is False:
        return None
    ancien = base.notifications.find_one({"_id": cle}) or {}
    statuts = dict(ancien.get("statuts", {}))
    tentes = {}
    for canal, envoi, champ in (("sms", envoyer_sms, "telephone"), ("email", envoyer_email, "email")):
        if canaux.get(canal, True) and statuts.get(canal) != "ENVOYE":
            statuts[canal] = tentes[canal] = envoi(personne.get(champ), message)
    if ancien and statuts == ancien.get("statuts"):
        return None
    base.notifications.replace_one({"_id": cle}, {
        "compte_id": personne.get("_id"), "destinataire": personne.get("nom"), "message": message,
        "statuts": statuts, "lu": ancien.get("lu", False), "date": ancien.get("date", datetime.now())}, upsert=True)
    _journaliser_envois(base, personne.get("nom"), tentes)
    resume = ", ".join(["site : OK"] + [f"{k} : {v.lower()}" for k, v in statuts.items()])
    base.activites.insert_one({"texte": f"Notification à {personne.get('nom')} : {message} ({resume})",
                               "icone": "sms", "date": datetime.now()})
    return resume


def rappels_de_demain(base):
    """Un SMS par patient, et un SMS recapitulatif par medecin."""
    demain = date.today() + timedelta(days=1)
    rdvs = list(base.rendez_vous.find({"date": jour(demain), "statut": {"$in": ["CONFIRME", "EN_ATTENTE"]}}).sort("heure", 1))
    resultats, agendas = [], {}
    modele = (base.parametres.find_one({"_id": "modeles"}) or {}).get("rappel")
    for r in rdvs:
        p = base.patients.find_one({"_id": r["patient"]["_id"]}) or {}
        resultats.append(notifier(base, f"rappel-{r['_id']}-{demain}", p,
                                  (modele or "CliniqueFlow : rappel, rendez-vous demain {date} a {heure} avec {medecin}.").replace(
                                      "{date}", f"{demain:%d/%m}").replace("{heure}", r["heure"]).replace("{medecin}", r["medecin"]["nom"])))
        agendas.setdefault(r["medecin"]["_id"], []).append(r["heure"])
    for mid, heures in agendas.items():
        m = base.medecins.find_one({"_id": mid}) or {}
        resultats.append(notifier(base, f"agenda-{mid}-{demain}", m,
                                  f"CliniqueFlow : {len(heures)} rendez-vous demain {demain:%d/%m}, le premier a {heures[0]}."))
    return [x for x in resultats if x]
