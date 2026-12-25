"""
seed.py — Populates the initial `drug_salt_catalog` and demo accounts.

Safe to run multiple times (idempotent): it checks if records already exist
before inserting so it never duplicates data.

Demo Accounts (for quick testing & Microsoft interview demos):
  - Patient:   ramesh@anvay.demo / AnvayDemo123!
  - Caregiver: priya@anvay.demo  / AnvayDemo123!
"""

import json
from sqlalchemy.orm import Session

from app.database import Base, SessionLocal, engine
from app.models import CaregiverPermission, DrugSaltCatalog, PatientProfile, User
from app.security import hash_password

# Tuple format:
# (brand_name, generic_salt, drug_class, therapeutic_area, is_chronic_common, allergy_group)
DRUG_CATALOG_SEED = [
    # --- DIABETES (Oral & Insulin) ---
    ("Glycomet 500", "Metformin", "Biguanide", "Diabetes", True, None),
    ("Glycomet GP 1", "Glimepiride + Metformin", "Sulfonylurea + Biguanide", "Diabetes", True, "sulfa"),
    ("Glycomet GP 2", "Glimepiride + Metformin", "Sulfonylurea + Biguanide", "Diabetes", True, "sulfa"),
    ("Cetapin XR 500", "Metformin", "Biguanide", "Diabetes", True, None),
    ("Cetapin XR 1000", "Metformin", "Biguanide", "Diabetes", True, None),
    ("Obimet 500", "Metformin", "Biguanide", "Diabetes", True, None),
    ("Gluconorm G1", "Glimepiride + Metformin", "Sulfonylurea + Biguanide", "Diabetes", True, "sulfa"),
    ("Gluconorm G2", "Glimepiride + Metformin", "Sulfonylurea + Biguanide", "Diabetes", True, "sulfa"),
    ("Amaryl 1", "Glimepiride", "Sulfonylurea", "Diabetes", True, "sulfa"),
    ("Amaryl 2", "Glimepiride", "Sulfonylurea", "Diabetes", True, "sulfa"),
    ("Glimestar 1", "Glimepiride", "Sulfonylurea", "Diabetes", True, "sulfa"),
    ("Januvia 100", "Sitagliptin", "DPP-4 Inhibitor", "Diabetes", True, None),
    ("Janumet 50/500", "Sitagliptin + Metformin", "DPP-4 Inhibitor + Biguanide", "Diabetes", True, None),
    ("Istavel 100", "Sitagliptin", "DPP-4 Inhibitor", "Diabetes", True, None),
    ("Galvus 50", "Vildagliptin", "DPP-4 Inhibitor", "Diabetes", True, None),
    ("Galvus Met 50/500", "Vildagliptin + Metformin", "DPP-4 Inhibitor + Biguanide", "Diabetes", True, None),
    ("Trajenta 5", "Linagliptin", "DPP-4 Inhibitor", "Diabetes", True, None),
    ("Jardiance 10", "Empagliflozin", "SGLT2 Inhibitor", "Diabetes", True, None),
    ("Jardiance 25", "Empagliflozin", "SGLT2 Inhibitor", "Diabetes", True, None),
    ("Forxiga 10", "Dapagliflozin", "SGLT2 Inhibitor", "Diabetes", True, None),
    ("Dapaflo 10", "Dapagliflozin", "SGLT2 Inhibitor", "Diabetes", True, None),
    ("Oxra 10", "Dapagliflozin", "SGLT2 Inhibitor", "Diabetes", True, None),
    ("Pioglit 15", "Pioglitazone", "Thiazolidinedione", "Diabetes", True, None),
    ("Voglibose 0.2", "Voglibose", "Alpha-Glucosidase Inhibitor", "Diabetes", True, None),
    ("Diamicron XR 60", "Gliclazide", "Sulfonylurea", "Diabetes", True, "sulfa"),
    ("Lantus", "Insulin Glargine", "Long-Acting Insulin", "Diabetes", True, None),
    ("Human Mixtard", "Insulin Human", "Premixed Insulin", "Diabetes", True, None),
    ("Metformin", "Metformin", "Biguanide", "Diabetes", True, None),
    ("Glimepiride", "Glimepiride", "Sulfonylurea", "Diabetes", True, "sulfa"),

    # --- CHOLESTEROL / STATINS ---
    ("Atorva 10", "Atorvastatin", "Statin", "Cardiac / Lipids", True, None),
    ("Atorva 20", "Atorvastatin", "Statin", "Cardiac / Lipids", True, None),
    ("Lipitor 10", "Atorvastatin", "Statin", "Cardiac / Lipids", True, None),
    ("Storvas 10", "Atorvastatin", "Statin", "Cardiac / Lipids", True, None),
    ("Tonact 10", "Atorvastatin", "Statin", "Cardiac / Lipids", True, None),
    ("Rosuvas 10", "Rosuvastatin", "Statin", "Cardiac / Lipids", True, None),
    ("Rosuvas 20", "Rosuvastatin", "Statin", "Cardiac / Lipids", True, None),
    ("Rozavel 10", "Rosuvastatin", "Statin", "Cardiac / Lipids", True, None),
    ("Crestor 10", "Rosuvastatin", "Statin", "Cardiac / Lipids", True, None),
    ("Rosulip 10", "Rosuvastatin", "Statin", "Cardiac / Lipids", True, None),
    ("Ezedoc 10", "Ezetimibe", "Cholesterol Absorption Inhibitor", "Cardiac / Lipids", True, None),
    ("Atorvastatin", "Atorvastatin", "Statin", "Cardiac / Lipids", True, None),
    ("Rosuvastatin", "Rosuvastatin", "Statin", "Cardiac / Lipids", True, None),

    # --- BLOOD PRESSURE / CARDIAC ---
    ("Telma 40", "Telmisartan", "ARB", "Blood Pressure", True, None),
    ("Telma 20", "Telmisartan", "ARB", "Blood Pressure", True, None),
    ("Telma AM", "Telmisartan + Amlodipine", "ARB + Calcium Channel Blocker", "Blood Pressure", True, None),
    ("Telma H", "Telmisartan + Hydrochlorothiazide", "ARB + Thiazide Diuretic", "Blood Pressure", True, "sulfa"),
    ("Telmikind 40", "Telmisartan", "ARB", "Blood Pressure", True, None),
    ("Tazloc 40", "Telmisartan", "ARB", "Blood Pressure", True, None),
    ("Losar 50", "Losartan", "ARB", "Blood Pressure", True, None),
    ("Olmesar 20", "Olmesartan", "ARB", "Blood Pressure", True, None),
    ("Amlong 5", "Amlodipine", "Calcium Channel Blocker", "Blood Pressure", True, None),
    ("Amlokind 5", "Amlodipine", "Calcium Channel Blocker", "Blood Pressure", True, None),
    ("Stamlo 5", "Amlodipine", "Calcium Channel Blocker", "Blood Pressure", True, None),
    ("Cilacar 10", "Cilnidipine", "Calcium Channel Blocker", "Blood Pressure", True, None),
    ("Concor 5", "Bisoprolol", "Beta Blocker", "Cardiac / BP", True, None),
    ("Metolar XR 25", "Metoprolol", "Beta Blocker", "Cardiac / BP", True, None),
    ("Metolar XR 50", "Metoprolol", "Beta Blocker", "Cardiac / BP", True, None),
    ("Betaloc 25", "Metoprolol", "Beta Blocker", "Cardiac / BP", True, None),
    ("Aten 50", "Atenolol", "Beta Blocker", "Cardiac / BP", True, None),
    ("Carvedilol 3.125", "Carvedilol", "Beta Blocker", "Cardiac", True, None),
    ("Ramistar 5", "Ramipril", "ACE Inhibitor", "Blood Pressure", True, None),
    ("Cardace 5", "Ramipril", "ACE Inhibitor", "Blood Pressure", True, None),
    ("Enam 5", "Enalapril", "ACE Inhibitor", "Blood Pressure", True, None),
    ("Lasix 40", "Furosemide", "Loop Diuretic", "Cardiac / Fluid", True, "sulfa"),
    ("Dytor 10", "Torsemide", "Loop Diuretic", "Cardiac / Fluid", True, "sulfa"),
    ("Aldactone 25", "Spironolactone", "Potassium-Sparing Diuretic", "Cardiac", True, None),
    ("Telmisartan", "Telmisartan", "ARB", "Blood Pressure", True, None),
    ("Amlodipine", "Amlodipine", "Calcium Channel Blocker", "Blood Pressure", True, None),
    ("Metoprolol", "Metoprolol", "Beta Blocker", "Cardiac / BP", True, None),

    # --- BLOOD THINNERS / ANTIPLATELETS ---
    ("Ecosprin 75", "Aspirin", "Antiplatelet", "Cardiac", True, "nsaid"),
    ("Ecosprin 150", "Aspirin", "Antiplatelet", "Cardiac", True, "nsaid"),
    ("Disprin", "Aspirin", "Antiplatelet / NSAID", "Pain / Cardiac", False, "nsaid"),
    ("Clopilet 75", "Clopidogrel", "Antiplatelet", "Cardiac", True, None),
    ("Plavix 75", "Clopidogrel", "Antiplatelet", "Cardiac", True, None),
    ("Ecosprin AV 75/10", "Aspirin + Atorvastatin", "Antiplatelet + Statin", "Cardiac", True, "nsaid"),
    ("Brilinta 90", "Ticagrelor", "Antiplatelet", "Cardiac", True, None),
    ("Warf 5", "Warfarin", "Anticoagulant", "Cardiac", True, None),
    ("Acitrom 2", "Acenocoumarol", "Anticoagulant", "Cardiac", True, None),
    ("Eliquis 5", "Apixaban", "NOAC Anticoagulant", "Cardiac", True, None),
    ("Xarelto 10", "Rivaroxaban", "NOAC Anticoagulant", "Cardiac", True, None),

    # --- THYROID ---
    ("Thyronorm 25", "Levothyroxine", "Thyroid Hormone", "Thyroid", True, None),
    ("Thyronorm 50", "Levothyroxine", "Thyroid Hormone", "Thyroid", True, None),
    ("Thyronorm 75", "Levothyroxine", "Thyroid Hormone", "Thyroid", True, None),
    ("Thyronorm 100", "Levothyroxine", "Thyroid Hormone", "Thyroid", True, None),
    ("Eltroxin 50", "Levothyroxine", "Thyroid Hormone", "Thyroid", True, None),
    ("Eltroxin 100", "Levothyroxine", "Thyroid Hormone", "Thyroid", True, None),
    ("Thyrox 50", "Levothyroxine", "Thyroid Hormone", "Thyroid", True, None),
    ("Levothyroxine", "Levothyroxine", "Thyroid Hormone", "Thyroid", True, None),

    # --- GASTRIC / PPI / ANTACIDS ---
    ("Pan 40", "Pantoprazole", "PPI", "Gastric", False, None),
    ("Pan D", "Pantoprazole + Domperidone", "PPI + Prokinetic", "Gastric", False, None),
    ("Pantocid 40", "Pantoprazole", "PPI", "Gastric", False, None),
    ("Pantop 40", "Pantoprazole", "PPI", "Gastric", False, None),
    ("Omez 20", "Omeprazole", "PPI", "Gastric", False, None),
    ("Razo 20", "Rabeprazole", "PPI", "Gastric", False, None),
    ("Rablet 20", "Rabeprazole", "PPI", "Gastric", False, None),
    ("Nexpro 40", "Esomeprazole", "PPI", "Gastric", False, None),
    ("Aciloc 150", "Ranitidine", "H2 Blocker", "Gastric", False, None),

    # --- PAIN / FEVER / NSAIDs ---
    ("Dolo 650", "Paracetamol", "Analgesic / Antipyretic", "Pain / Fever", False, None),
    ("Crocin 500", "Paracetamol", "Analgesic / Antipyretic", "Pain / Fever", False, None),
    ("Calpol 500", "Paracetamol", "Analgesic / Antipyretic", "Pain / Fever", False, None),
    ("Paracetamol", "Paracetamol", "Analgesic / Antipyretic", "Pain / Fever", False, None),
    ("Brufen 400", "Ibuprofen", "NSAID", "Pain / Fever", False, "nsaid"),
    ("Combiflam", "Ibuprofen + Paracetamol", "NSAID + Analgesic", "Pain / Fever", False, "nsaid"),
    ("Voveran 50", "Diclofenac", "NSAID", "Pain", False, "nsaid"),
    ("Zerodol P", "Aceclofenac + Paracetamol", "NSAID + Analgesic", "Pain", False, "nsaid"),
    ("Ultracet", "Tramadol + Paracetamol", "Opioid + Analgesic", "Pain", False, None),

    # --- ANTIBIOTICS (Short-term / High Allergy Relevance!) ---
    ("Augmentin 625", "Amoxicillin + Clavulanic Acid", "Penicillin Antibiotic", "Infection", False, "penicillin"),
    ("Mox 500", "Amoxicillin", "Penicillin Antibiotic", "Infection", False, "penicillin"),
    ("Moxikind CV 625", "Amoxicillin + Clavulanic Acid", "Penicillin Antibiotic", "Infection", False, "penicillin"),
    ("Amoxicillin", "Amoxicillin", "Penicillin Antibiotic", "Infection", False, "penicillin"),
    ("Ampicillin", "Ampicillin", "Penicillin Antibiotic", "Infection", False, "penicillin"),
    ("Azithral 500", "Azithromycin", "Macrolide Antibiotic", "Infection", False, None),
    ("Azee 500", "Azithromycin", "Macrolide Antibiotic", "Infection", False, None),
    ("Cifran 500", "Ciprofloxacin", "Fluoroquinolone Antibiotic", "Infection", False, None),
    ("Ciplox 500", "Ciprofloxacin", "Fluoroquinolone Antibiotic", "Infection", False, None),
    ("Taxim O 200", "Cefixime", "Cephalosporin Antibiotic", "Infection", False, "cephalosporin"),
    ("Septran DS", "Sulfamethoxazole + Trimethoprim", "Sulfonamide Antibiotic", "Infection", False, "sulfa"),

    # --- RESPIRATORY / ALLERGY ---
    ("Montair LC", "Montelukast + Levocetirizine", "Leukotriene + Antihistamine", "Allergy / Asthma", True, None),
    ("Allegra 120", "Fexofenadine", "Antihistamine", "Allergy", False, None),
    ("Cetzine 10", "Cetirizine", "Antihistamine", "Allergy", False, None),
    ("Asthalin", "Salbutamol", "Short-Acting Beta Agonist", "Respiratory", True, None),
    ("Budecort", "Budesonide", "Inhaled Corticosteroid", "Respiratory", True, None),

    # --- VITAMINS / SUPPLEMENTS ---
    ("Shelcal 500", "Calcium + Vitamin D3", "Mineral Supplement", "Supplement", True, None),
    ("Neurobion Forte", "Vitamin B Complex", "Vitamin Supplement", "Supplement", True, None),
    ("Becosules", "Vitamin B Complex + Vitamin C", "Vitamin Supplement", "Supplement", False, None),
    ("Limcee 500", "Vitamin C", "Vitamin Supplement", "Supplement", False, None),
    ("Uprise D3", "Cholecalciferol (Vitamin D3)", "Vitamin Supplement", "Supplement", False, None),
    ("Folvite 5", "Folic Acid", "Vitamin Supplement", "Supplement", True, None),
]


