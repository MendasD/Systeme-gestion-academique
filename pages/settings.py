"""
Page Paramètres : onglets Compte, Utilisateurs (admin), Classes (admin).
- Tout utilisateur peut changer son propre mot de passe.
- Les admins peuvent gérer les comptes et les classes.
"""

from dash import html, dcc, Input, Output, State, no_update, ctx, ALL
from werkzeug.security import generate_password_hash

from components import (
    main_layout, page_header, svg_icon, badge,
    empty_state, confirm_modal
)
from models import get_session as get_db, User, Student, Classe
from utils.auth import change_password, create_user, get_current_user


# ─────────────────────────────────────────────
# Données
# ─────────────────────────────────────────────

def get_users_list():
    db = get_db()
    try:
        return [
            {
                "id": u.id, "username": u.username,
                "full_name": u.full_name, "role": u.role,
                "email": u.email or "", "is_active": u.is_active,
                "last_login": u.last_login.strftime("%d/%m/%Y %H:%M")
                if u.last_login else "Jamais",
            }
            for u in db.query(User).order_by(User.full_name).all()
        ]
    finally:
        db.close()


def get_classes_list():
    db = get_db()
    try:
        classes = db.query(Classe).filter_by(is_active=True).order_by(Classe.nom).all()
        return [
            {
                "id": c.id, "nom": c.nom,
                "niveau": c.niveau or "—",
                "annee_scolaire": c.annee_scolaire or "—",
                "description": c.description or "",
                "nb_students": db.query(Student).filter_by(
                    classe=c.nom, is_active=True).count(),
            }
            for c in classes
        ]
    finally:
        db.close()


# ─────────────────────────────────────────────
# Composants
# ─────────────────────────────────────────────

def password_tab(user=None):
    """Onglet « Mon compte » — accessible à tous."""
    user = user or {}
    return html.Div([
        html.Div([
            # Informations du compte
            html.Div([
                html.Div([
                    html.Div([
                        html.Div(
                            "".join([w[0].upper()
                                     for w in user.get("name", "U").split()[:2]]),
                            style={
                                "width": "52px", "height": "52px",
                                "background": "var(--primary)",
                                "borderRadius": "50%", "display": "flex",
                                "alignItems": "center", "justifyContent": "center",
                                "color": "white", "fontWeight": "800",
                                "fontSize": "22px", "flexShrink": 0,
                            }
                        ),
                        html.Div([
                            html.H3(user.get("name", "—"),
                                    style={"fontSize": "15px", "fontWeight": "700",
                                           "marginBottom": "4px"}),
                            html.P(f"@{user.get('username', '—')}",
                                   style={"fontSize": "12px",
                                          "color": "var(--text-secondary)",
                                          "marginBottom": "6px"}),
                            badge("Administrateur" if user.get("role") == "admin"
                                  else "Enseignant",
                                  "primary" if user.get("role") == "admin" else "info"),
                        ]),
                    ], style={"display": "flex", "gap": "14px", "alignItems": "center"}),
                ], className="card-body"),
            ], className="card", style={"marginBottom": "16px"}),

            # Changement de mot de passe
            html.Div([
                html.Div([
                    html.Div([svg_icon("settings", 18),
                              html.Span("Changer mon mot de passe",
                                        style={"marginLeft": "8px"})],
                             className="card-title"),
                ], className="card-header"),
                html.Div([
                    html.Div([
                        html.Label("Mot de passe actuel *", className="form-label"),
                        dcc.Input(id="pw-old", type="password", className="form-control"),
                    ], className="form-group"),
                    html.Div([
                        html.Div([
                            html.Label("Nouveau mot de passe *", className="form-label"),
                            dcc.Input(id="pw-new", type="password", className="form-control"),
                        ], className="form-group"),
                        html.Div([
                            html.Label("Confirmer *", className="form-label"),
                            dcc.Input(id="pw-new2", type="password", className="form-control"),
                        ], className="form-group"),
                    ], className="form-grid"),
                    html.Div(id="pw-msg"),
                    html.Button(
                        [svg_icon("check", 15),
                         html.Span("Mettre à jour", style={"marginLeft": "6px"})],
                        id="pw-save-btn", className="btn btn-primary",
                        style={"width": "100%", "marginTop": "8px",
                               "justifyContent": "center"},
                        n_clicks=0,
                    ),
                ], className="card-body"),
            ], className="card"),
        ], style={"maxWidth": "480px"}),
    ])


