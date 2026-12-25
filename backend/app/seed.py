"""
seed.py — Populates the initial `drug_salt_catalog` and demo accounts.

Safe to run multiple times (idempotent): it checks if records already exist
before inserting so it never duplicates data.

Demo Accounts (for quick testing & Microsoft interview demos):
  - Patient:   ramesh@anvay.demo / AnvayDemo123!
  - Caregiver: priya@anvay.demo  / AnvayDemo123!
"""

import json
import sys
from datetime import date
from sqlalchemy.orm import Session

from app.database import Base, SessionLocal, engine
from app.models import (
    ActiveMedication,
    CaregiverPermission,
    Document,
    DrugSaltCatalog,
    ExtractedItem,
    PatientProfile,
    SymptomLog,
    User,
)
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


def seed_demo_journey(db: Session) -> dict:
    """
    Populates a realistic longitudinal demo journey for Ramesh Sharma (idempotent).
    Kept separate from `run_seed()` so automated unit tests always start clean!

    Includes:
      - Jan Rx (Glycomet 500, Atorva 10, Telma 40 + Repeat KFT follow-up)
      - Mar Rx (Cetapin XR 500 -> Duplicate Metformin! + Rosuvas 10 -> Statin overlap!)
      - 1 blurry pending item (Ecosprin 75, 64% confidence) in the Verification Queue
      - Jan & Apr Lab Reports (HbA1c 8.2% -> 7.4%, FBS 152 -> 138 mg/dL)
      - 1 Private verbal note (hidden from Caregiver Priya by default!)
      - 1 logged symptom
    """
    from app.services.conflict_engine import evaluate_medication_conflicts
    from app.services.salt_normalizer import normalize_drug_name
    from app.services.shorthand_parser import parse_frequency_shorthand

    seed_demo_users(db)
    seed_drug_catalog(db)

    ramesh = db.query(User).filter(User.email == "ramesh@anvay.demo").first()
    if not ramesh:
        return {"skipped": True}

    # Skip if demo documents already seeded
    if db.query(Document).filter(Document.patient_id == ramesh.id).count() > 0:
        return {"seeded": False, "reason": "demo journey already exists"}

    def _add_med(doc: Document, brand: str, dose: str, freq: str, quote: str, chronic: bool = True):
        item = ExtractedItem(
            document_id=doc.id,
            item_type="medication",
            structured_json=json.dumps({
                "brand_name": brand,
                "dosage": dose,
                "frequency_raw": freq,
                "is_chronic": chronic,
            }),
            source_quote=quote,
            confidence=0.95,
            verification_status="confirmed",
            verified_by=ramesh.id,
        )
        db.add(item)
        db.commit()
        db.refresh(item)

        norm = normalize_drug_name(db, brand)
        sched = parse_frequency_shorthand(freq)
        med = ActiveMedication(
            patient_id=ramesh.id,
            source_item_id=item.id,
            source_document_id=doc.id,
            brand_name=brand,
            generic_salt=norm.generic_salt,
            drug_class=norm.drug_class,
            dosage=dose,
            frequency_raw=freq,
            schedule_buckets_json=json.dumps(sched.schedule_buckets),
            plain_instructions=sched.plain_instructions,
            is_chronic=chronic,
            is_active=True,
            is_unknown_salt=norm.is_unknown_salt,
            start_date=doc.doc_date,
        )
        db.add(med)
        db.commit()
        db.refresh(med)
        evaluate_medication_conflicts(db, med)

    # Doc 1: January Heart Clinic Prescription
    doc_jan = Document(
        patient_id=ramesh.id, uploaded_by=ramesh.id, title="January Heart Clinic Rx",
        doc_type="prescription", doc_date=date(2026, 1, 10), source_name="City Heart Clinic",
        status="verified", is_private=False,
    )
    db.add(doc_jan); db.commit(); db.refresh(doc_jan)
    _add_med(doc_jan, "Glycomet 500", "500mg", "1-0-1 AC", "Tab. Glycomet 500mg — 1-0-1 before food")
    _add_med(doc_jan, "Atorva 10", "10mg", "0-0-1 HS", "Tab. Atorva 10mg — 0-0-1 at bedtime")
    _add_med(doc_jan, "Telma 40", "40mg", "1-0-0 PC", "Tab. Telma 40mg — 1-0-0 morning after breakfast")
    db.add(ExtractedItem(
        document_id=doc_jan.id, item_type="follow_up",
        structured_json=json.dumps({"task": "Repeat Kidney Function Test (KFT)", "due_hint": "after 10 days"}),
        source_quote="Adv: Repeat KFT after 10 days", confidence=0.92,
        verification_status="confirmed", verified_by=ramesh.id,
    ))
    db.commit()

    # Doc 2: March Specialty Hospital Prescription (introduces REAL conflicts + 1 blurry pending item!)
    doc_mar = Document(
        patient_id=ramesh.id, uploaded_by=ramesh.id, title="March Specialty Hospital Rx",
        doc_type="prescription", doc_date=date(2026, 3, 15), source_name="Metro Specialty Hospital",
        status="processed", is_private=False,
    )
    db.add(doc_mar); db.commit(); db.refresh(doc_mar)
    _add_med(doc_mar, "Cetapin XR 500", "500mg", "1-0-1 PC", "Tab. Cetapin XR 500 — 1-0-1 after meals")
    _add_med(doc_mar, "Rosuvas 10", "10mg", "0-0-1 HS", "Tab. Rosuvas 10 — 0-0-1 bedtime")
    # Blurry pending item waiting for human confirmation!
    db.add(ExtractedItem(
        document_id=doc_mar.id, item_type="medication",
        structured_json=json.dumps({
            "brand_name": "Ecosprin 75",
            "dosage": "75mg",
            "frequency_raw": "0-1-0 PC",
            "is_chronic": True,
        }),
        source_quote="Tab Ecospr?n 7?mg OD after lunch (handwriting unclear)",
        confidence=0.64,
        verification_status="pending",
    ))
    db.commit()

    # Doc 3: January Lab Report (Thyrocare)
    lab_jan = Document(
        patient_id=ramesh.id, uploaded_by=ramesh.id, title="January Blood Panel",
        doc_type="lab_report", doc_date=date(2026, 1, 12), source_name="Thyrocare",
        status="verified", is_private=False,
    )
    db.add(lab_jan); db.commit(); db.refresh(lab_jan)
    db.add_all([
        ExtractedItem(
            document_id=lab_jan.id, item_type="lab_result",
            structured_json=json.dumps({"test_name": "Glycosylated Hemoglobin", "value": "8.2", "unit": "%", "reference_range": "< 5.7%"}),
            source_quote="Glycosylated Hemoglobin (HbA1c): 8.2 %", confidence=0.98,
            verification_status="confirmed", verified_by=ramesh.id,
        ),
        ExtractedItem(
            document_id=lab_jan.id, item_type="lab_result",
            structured_json=json.dumps({"test_name": "FBS", "value": "152", "unit": "mg/dL", "reference_range": "70-100"}),
            source_quote="Fasting Blood Sugar (FBS): 152 mg/dL", confidence=0.97,
            verification_status="confirmed", verified_by=ramesh.id,
        ),
    ])
    db.commit()

    # Doc 4: April Lab Report (Dr. Lal PathLabs — different alias & layout!)
    lab_apr = Document(
        patient_id=ramesh.id, uploaded_by=ramesh.id, title="April Blood Panel",
        doc_type="lab_report", doc_date=date(2026, 4, 12), source_name="Dr. Lal PathLabs",
        status="verified", is_private=False,
    )
    db.add(lab_apr); db.commit(); db.refresh(lab_apr)
    db.add_all([
        ExtractedItem(
            document_id=lab_apr.id, item_type="lab_result",
            structured_json=json.dumps({"test_name": "HbA1c", "value": "7.4", "unit": "%", "reference_range": "< 5.7%"}),
            source_quote="HbA1c: 7.4 %", confidence=0.99,
            verification_status="confirmed", verified_by=ramesh.id,
        ),
        ExtractedItem(
            document_id=lab_apr.id, item_type="lab_result",
            structured_json=json.dumps({"test_name": "Fasting Blood Sugar", "value": "138", "unit": "mg/dL", "reference_range": "70-100"}),
            source_quote="Fasting Glucose: 138 mg/dL", confidence=0.98,
            verification_status="confirmed", verified_by=ramesh.id,
        ),
    ])
    db.commit()

    # Doc 5: Private Verbal Note (demonstrates RBAC hiding from Caregiver Priya!)
    priv_note = Document(
        patient_id=ramesh.id, uploaded_by=ramesh.id, title="Personal Counseling Follow-Up",
        doc_type="verbal_note", doc_date=date(2026, 4, 18), source_name="Private Consultation",
        raw_text="Sleep hygiene follow-up in 3 weeks.", status="verified", is_private=True,
    )
    db.add(priv_note); db.commit(); db.refresh(priv_note)

    # 1 Normal symptom log
    db.add(SymptomLog(
        patient_id=ramesh.id,
        symptom_text="Mild tiredness after evening walk",
        is_red_flag=False,
        caregiver_alert_sent=False,
    ))
    db.commit()

    return {"seeded": True, "documents": 5}


if __name__ == "__main__":
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as session:
        result = run_seed(session)
        print(f"Seed complete: {result}")
        if "--demo-journey" in sys.argv:
            journey = seed_demo_journey(session)
            print(f"Demo journey: {journey}")
