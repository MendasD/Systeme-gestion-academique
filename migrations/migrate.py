"""
Script de migration : importe les données du fichier Excel initial
vers la base de données SQL.
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pandas as pd
from datetime import datetime, date
from werkzeug.security import generate_password_hash
from models import init_db, get_session, Student, Course, User
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from generate_seed import generate_excel


EXCEL_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "donnees_initiales.xlsx")


def parse_date(val):
    if not val or pd.isna(val):
        return None
    if isinstance(val, (datetime, date)):
        return val if isinstance(val, date) else val.date()
    try:
        return datetime.strptime(str(val), "%d/%m/%Y").date()
    except Exception:
        return None


def migrate_students(session, df):
    count = 0
    for _, row in df.iterrows():
        matricule = str(row.get("Matricule", "")).strip()
        if not matricule:
            continue
        existing = session.query(Student).filter_by(matricule=matricule).first()
        if existing:
            continue
        student = Student(
            matricule=matricule,
            nom=str(row.get("Nom", "")).strip(),
            prenom=str(row.get("Prénom", "")).strip(),
            email=str(row.get("Email", "")).strip() or None,
            date_naissance=parse_date(row.get("Date de naissance")),
            telephone=str(row.get("Téléphone", "")).strip() or None,
            classe=str(row.get("Classe", "")).strip() or None,
        )
        session.add(student)
        count += 1
    session.commit()
    print(f"  {count} étudiants importés.")


def migrate_courses(session, df):
    count = 0
    for _, row in df.iterrows():
        code = str(row.get("Code", "")).strip()
        if not code:
            continue
        existing = session.query(Course).filter_by(code=code).first()
        if existing:
            continue
        course = Course(
            code=code,
            libelle=str(row.get("Libellé", "")).strip(),
            volume_horaire=float(row.get("Volume horaire (h)", 0) or 0),
            enseignant=str(row.get("Enseignant", "")).strip() or None,
            coefficient=float(row.get("Coefficient", 1.0) or 1.0),
            semestre=str(row.get("Semestre", "")).strip() or None,
        )
        session.add(course)
        count += 1
    session.commit()
    print(f"  {count} cours importés.")


def create_default_users(session):
    """Crée les comptes par défaut si aucun utilisateur n'existe."""
    if session.query(User).count() > 0:
        return

    defaults = [
        {
            "username": "admin",
            "password_hash": generate_password_hash("admin123"),
            "full_name": "Administrateur SGA",
            "role": "admin",
            "email": "admin@esp.sn",
        },
        {
            "username": "directeur",
            "password_hash": generate_password_hash("dir2024"),
            "full_name": "Directeur des Études",
            "role": "admin",
            "email": "direction@esp.sn",
        },
    ]
    for u in defaults:
        session.add(User(**u))
    session.commit()
    print("  Comptes par défaut créés (admin / admin123).")


def run_migration():
    print("Initialisation de la base de données...")
    engine = init_db()
    session = get_session(engine)

    print("Création des utilisateurs par défaut...")
    create_default_users(session)

    if not os.path.exists(EXCEL_PATH):
        print("Fichier Excel introuvable, génération des données de test...")
        os.makedirs(os.path.dirname(EXCEL_PATH), exist_ok=True)
        generate_excel(EXCEL_PATH)

    print(f"Lecture du fichier : {EXCEL_PATH}")
    try:
        xl = pd.ExcelFile(EXCEL_PATH)
    except Exception as e:
        print(f"Erreur à la lecture du fichier Excel : {e}")
        session.close()
        return

    if "Étudiants" in xl.sheet_names:
        print("Migration des étudiants...")
        migrate_students(session, xl.parse("Étudiants"))

    if "Cours" in xl.sheet_names:
        print("Migration des cours...")
        migrate_courses(session, xl.parse("Cours"))

    session.close()
    print("Migration terminée avec succès.")


if __name__ == "__main__":
    run_migration()