def users_tab(current_user_id=None):
    """Onglet « Utilisateurs » — admin seulement."""
    users = get_users_list()
    rows = []
    for u in users:
        is_self = u["id"] == current_user_id
        rows.append(html.Tr([
            html.Td([
                html.Span(u["full_name"],
                          style={"fontWeight": "600", "display": "block",
                                 "fontSize": "13px"}),
                html.Span(u["email"] or "—",
                          style={"fontSize": "11px",
                                 "color": "var(--text-secondary)"}),
            ]),
            html.Td(html.Span(f"@{u['username']}",
                               style={"fontFamily": "var(--font-mono)",
                                      "fontSize": "12px"})),
            html.Td(badge("Admin" if u["role"] == "admin" else "Enseignant",
                          "primary" if u["role"] == "admin" else "info")),
            html.Td(badge("Actif", "success") if u["is_active"]
                    else badge("Inactif", "danger")),
            html.Td(u["last_login"],
                    style={"fontSize": "11px", "color": "var(--text-secondary)"}),
            html.Td(
                html.Div([
                    html.Button(
                        [svg_icon("settings", 13),
                         html.Span("Reset MDP", style={"marginLeft": "4px"})],
                        className="btn btn-outline btn-sm",
                        id={"type": "user-reset-btn", "index": u["id"]},
                        n_clicks=0,
                    ),
                    html.Button(
                        svg_icon("trash", 13),
                        className="btn btn-icon btn-danger btn-sm",
                        id={"type": "user-delete-btn", "index": u["id"]},
                        n_clicks=0, title="Désactiver",
                        disabled=is_self or u["username"] == "admin",
                    ),
                ], style={"display": "flex", "gap": "6px", "justifyContent": "flex-end"}),
                style={"textAlign": "right"},
            ),
        ]))

    table = html.Div(
        html.Table([
            html.Thead(html.Tr([
                html.Th("Utilisateur"), html.Th("Login"),
                html.Th("Rôle"), html.Th("Statut"),
                html.Th("Dernière connexion"),
                html.Th("Actions", style={"textAlign": "right"}),
            ])),
            html.Tbody(rows),
        ], className="sga-table"),
        className="table-wrap",
    ) if rows else empty_state("Aucun utilisateur", icon_name="users")

    return html.Div([
        # Créer un compte
        html.Div([
            html.Div([
                html.Div([svg_icon("plus", 18),
                          html.Span("Créer un compte",
                                     style={"marginLeft": "8px"})],
                         className="card-title"),
            ], className="card-header"),
            html.Div([
                html.Div([
                    html.Label("Nom complet *", className="form-label"),
                    dcc.Input(id="u-fullname", className="form-control",
                              placeholder="Dr. Mamadou Diallo"),
                ], className="form-group"),
                html.Div([
                    html.Div([
                        html.Label("Identifiant *", className="form-label"),
                        dcc.Input(id="u-username", className="form-control",
                                  placeholder="mdiallo"),
                    ], className="form-group"),
                    html.Div([
                        html.Label("Rôle *", className="form-label"),
                        dcc.Dropdown(id="u-role",
                                     options=[
                                         {"label": "Enseignant", "value": "teacher"},
                                         {"label": "Administrateur", "value": "admin"},
                                     ],
                                     value="teacher", clearable=False),
                    ], className="form-group"),
                ], className="form-grid"),
                html.Div([
                    html.Label("Email", className="form-label"),
                    dcc.Input(id="u-email", type="email", className="form-control",
                              placeholder="m.diallo@esp.sn"),
                ], className="form-group"),
                html.Div([
                    html.Div([
                        html.Label("Mot de passe *", className="form-label"),
                        dcc.Input(id="u-password", type="password",
                                  className="form-control"),
                    ], className="form-group"),
                    html.Div([
                        html.Label("Confirmer *", className="form-label"),
                        dcc.Input(id="u-password2", type="password",
                                  className="form-control"),
                    ], className="form-group"),
                ], className="form-grid"),
                html.Div(id="user-create-msg"),
                html.Button(
                    [svg_icon("plus", 15),
                     html.Span("Créer le compte", style={"marginLeft": "6px"})],
                    id="user-create-btn", className="btn btn-primary",
                    style={"width": "100%", "marginTop": "8px",
                           "justifyContent": "center"},
                    n_clicks=0,
                ),
            ], className="card-body"),
        ], className="card", style={"marginBottom": "16px"}),

        # Liste des utilisateurs
        html.Div([
            html.Div([
                html.Div([svg_icon("users", 18),
                          html.Span("Comptes enregistrés",
                                     style={"marginLeft": "8px"})],
                         className="card-title"),
            ], className="card-header"),
            html.Div(id="users-table-container", children=table,
                     style={"padding": "0 0 8px"}),
        ], className="card"),

        # Modal reset MDP
        html.Div(
            html.Div([
                html.Div([
                    html.Span("Réinitialiser le mot de passe",
                              className="modal-title"),
                    html.Button(svg_icon("x"),
                                className="btn btn-icon btn-outline btn-sm",
                                id="reset-modal-close", n_clicks=0),
                ], className="modal-header"),
                html.Div([
                    dcc.Store(id="reset-user-id"),
                    html.P(id="reset-user-label",
                           style={"marginBottom": "12px",
                                  "color": "var(--text-secondary)",
                                  "fontSize": "14px"}),
                    html.Div([
                        html.Label("Nouveau mot de passe *", className="form-label"),
                        dcc.Input(id="reset-pwd", type="password",
                                  className="form-control"),
                    ], className="form-group"),
                    html.Div([
                        html.Label("Confirmer *", className="form-label"),
                        dcc.Input(id="reset-pwd2", type="password",
                                  className="form-control"),
                    ], className="form-group"),
                    html.Div(id="reset-msg"),
                ], className="modal-body"),
                html.Div([
                    html.Button("Annuler", id="reset-modal-cancel",
                                className="btn btn-outline", n_clicks=0),
                    html.Button("Réinitialiser", id="reset-modal-save",
                                className="btn btn-primary", n_clicks=0),
                ], className="modal-footer"),
            ], className="modal-box", style={"maxWidth": "420px"}),
            className="modal-overlay", id="reset-modal",
            style={"display": "none"},
        ),

        html.Div(id="users-action-msg"),
    ])


