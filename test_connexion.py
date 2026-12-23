# Verifie que le PC est pret pour le projet M115.
# Lancement : python test_connexion.py
import sys
from pymongo import MongoClient, WriteConcern
from pymongo.errors import PyMongoError

URI = "mongodb://localhost:27018,localhost:27019,localhost:27020/?replicaSet=rsClinique"


def verifier():
    client = MongoClient(URI, serverSelectionTimeoutMS=8000)

    # 1. La connexion
    client.admin.command("ping")
    print("[OK] 1. Connexion au replica set")

    # 2. La version
    version = client.server_info()["version"]
    print(f"[{'OK' if version.startswith('8.0') else 'ATTENTION'}] 2. Version MongoDB : {version}")

    # 3. Un chef et deux copies
    membres = client.admin.command("replSetGetStatus")["members"]
    etats = sorted(m["stateStr"] for m in membres)
    for m in membres:
        print("       ", m["name"], m["stateStr"])
    if etats != ["PRIMARY", "SECONDARY", "SECONDARY"]:
        print("[ERREUR] 3. Il faut 1 PRIMARY et 2 SECONDARY")
        return False
    print("[OK] 3. 1 PRIMARY et 2 SECONDARY")

    # 4. Une ecriture confirmee par la majorite (base temporaire)
    base = client["test_m115"]
    base.drop_collection("essai")
    essai = base.create_collection("essai")
    essai.with_options(write_concern=WriteConcern("majority", wtimeout=8000)).insert_one({"n": 1})
    print("[OK] 4. Ecriture confirmee par la majorite")

    # 5. Une transaction annulee ne doit rien laisser dans la base
    with client.start_session() as session:
        session.start_transaction()
        essai.insert_one({"n": 2}, session=session)
        session.abort_transaction()
    if essai.count_documents({}) != 1:
        print("[ERREUR] 5. La transaction n'a pas ete annulee")
        return False
    print("[OK] 5. Les transactions fonctionnent")

    client.drop_database("test_m115")
    print("\nTOUT EST PRET : l'application pourra fonctionner sur ce PC.")
    return True


try:
    reussi = verifier()
except PyMongoError as erreur:
    print("[ERREUR]", type(erreur).__name__, ":", str(erreur)[:300])
    print("Verifiez que les 3 fenetres sont ouvertes et que rs.initiate() a ete fait.")
    reussi = False
sys.exit(0 if reussi else 1)
