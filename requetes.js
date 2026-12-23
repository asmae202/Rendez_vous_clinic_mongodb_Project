// E3 : les 5 acces du sujet (A1 a A5) + 5 requetes au choix (C1 a C5).
// Lancement, sur une seule ligne :
// mongosh "mongodb://localhost:27018,localhost:27019,localhost:27020/clinique_m115?replicaSet=rsClinique" --file requetes.js

const n = new Date();
const AUJOURDHUI = new Date(Date.UTC(n.getFullYear(), n.getMonth(), n.getDate()));
const plusJours = (d, k) => new Date(d.getTime() + k * 86400000);
const titre = t => print("\n========== " + t + " ==========");
const montrer = x => printjson(x);

const MEDECIN = "M01";
const PATIENT = db.consultations.findOne()?.patient_id;

// On choisit une journee a venir qui a encore des creneaux libres
const agendaLibre = db.agendas.find({ medecin_id: MEDECIN, date: { $gt: AUJOURDHUI }, "creneaux.libre": true })
  .sort({ date: 1 }).limit(1).next();
const JOUR = agendaLibre.date;

titre("A1. Creneaux libres d'un medecin pour une journee");
montrer(db.agendas.aggregate([
  { $match: { _id: agendaLibre._id } },
  { $project: { date: 1, libres: { $map: {
      input: { $filter: { input: "$creneaux", as: "c", cond: "$$c.libre" } }, as: "c", in: "$$c.heure" } } } }
]).toArray());

titre("A2. Prendre un rendez-vous (transaction)");
const heure = agendaLibre.creneaux.find(c => c.libre).heure;
const medecin = db.medecins.findOne({ _id: MEDECIN }, { nom: 1, specialite: 1 });
const patient = db.patients.findOne({ _id: PATIENT }, { nom: 1 });
const session = db.getMongo().startSession();
const sdb = session.getDatabase(db.getName());
session.startTransaction({ writeConcern: { w: "majority" } });
try {
  const r = sdb.agendas.updateOne(
    { _id: agendaLibre._id, creneaux: { $elemMatch: { heure: heure, libre: true } } },
    { $set: { "creneaux.$.libre": false } });
  if (r.modifiedCount === 0) throw new Error("creneau deja pris");
  sdb.rendez_vous.insertOne({ _id: "R_TEST", medecin, patient, date: JOUR, heure, motif: "Test", statut: "CONFIRME" });
  session.commitTransaction();
  print("Transaction validee :");
  montrer(db.rendez_vous.findOne({ _id: "R_TEST" }));
} catch (e) {
  session.abortTransaction();
  print("Transaction annulee : " + e.message);
} finally { session.endSession(); }
// Remise en etat, pour pouvoir relancer le fichier
if (db.rendez_vous.deleteOne({ _id: "R_TEST" }).deletedCount === 1)
  db.agendas.updateOne({ _id: agendaLibre._id, "creneaux.heure": heure }, { $set: { "creneaux.$.libre": true } });

titre("A3. Agenda du jour d'un medecin");
montrer(db.rendez_vous.find(
  { "medecin._id": MEDECIN, date: JOUR, statut: { $ne: "ANNULE" } },
  { heure: 1, "patient.nom": 1, motif: 1, statut: 1 }).sort({ heure: 1 }).limit(5).toArray());

titre("A4. Historique des consultations d'un patient (3 dernieres)");
montrer(db.consultations.find({ patient_id: PATIENT }, { notes: 0 }).sort({ date: -1 }).limit(3).toArray());

titre("A5. Nombre de consultations par specialite et par mois (extrait)");   // agregation 1
montrer(db.consultations.aggregate([
  { $group: { _id: { specialite: "$specialite", mois: { $dateToString: { format: "%Y-%m", date: "$date" } } },
              nombre: { $sum: 1 } } },
  { $sort: { "_id.mois": -1, "_id.specialite": 1 } },
  { $limit: 5 }
]).toArray());

titre("C1. Taux d'absence par medecin (5 plus eleves)");                     // agregation 2
montrer(db.rendez_vous.aggregate([
  { $match: { statut: { $in: ["TERMINE", "ABSENT"] } } },
  { $group: { _id: "$medecin.nom", total: { $sum: 1 },
              absents: { $sum: { $cond: [{ $eq: ["$statut", "ABSENT"] }, 1, 0] } } } },
  { $project: { total: 1, absents: 1, taux: { $round: [{ $multiply: [100, { $divide: ["$absents", "$total"] }] }, 1] } } },
  { $sort: { taux: -1 } }, { $limit: 5 }
]).toArray());

titre("C2. Les 10 diagnostics les plus frequents");                          // agregation 3
montrer(db.consultations.aggregate([
  { $group: { _id: "$diagnostic", nombre: { $sum: 1 } } },
  { $sort: { nombre: -1 } }, { $limit: 10 }
]).toArray());

titre("C3. Les 5 medicaments les plus prescrits ($unwind)");                 // agregation 4
montrer(db.consultations.aggregate([
  { $unwind: "$medicaments" },
  { $group: { _id: "$medicaments.nom", nombre: { $sum: 1 }, duree_moyenne: { $avg: "$medicaments.duree_jours" } } },
  { $sort: { nombre: -1 } }, { $limit: 5 }
]).toArray());

titre("C4. Rendez-vous du jour avec les allergies du patient ($lookup)");    // agregation 5
montrer(db.rendez_vous.aggregate([
  { $match: { "medecin._id": MEDECIN, date: JOUR, statut: { $ne: "ANNULE" } } },
  { $lookup: { from: "patients", localField: "patient._id", foreignField: "_id", as: "fiche" } },
  { $unwind: "$fiche" },
  { $project: { _id: 0, heure: 1, patient: "$patient.nom", telephone: "$fiche.telephone", allergies: "$fiche.allergies" } },
  { $sort: { heure: 1 } }, { $limit: 3 }
]).toArray());

titre("C5. Taux de remplissage des agendas sur 30 jours (5 premiers)");      // agregation 6
montrer(db.agendas.aggregate([
  { $match: { date: { $gte: AUJOURDHUI, $lt: plusJours(AUJOURDHUI, 30) } } },
  { $unwind: "$creneaux" },
  { $group: { _id: "$medecin_id", total: { $sum: 1 }, pris: { $sum: { $cond: ["$creneaux.libre", 0, 1] } } } },
  { $project: { total: 1, pris: 1, taux: { $round: [{ $multiply: [100, { $divide: ["$pris", "$total"] }] }, 1] } } },
  { $sort: { taux: -1 } }, { $limit: 5 }
]).toArray());