def classes_tab():
    """Onglet « Classes » — admin seulement."""
    classes = get_classes_list()
    rows = []
    for c in classes:
        rows.append(html.Tr([
            html.Td(html.Span(c["nom"], style={"fontWeight": "600"})),
            html.Td(c["niveau"]),
            html.Td(c["annee_scolaire"]),
            html.Td(html.Span(str(c["nb_students"]),
                               className="badge badge-info")),
            html.Td(
                html.Div([
                    html.Button(svg_icon("trash", 13),
                                className="btn btn-icon btn-danger btn-sm",
                                id={"type": "class-delete-btn", "index": c["id"]},
                                n_clicks=0, title="Supprimer"),
                ], style={"display": "flex", "justifyContent": "flex-end"}),
                style={"textAlign": "right"},
            ),
        ]))

    table = html.Div(
        html.Table([
            html.Thead(html.Tr([
                html.Th("Nom"), html.Th("Niveau"), html.Th("Année scolaire"),
                html.Th("Étudiants"), html.Th("", style={"width": "60px"}),
            ])),
            html.Tbody(rows),
        ], className="sga-table"),
        className="table-wrap",
    ) if rows else empty_state("Aucune classe", icon_name="class")

    niveaux = ["Licence 1", "Licence 2", "Licence 3",
               "Master 1", "Master 2", "Doctorat", "BTS", "DUT"]

    return html.Div([
        html.Div([
            # Formulaire création
            html.Div([
                html.Div([
                    html.Div([svg_icon("plus", 18),
                              html.Span("Nouvelle classe",
                                         style={"marginLeft": "8px"})],
                             className="card-title"),
                ], className="card-header"),
                html.Div([
                    html.Div([
                        html.Div([
                            html.Label("Nom de la classe *", className="form-label"),
                            dcc.Input(id="cl-nom", className="form-control",
                                      placeholder="L2-Info, M1-Génie, BTS-GC..."),
                        ], className="form-group"),
                        html.Div([
                            html.Label("Niveau", className="form-label"),
                            dcc.Dropdown(id="cl-niveau",
                                         options=[{"label": n, "value": n} for n in niveaux],
                                         placeholder="Niveau", clearable=True),
                        ], className="form-group"),
                        html.Div([
                            html.Label("Année scolaire", className="form-label"),
                            dcc.Input(id="cl-annee", className="form-control",
                                      placeholder="2024-2025"),
                        ], className="form-group"),
                    ], className="form-grid"),
                    html.Div(id="class-create-msg"),
                    html.Button(
                        [svg_icon("plus", 15),
                         html.Span("Créer la classe", style={"marginLeft": "6px"})],
                        id="class-create-btn", className="btn btn-primary",
                        style={"width": "100%", "marginTop": "8px",
                               "justifyContent": "center"},
                        n_clicks=0,
                    ),
                ], className="card-body"),
            ], className="card", style={"marginBottom": "16px"}),
        ], style={"flex": "1", "minWidth": "280px"}),

        html.Div([
            html.Div([
                html.Div([
                    html.Div([svg_icon("class", 18),
                              html.Span("Classes existantes",
                                         style={"marginLeft": "8px"})],
                             className="card-title"),
                ], className="card-header"),
                html.Div(id="classes-table-container", children=table,
                         style={"padding": "0 0 8px"}),
            ], className="card"),

            dcc.Store(id="class-to-delete"),
            confirm_modal(
                modal_id="class-confirm-delete",
                confirm_id="class-delete-confirm-ok",
                cancel_id="class-delete-confirm-cancel",
            ),
            html.Div(id="class-action-msg"),
        ], style={"flex": "2", "minWidth": "300px"}),
    ], style={"display": "flex", "gap": "16px", "flexWrap": "wrap"})


