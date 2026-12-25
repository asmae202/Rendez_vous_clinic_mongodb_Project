"""Envoi des SMS (Twilio), des emails et rappels de rendez-vous. Sans configuration : mode SIMULE."""
import base64
import json
import re
import smtplib
import tomllib
from datetime import date, datetime, timedelta
from email.message import EmailMessage
from pathlib import Path
from urllib import parse, request

from connexion import jour

SECRETS = Path(__file__).parent / ".streamlit" / "secrets.toml"


def config():
    return tomllib.loads(SECRETS.read_text(encoding="utf-8-sig")) if SECRETS.exists() else {}


def numero(tel):
    """06 12 34 56 78 -> +212612345678"""
    n = re.sub(r"[^\d+]", "", tel or "")
    if n.startswith("0"):
        return "+212" + n[1:]
    return n if n.startswith("+") or not n else "+" + n


def envoyer_sms(tel, message):
    """Retourne ENVOYE, SIMULE ou ECHEC. Seuls les numeros de SMS_AUTORISES recoivent un vrai SMS."""
    cfg, n = config(), numero(tel)
    if not n:
        return "ECHEC"
    if n not in [numero(x) for x in cfg.get("SMS_AUTORISES", [])] or "TWILIO_SID" not in cfg:
        return "SIMULE"
    sid = cfg["TWILIO_SID"]
    req = request.Request(f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json",
                          parse.urlencode({"To": n, "From": cfg["TWILIO_NUMERO"], "Body": message}).encode())
    req.add_header("Authorization", "Basic " + base64.b64encode(f"{sid}:{cfg['TWILIO_TOKEN']}".encode()).decode())
    try:
        with request.urlopen(req, timeout=15) as r:
            json.load(r)
        return "ENVOYE"   # accepte par Twilio
    except OSError as err:
        print("SMS refuse :", err)
        return "ECHEC"


def envoyer_email(adresse, message):
    """Envoi par Gmail. Seules les adresses de EMAIL_AUTORISES recoivent un vrai email."""
    cfg, a = config(), (adresse or "").strip().lower()
    if not a:
        return "SANS ADRESSE"
    if a not in [x.lower() for x in cfg.get("EMAIL_AUTORISES", [])] or "EMAIL_EXPEDITEUR" not in cfg:
        return "SIMULE"
    m = EmailMessage()
    m["Subject"], m["From"], m["To"] = "CliniqueFlow : notification", cfg["EMAIL_EXPEDITEUR"], a
    m.set_content(message)
    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=15) as serveur:
            serveur.login(cfg["EMAIL_EXPEDITEUR"], cfg["EMAIL_MOT_DE_PASSE"])
            serveur.send_message(m)
        return "ENVOYE"
    except OSError as err:
        print("Email refuse :", err)
        return "ECHEC"


def notifier(base, cle, personne, message):
    """Site web + SMS + email. Un canal deja envoye pour cette cle n'est pas renvoye."""
    canaux = base.parametres.find_one({"_id": "canaux"}) or {}
    if canaux.get("actives", True) is False:
        return None
    ancien = base.notifications.find_one({"_id": cle}) or {}
    statuts = dict(ancien.get("statuts", {}))
    for canal, envoi, champ in (("sms", envoyer_sms, "telephone"), ("email", envoyer_email, "email")):
        if canaux.get(canal, True) and statuts.get(canal) != "ENVOYE":
            statuts[canal] = envoi(personne.get(champ), message)
    if ancien and statuts == ancien.get("statuts"):
        return None
    base.notifications.replace_one({"_id": cle}, {
        "compte_id": personne.get("_id"), "destinataire": personne.get("nom"), "message": message,
        "statuts": statuts, "lu": ancien.get("lu", False), "date": ancien.get("date", datetime.now())}, upsert=True)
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
