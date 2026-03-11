"""
Modèles SQLAlchemy pour le Système de Gestion Académique.
Définit toutes les tables et leurs relations.
"""

from sqlalchemy import (
    create_engine, Column, Integer, String, Float,
    Date, DateTime, ForeignKey, Text, Boolean, UniqueConstraint
)
from sqlalchemy.orm import DeclarativeBase, relationship, sessionmaker
from sqlalchemy.sql import func
from datetime import datetime
import os


class Base(DeclarativeBase):
    pass


class User(Base):
    """Utilisateurs de l'application (administrateurs, enseignants)."""
    __tablename__ = "users"

    id = Column(Integer, primary_key=True)
    username = Column(String(50), unique=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    full_name = Column(String(100), nullable=False)
    role = Column(String(20), nullable=False, default="teacher")  # admin, teacher
    email = Column(String(100), unique=True)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    last_login = Column(DateTime, nullable=True)


class Student(Base):
    """Table des étudiants."""
    __tablename__ = "students"

    id = Column(Integer, primary_key=True, autoincrement=True)
    matricule = Column(String(20), unique=True, nullable=False)
    nom = Column(String(100), nullable=False)
    prenom = Column(String(100), nullable=False)
    email = Column(String(150), unique=True)
    date_naissance = Column(Date)
    telephone = Column(String(20))
    adresse = Column(Text)
    classe = Column(String(50))
    annee_entree = Column(Integer)
    photo_url = Column(String(255))
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    attendances = relationship("Attendance", back_populates="student", cascade="all, delete-orphan")
    grades = relationship("Grade", back_populates="student", cascade="all, delete-orphan")


class Course(Base):
    """Table des cours / matières."""
    __tablename__ = "courses"

    id = Column(Integer, primary_key=True, autoincrement=True)
    code = Column(String(20), unique=True, nullable=False)
    libelle = Column(String(200), nullable=False)
    volume_horaire = Column(Float, nullable=False, default=0)
    enseignant = Column(String(150))
    description = Column(Text)
    coefficient = Column(Float, default=1.0)
    semestre = Column(String(20))
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    sessions = relationship("Session", back_populates="course", cascade="all, delete-orphan")
    grades = relationship("Grade", back_populates="course", cascade="all, delete-orphan")


class Session(Base):
    """Table des séances de cours."""
    __tablename__ = "sessions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    course_id = Column(Integer, ForeignKey("courses.id"), nullable=False)
    date = Column(Date, nullable=False)
    duree = Column(Float, nullable=False, default=1.0)
    theme = Column(Text)
    salle = Column(String(50))
    observations = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)

    course = relationship("Course", back_populates="sessions")
    attendances = relationship("Attendance", back_populates="session", cascade="all, delete-orphan")


class Attendance(Base):
    """Table de liaison Session-Étudiant pour les présences."""
    __tablename__ = "attendance"
    __table_args__ = (UniqueConstraint("session_id", "student_id"),)

    id = Column(Integer, primary_key=True, autoincrement=True)
    session_id = Column(Integer, ForeignKey("sessions.id"), nullable=False)
    student_id = Column(Integer, ForeignKey("students.id"), nullable=False)
    statut = Column(String(20), default="absent")  # present, absent, excuse
    motif = Column(String(255))

    session = relationship("Session", back_populates="attendances")
    student = relationship("Student", back_populates="attendances")


class Grade(Base):
    """Table des notes par étudiant et par cours."""
    __tablename__ = "grades"
    __table_args__ = (UniqueConstraint("student_id", "course_id", "type_evaluation"),)

    id = Column(Integer, primary_key=True, autoincrement=True)
    student_id = Column(Integer, ForeignKey("students.id"), nullable=False)
    course_id = Column(Integer, ForeignKey("courses.id"), nullable=False)
    note = Column(Float)
    coefficient = Column(Float, default=1.0)
    type_evaluation = Column(String(50), default="examen")  # devoir, examen, rattrapage
    date_evaluation = Column(Date)
    commentaire = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)

    student = relationship("Student", back_populates="grades")
    course = relationship("Course", back_populates="grades")


class Announcement(Base):
    """Table des annonces / notifications."""
    __tablename__ = "announcements"

    id = Column(Integer, primary_key=True, autoincrement=True)
    titre = Column(String(200), nullable=False)
    contenu = Column(Text)
    type = Column(String(30), default="info")  # info, warning, success
    author_id = Column(Integer, ForeignKey("users.id"))
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)



class Classe(Base):
    """Table des classes / promotions."""
    __tablename__ = "classes"

    id = Column(Integer, primary_key=True, autoincrement=True)
    nom = Column(String(50), unique=True, nullable=False)
    niveau = Column(String(30))  # Licence, Master, etc.
    annee_scolaire = Column(String(20))
    description = Column(Text)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)


# Initialisation de la base de données
def get_engine(db_url=None):
    # Cherche d'abord la variable d'environnement (production)
    # Sinon utilise SQLite local (développement)
    db_url = os.environ.get("DATABASE_URL")
    if db_url:
        print(f"Utilisation de la base de données : {db_url}")
        # Neon envoie parfois "postgres://" mais SQLAlchemy veut "postgresql://"
        if db_url.startswith("postgres://"):
            db_url = db_url.replace("postgres://", "postgresql://", 1)
        
        return create_engine(
            db_url,
            pool_pre_ping=True,        # vérifie la connexion avant chaque requête
            pool_size=5,               # max 5 connexions simultanées
            max_overflow=2,
            connect_args={"sslmode": "require"},  # obligatoire pour Neon
        )
    elif db_url is None:
        db_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "sga.db")
        db_url = f"sqlite:///{db_path}"
        return create_engine(db_url, echo=False)


def init_db(engine=None):
    """Crée toutes les tables si elles n'existent pas."""
    if engine is None:
        engine = get_engine()
    Base.metadata.create_all(engine)
    return engine


def get_session(engine=None):
    if engine is None:
        engine = get_engine()
    SessionLocal = sessionmaker(bind=engine)
    return SessionLocal()