# ─────────────────────────────────────────────
# Layout principal
# ─────────────────────────────────────────────

def layout(user=None):
    user = user or {}
    is_admin = user.get("role") == "admin"
    current_user_id = user.get("id")

    tabs = [{"label": "Mon compte", "value": "account"}]
    if is_admin:
        tabs += [
            {"label": "Utilisateurs", "value": "users"},
            {"label": "Classes", "value": "classes"},
        ]

    content = html.Div([
        page_header("Paramètres", "Configuration du système"),

        # Onglets
        html.Div([
            *[html.Button(
                t["label"],
                id={"type": "settings-tab-btn", "index": t["value"]},
                className="tab-btn",
                n_clicks=0,
            ) for t in tabs],
        ], className="tab-bar", id="settings-tab-bar",
           style={"marginBottom": "20px"}),

        html.Div(id="settings-tab-content",
                 children=password_tab(user=user)),
        dcc.Store(id="settings-active-tab", data="account"),
    ])

    return main_layout(content=content, breadcrumbs=[("Paramètres",)],
                       active_page="settings", user=user)


# ─────────────────────────────────────────────
# Callbacks
# ─────────────────────────────────────────────

def register_callbacks(app):

    # Navigation onglets
    @app.callback(
        Output("settings-tab-content", "children"),
        Output("settings-active-tab", "data"),
        Input({"type": "settings-tab-btn", "index": ALL}, "n_clicks"),
        State("settings-active-tab", "data"),
        prevent_initial_call=True,
    )
    def switch_tab(n_clicks_list, current):
        from utils.auth import get_current_user
        user = get_current_user()
        t = ctx.triggered_id
        if not t or "index" not in t:
            return no_update, no_update
        tab = t["index"]
        if tab == "account":
            return password_tab(user=user), "account"
        elif tab == "users":
            uid = user.get("id") if user else None
            return users_tab(current_user_id=uid), "users"
        elif tab == "classes":
            return classes_tab(), "classes"
        return no_update, no_update

    # Changer son propre MDP
    @app.callback(
        Output("pw-msg", "children"),
        Input("pw-save-btn", "n_clicks"),
        State("pw-old", "value"),
        State("pw-new", "value"),
        State("pw-new2", "value"),
        prevent_initial_call=True,
    )
    def change_pw(n, old, new, new2):
        if not all([old, new, new2]):
            return html.Div("Remplissez tous les champs.",
                            className="alert alert-warning")
        if new != new2:
            return html.Div("Les mots de passe ne correspondent pas.",
                            className="alert alert-danger")
        if len(new) < 6:
            return html.Div("Minimum 6 caractères.",
                            className="alert alert-warning")
        user = get_current_user()
        if not user:
            return html.Div("Session expirée.", className="alert alert-danger")
        if change_password(user["id"], old, new):
            return html.Div("Mot de passe modifié avec succès.",
                            className="alert alert-success")
        return html.Div("Mot de passe actuel incorrect.",
                        className="alert alert-danger")

    # Créer un compte utilisateur
    @app.callback(
        Output("user-create-msg", "children"),
        Output("users-table-container", "children"),
        Input("user-create-btn", "n_clicks"),
        State("u-fullname", "value"),
        State("u-username", "value"),
        State("u-role", "value"),
        State("u-email", "value"),
        State("u-password", "value"),
        State("u-password2", "value"),
        prevent_initial_call=True,
    )
    def create_account(n, fullname, username, role, email, pw, pw2):
        if not all([fullname, username, pw]):
            return html.Div("Champs obligatoires manquants.",
                            className="alert alert-warning"), no_update
        if pw != pw2:
            return html.Div("Les mots de passe ne correspondent pas.",
                            className="alert alert-danger"), no_update
        if len(pw) < 6:
            return html.Div("Minimum 6 caractères.",
                            className="alert alert-warning"), no_update
        if create_user(username, pw, fullname, role, email):
            user = get_current_user()
            uid = user.get("id") if user else None
            return (html.Div(f"Compte '{username}' créé.",
                             className="alert alert-success"),
                    _users_table_inner(uid))
        return (html.Div(f"Identifiant '{username}' déjà pris.",
                         className="alert alert-danger"), no_update)

    # Ouvre modal reset MDP
    @app.callback(
        Output("reset-modal", "style"),
        Output("reset-user-id", "data"),
        Output("reset-user-label", "children"),
        Output("reset-pwd", "value"),
        Output("reset-pwd2", "value"),
        Input({"type": "user-reset-btn", "index": ALL}, "n_clicks"),
        Input("reset-modal-close", "n_clicks"),
        Input("reset-modal-cancel", "n_clicks"),
        Input("reset-modal-save", "n_clicks"),
        prevent_initial_call=True,
    )
    def toggle_reset_modal(reset_clicks, close, cancel, save):
        t = ctx.triggered_id
        if t in ("reset-modal-close", "reset-modal-cancel", "reset-modal-save"):
            return {"display": "none"}, no_update, no_update, "", ""
        if isinstance(t, dict) and t.get("type") == "user-reset-btn":
            if not any(reset_clicks):
                return {"display": "none"}, no_update, no_update, "", ""
            uid = t["index"]
            db = get_db()
            try:
                u = db.query(User).filter_by(id=uid).first()
                label = f"Compte : {u.full_name} (@{u.username})" if u else "—"
            finally:
                db.close()
            return {"display": "flex"}, uid, label, "", ""
        return {"display": "none"}, no_update, no_update, "", ""

    # Confirme reset MDP
    @app.callback(
        Output("reset-msg", "children"),
        Output("users-table-container", "children", allow_duplicate=True),
        Input("reset-modal-save", "n_clicks"),
        State("reset-user-id", "data"),
        State("reset-pwd", "value"),
        State("reset-pwd2", "value"),
        prevent_initial_call=True,
    )
    def reset_password(n, uid, pwd, pwd2):
        if not all([uid, pwd, pwd2]):
            return html.Div("Remplissez tous les champs.",
                            className="alert alert-warning"), no_update
        if pwd != pwd2:
            return html.Div("Mots de passe différents.",
                            className="alert alert-danger"), no_update
        if len(pwd) < 6:
            return html.Div("Minimum 6 caractères.",
                            className="alert alert-warning"), no_update
        db = get_db()
        try:
            u = db.query(User).filter_by(id=uid).first()
            if u:
                u.password_hash = generate_password_hash(pwd)
                db.commit()
                user = get_current_user()
                uid_me = user.get("id") if user else None
                return (html.Div("Réinitialisé avec succès.",
                                 className="alert alert-success"),
                        _users_table_inner(uid_me))
        except Exception as e:
            db.rollback()
            return html.Div(f"Erreur : {e}", className="alert alert-danger"), no_update
        finally:
            db.close()
        return html.Div("Introuvable.", className="alert alert-danger"), no_update

    # Désactiver un compte
    @app.callback(
        Output("users-table-container", "children", allow_duplicate=True),
        Output("users-action-msg", "children"),
        Input({"type": "user-delete-btn", "index": ALL}, "n_clicks"),
        prevent_initial_call=True,
    )
    def deactivate_user(n_clicks_list):
        if not any(n_clicks_list):
            return no_update, no_update
        t = ctx.triggered_id
        if not t or "index" not in t:
            return no_update, no_update
        db = get_db()
        try:
            u = db.query(User).filter_by(id=t["index"]).first()
            if u and u.username != "admin":
                u.is_active = False
                db.commit()
        finally:
            db.close()
        user = get_current_user()
        uid = user.get("id") if user else None
        return (_users_table_inner(uid),
                html.Div("Compte désactivé.",
                         className="alert alert-success",
                         style={"marginTop": "12px"}))

    # Créer une classe
    @app.callback(
        Output("class-create-msg", "children"),
        Output("classes-table-container", "children"),
        Input("class-create-btn", "n_clicks"),
        State("cl-nom", "value"),
        State("cl-niveau", "value"),
        State("cl-annee", "value"),
        prevent_initial_call=True,
    )
    def create_class(n, nom, niveau, annee):
        if not nom:
            return html.Div("Le nom est obligatoire.",
                            className="alert alert-warning"), no_update
        db = get_db()
        try:
            existing = db.query(Classe).filter_by(nom=nom.strip()).first()
            if existing:
                return html.Div(f"La classe « {nom} » existe déjà.",
                                className="alert alert-danger"), no_update
            c = Classe(
                nom=nom.strip(),
                niveau=niveau or None,
                annee_scolaire=annee.strip() if annee else None,
                is_active=True,
            )
            db.add(c)
            db.commit()
        except Exception as e:
            db.rollback()
            return html.Div(f"Erreur : {e}", className="alert alert-danger"), no_update
        finally:
            db.close()
        return (html.Div(f"Classe « {nom} » créée.",
                         className="alert alert-success"),
                _classes_table_inner())

    # Demande confirmation suppression classe
    @app.callback(
        Output("class-confirm-delete", "style"),
        Output("class-confirm-delete-msg", "children"),
        Output("class-to-delete", "data"),
        Input({"type": "class-delete-btn", "index": ALL}, "n_clicks"),
        Input("class-delete-confirm-cancel", "n_clicks"),
        prevent_initial_call=True,
    )
    def ask_delete_class(delete_clicks, cancel):
        t = ctx.triggered_id
        if t == "class-delete-confirm-cancel":
            return {"display": "none"}, no_update, no_update
        if isinstance(t, dict) and t.get("type") == "class-delete-btn":
            if not any(delete_clicks):
                return {"display": "none"}, no_update, no_update
            cid = t["index"]
            db = get_db()
            try:
                c = db.query(Classe).filter_by(id=cid).first()
                nb = db.query(Student).filter_by(
                    classe=c.nom, is_active=True).count() if c else 0
                msg = (f'Supprimer la classe « {c.nom} » ? '
                       f'{nb} étudiant(s) seront sans classe.') if c else "Supprimer ?"
            finally:
                db.close()
            return {"display": "flex"}, msg, cid
        return {"display": "none"}, no_update, no_update

    # Confirme suppression classe
    @app.callback(
        Output("classes-table-container", "children", allow_duplicate=True),
        Output("class-confirm-delete", "style", allow_duplicate=True),
        Output("class-action-msg", "children"),
        Input("class-delete-confirm-ok", "n_clicks"),
        State("class-to-delete", "data"),
        prevent_initial_call=True,
    )
    def confirm_delete_class(n, class_id):
        if not class_id:
            return no_update, {"display": "none"}, no_update
        db = get_db()
        try:
            c = db.query(Classe).filter_by(id=class_id).first()
            if c:
                c.is_active = False
                db.commit()
        finally:
            db.close()
        return (_classes_table_inner(), {"display": "none"},
                html.Div("Classe supprimée.",
                         className="alert alert-success",
                         style={"marginTop": "12px"}))


