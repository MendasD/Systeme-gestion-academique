# SGA — Système de Gestion Académique

Application web de gestion scolaire développée avec Python, Dash Plotly et SQLite.

## Fonctionnalités

- **Authentification** : système de login sécurisé avec gestion des rôles (admin / enseignant)
- **Tableau de bord** : KPIs, graphiques de présence et de notes, progression des cours
- **Gestion des étudiants** : CRUD complet, fiche individuelle, bulletin PDF
- **Gestion des cours** : CRUD, suivi du volume horaire par barre de progression
- **Séances (cahier de texte)** : enregistrement, appel numérique, historique
- **Notes** : saisie manuelle, import/export Excel, tableau récapitulatif
- **Analyses** : distribution des notes, moyennes par cours et par classe, classement
- **Administration** : gestion des comptes utilisateurs

## Installation

### 1. Cloner et créer l'environnement

```bash
cd sga
python -m venv venv
source venv/bin/activate        # Linux / macOS
# venv\Scripts\activate         # Windows
```

### 2. Installer les dépendances

```bash
pip install -r requirements.txt
```

### 3. Lancer l'application

```bash
python app.py
```

L'application sera accessible sur **http://localhost:8050**

### Compte par défaut

| Identifiant | Mot de passe | Rôle  |
|-------------|-------------|-------|
| `admin`     | `admin123`  | Admin |

> Changez le mot de passe dès la première connexion.

## Structure du projet

```
sga/
├── app.py                    # Point d'entrée principal
├── requirements.txt
├── assets/
│   ├── css/main.css          # Styles globaux (thème clair/sombre)
│   └── js/app.js             # Scripts client (thème, sidebar mobile)
├── models/
│   └── database.py           # Modèles SQLAlchemy
├── migrations/
│   ├── generate_seed.py      # Génère données initiales sénégalaises
│   └── migrate.py            # Importe Excel → SQL
├── pages/
│   ├── login.py              # Page de connexion
│   ├── dashboard.py          # Tableau de bord
│   ├── students.py           # Gestion étudiants
│   ├── courses.py            # Gestion cours
│   ├── sessions.py           # Séances & présences
│   ├── grades.py             # Notes & évaluations
│   ├── analytics.py          # Analyses statistiques
│   └── settings.py           # Paramètres & utilisateurs
├── components/
│   └── layout.py             # Sidebar, topbar, composants UI
├── utils/
│   ├── auth.py               # Authentification & sessions
│   └── helpers.py            # Fonctions utilitaires (PDF, Excel…)
└── data/
    ├── sga.db                # Base SQLite (auto-générée)
    └── donnees_initiales.xlsx # Données de test sénégalaises
```

## Variables d'environnement

Créez un fichier `.env` à la racine :

```env
SECRET_KEY=votre-clé-secrète-très-longue
DATABASE_URL=sqlite:///data/sga.db
# Pour PostgreSQL :
# DATABASE_URL=postgresql://user:password@localhost/sga
```

## Déploiement (Render / Railway)

### Render

1. Créer un **Web Service** → connecter le dépôt Git
2. Build command : `pip install -r requirements.txt`
3. Start command : `gunicorn app:server`
4. Variables d'environnement : `SECRET_KEY`

### Railway

1. `railway init` puis `railway up`
2. Ajouter `Procfile` : `web: gunicorn app:server`

## Développement

```bash
# Mode debug avec rechargement automatique
python app.py

# Regénérer les données de test
python migrations/generate_seed.py

# Relancer la migration
python migrations/migrate.py
```