def seed_drug_catalog(db: Session) -> int:
    inserted = 0
    for brand, salt, drug_class, area, is_chronic, allergy_grp in DRUG_CATALOG_SEED:
        norm = brand.strip().lower()
        exists = db.query(DrugSaltCatalog).filter(DrugSaltCatalog.brand_normalized == norm).first()
        if not exists:
            db.add(
                DrugSaltCatalog(
                    brand_name=brand,
                    brand_normalized=norm,
                    generic_salt=salt,
                    drug_class=drug_class,
                    therapeutic_area=area,
                    is_chronic_common=is_chronic,
                    allergy_group=allergy_grp,
                )
            )
            inserted += 1
    db.commit()
    return inserted


def seed_demo_users(db: Session) -> None:
    # 1. Demo Patient: Ramesh Sharma
    ramesh = db.query(User).filter(User.email == "ramesh@anvay.demo").first()
    if not ramesh:
        ramesh = User(
            name="Ramesh Sharma",
            email="ramesh@anvay.demo",
            password_hash=hash_password("AnvayDemo123!"),
            role="patient",
            preferred_lang="en",
        )
        db.add(ramesh)
        db.commit()
        db.refresh(ramesh)

    profile = db.query(PatientProfile).filter(PatientProfile.patient_id == ramesh.id).first()
    if not profile:
        db.add(
            PatientProfile(
                patient_id=ramesh.id,
                age=62,
                chronic_conditions_json=json.dumps(["Type 2 Diabetes", "Hypertension"]),
                allergies_json=json.dumps(["Penicillin"]),
                emergency_contact_name="Priya Sharma (Daughter)",
                emergency_contact_phone="+91-98000-00001",
            )
        )
        db.commit()

    # 2. Demo Caregiver: Priya Sharma
    priya = db.query(User).filter(User.email == "priya@anvay.demo").first()
    if not priya:
        priya = User(
            name="Priya Sharma",
            email="priya@anvay.demo",
            password_hash=hash_password("AnvayDemo123!"),
            role="caregiver",
            preferred_lang="en",
        )
        db.add(priya)
        db.commit()
        db.refresh(priya)

    # 3. Default RBAC permissions: Private docs stay LOCKED (False) by default!
    perm = (
        db.query(CaregiverPermission)
        .filter(
            CaregiverPermission.patient_id == ramesh.id,
            CaregiverPermission.caregiver_id == priya.id,
        )
        .first()
    )
    if not perm:
        db.add(
            CaregiverPermission(
                patient_id=ramesh.id,
                caregiver_id=priya.id,
                can_view_meds=True,
                can_view_labs=True,
                can_view_conflicts=True,
                can_view_private_docs=False,
                can_upload_verify=True,
            )
        )
        db.commit()


def run_seed(db: Session) -> dict:
    added_drugs = seed_drug_catalog(db)
    seed_demo_users(db)
    total_drugs = db.query(DrugSaltCatalog).count()
    return {"added_drugs": added_drugs, "total_drugs": total_drugs}


if __name__ == "__main__":
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as session:
        result = run_seed(session)
        print(f"Seed complete: {result}")