# ─────────────────────────────────────────────
# Helpers internes
# ─────────────────────────────────────────────

def _users_table_inner(current_user_id=None):
    """Recrée uniquement le tableau des users (pour mise à jour dynamique)."""
    users = get_users_list()
    rows = []
    for u in users:
        is_self = u["id"] == current_user_id
        rows.append(html.Tr([
            html.Td([
                html.Span(u["full_name"],
                          style={"fontWeight": "600", "display": "block",
                                 "fontSize": "13px"}),
                html.Span(u["email"] or "—",
                          style={"fontSize": "11px",
                                 "color": "var(--text-secondary)"}),
            ]),
            html.Td(html.Span(f"@{u['username']}",
                               style={"fontFamily": "var(--font-mono)",
                                      "fontSize": "12px"})),
            html.Td(badge("Admin" if u["role"] == "admin" else "Enseignant",
                          "primary" if u["role"] == "admin" else "info")),
            html.Td(badge("Actif", "success") if u["is_active"]
                    else badge("Inactif", "danger")),
            html.Td(u["last_login"],
                    style={"fontSize": "11px", "color": "var(--text-secondary)"}),
            html.Td(
                html.Div([
                    html.Button(
                        [svg_icon("settings", 13),
                         html.Span("Reset", style={"marginLeft": "4px"})],
                        className="btn btn-outline btn-sm",
                        id={"type": "user-reset-btn", "index": u["id"]},
                        n_clicks=0,
                    ),
                    html.Button(
                        svg_icon("trash", 13),
                        className="btn btn-icon btn-danger btn-sm",
                        id={"type": "user-delete-btn", "index": u["id"]},
                        n_clicks=0,
                        disabled=is_self or u["username"] == "admin",
                    ),
                ], style={"display": "flex", "gap": "6px",
                           "justifyContent": "flex-end"}),
                style={"textAlign": "right"},
            ),
        ]))
    if not rows:
        return empty_state("Aucun utilisateur", icon_name="users")
    return html.Div(
        html.Table([
            html.Thead(html.Tr([
                html.Th("Utilisateur"), html.Th("Login"), html.Th("Rôle"),
                html.Th("Statut"), html.Th("Dernière connexion"),
                html.Th("Actions", style={"textAlign": "right"}),
            ])),
            html.Tbody(rows),
        ], className="sga-table"),
        className="table-wrap",
    )


def _classes_table_inner():
    classes = get_classes_list()
    rows = []
    for c in classes:
        rows.append(html.Tr([
            html.Td(html.Span(c["nom"], style={"fontWeight": "600"})),
            html.Td(c["niveau"]),
            html.Td(c["annee_scolaire"]),
            html.Td(html.Span(str(c["nb_students"]), className="badge badge-info")),
            html.Td(
                html.Button(svg_icon("trash", 13),
                            className="btn btn-icon btn-danger btn-sm",
                            id={"type": "class-delete-btn", "index": c["id"]},
                            n_clicks=0),
                style={"textAlign": "right"},
            ),
        ]))
    if not rows:
        return empty_state("Aucune classe", icon_name="class")
    return html.Div(
        html.Table([
            html.Thead(html.Tr([
                html.Th("Nom"), html.Th("Niveau"), html.Th("Année"),
                html.Th("Étudiants"), html.Th(""),
            ])),
            html.Tbody(rows),
        ], className="sga-table"),
        className="table-wrap",
    )
