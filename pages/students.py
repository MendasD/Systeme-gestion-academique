"""
Page Étudiants : liste, fiche, CRUD avec dropdown classes et confirmation suppression.
"""

from dash import html, dcc, Input, Output, State, no_update, ctx, ALL
from datetime import datetime

from components import (
    main_layout, page_header, svg_icon, badge,
    empty_state, progress_bar, confirm_modal
)
from models import get_session, Student, Attendance, Grade, Course, Classe
from utils.helpers import get_student_dashboard


# Données
def get_students_list(search="", classe=""):
    db = get_session()
    try:
        q = db.query(Student).filter_by(is_active=True)
        if search:
            term = f"%{search}%"
            q = q.filter(
                (Student.nom.ilike(term)) |
                (Student.prenom.ilike(term)) |
                (Student.matricule.ilike(term)) |
                (Student.email.ilike(term))
            )
        if classe:
            q = q.filter(Student.classe == classe)
        return [
            {
                "id": s.id, "matricule": s.matricule,
                "nom": s.nom, "prenom": s.prenom,
                "email": s.email or "",
                "classe": s.classe or "",
                "telephone": s.telephone or "",
                "date_naissance": s.date_naissance.strftime("%d/%m/%Y") if s.date_naissance else "",
            }
            for s in q.order_by(Student.nom).all()
        ]
    finally:
        db.close()


def get_classes_options(add_all=False):
    db = get_session()
    try:
        classes = db.query(Classe).filter_by(is_active=True).order_by(Classe.nom).all()
        opts = [{"label": c.nom, "value": c.nom} for c in classes]
        if add_all:
            opts = [{"label": "Toutes les classes", "value": ""}] + opts
        return opts
    finally:
        db.close()


# Composants

def build_table(students):
    if not students:
        return empty_state("Aucun étudiant trouvé", icon_name="students")
    rows = []
    for s in students:
        rows.append(html.Tr([
            html.Td(html.Span(s["matricule"], className="badge badge-primary")),
            html.Td(html.Span(f"{s['prenom']} {s['nom']}", style={"fontWeight": "500"})),
            html.Td(s["email"] or "—",
                    style={"color": "var(--text-secondary)", "fontSize": "12px"}),
            html.Td(s["classe"] or "—"),
            html.Td(s["date_naissance"] or "—", style={"fontSize": "12px"}),
            html.Td(
                html.Div([
                    html.Button(svg_icon("eye", 14), title="Voir la fiche",
                                className="btn btn-icon btn-outline btn-sm",
                                id={"type": "student-view-btn", "index": s["id"]},
                                n_clicks=0),
                    html.Button(svg_icon("edit", 14), title="Modifier",
                                className="btn btn-icon btn-outline btn-sm",
                                id={"type": "student-edit-btn", "index": s["id"]},
                                n_clicks=0),
                    html.Button(svg_icon("trash", 14), title="Supprimer",
                                className="btn btn-icon btn-danger btn-sm",
                                id={"type": "student-delete-btn", "index": s["id"]},
                                n_clicks=0),
                ], style={"display": "flex", "gap": "4px", "justifyContent": "flex-end"}),
                style={"textAlign": "right"},
            ),
        ]))
    return html.Div(
        html.Table([
            html.Thead(html.Tr([
                html.Th("Matricule"), html.Th("Nom & Prénom"), html.Th("Email"),
                html.Th("Classe"), html.Th("Naissance"),
                html.Th("Actions", style={"textAlign": "right"}),
            ])),
            html.Tbody(rows),
        ], className="sga-table"),
        className="table-wrap",
    )


def student_detail_panel(student_id=None):
    if not student_id:
        return html.Div([
            html.Div(
                empty_state("Sélectionner un étudiant",
                            "Cliquez sur l'œil pour afficher la fiche.", "students"),
                className="card-body",
            ),
        ], className="card", id="student-detail-panel")

    stats = get_student_dashboard(student_id)
    if not stats:
        return html.Div(id="student-detail-panel")

    s = stats["student"]
    pct_absent = stats["taux_absenteisme"]
    moy = stats["moyenne_generale"]
    moy_display = f"{moy:.2f} / 20" if moy is not None else "N/A"

    cours_rows = []
    for code, data in stats["notes_par_cours"].items():
        m = data.get("moyenne")
        cls = ""
        if m is not None:
            cls = ("note-excellent" if m >= 14 else
                   "note-passable" if m >= 10 else "note-insuffisant")
        cours_rows.append(html.Tr([
            html.Td(code, style={"fontWeight": "500"}),
            html.Td(data["libelle"],
                    style={"fontSize": "11px", "color": "var(--text-secondary)"}),
            html.Td(html.Span(f"{m:.2f}" if m is not None else "—", className=cls),
                    style={"textAlign": "right", "fontWeight": "600"}),
        ]))

    return html.Div([
        html.Div([
            # Avatar + infos
            html.Div([
                html.Div(
                    f"{s['prenom'][0]}{s['nom'][0]}".upper(),
                    style={
                        "width": "52px", "height": "52px",
                        "background": "var(--primary)", "borderRadius": "50%",
                        "display": "flex", "alignItems": "center",
                        "justifyContent": "center", "color": "white",
                        "fontWeight": "800", "fontSize": "20px", "flexShrink": 0,
                    }
                ),
                html.Div([
                    html.H3(f"{s['prenom']} {s['nom']}",
                            style={"fontSize": "15px", "fontWeight": "700",
                                   "marginBottom": "2px"}),
                    html.P(s["matricule"],
                           style={"fontSize": "12px", "color": "var(--text-secondary)",
                                  "marginBottom": "4px"}),
                    badge(s.get("classe") or "Sans classe", "primary"),
                ]),
            ], style={"display": "flex", "gap": "12px", "alignItems": "center",
                       "marginBottom": "16px"}),

            # Stats rapides
            html.Div([
                _stat_cell(moy_display, "Moyenne", "primary"),
                html.Div(style={"width": "1px", "background": "var(--border)"}),
                _stat_cell(f"{pct_absent}%", "Absences",
                           "danger" if pct_absent > 30 else "success"),
                html.Div(style={"width": "1px", "background": "var(--border)"}),
                _stat_cell(str(stats["absences"]), "Séances abs.", None),
            ], style={
                "display": "flex", "background": "var(--bg)",
                "borderRadius": "var(--radius-sm)", "padding": "12px",
                "marginBottom": "16px",
            }),

            # Notes
            html.H4("Notes par matière", style={
                "fontSize": "11px", "fontWeight": "600",
                "color": "var(--text-secondary)",
                "textTransform": "uppercase", "letterSpacing": "0.06em",
                "marginBottom": "8px",
            }),
            html.Div(
                html.Table([
                    html.Thead(html.Tr([
                        html.Th("Code"), html.Th("Matière"),
                        html.Th("Moy.", style={"textAlign": "right"}),
                    ])),
                    html.Tbody(cours_rows),
                ], className="sga-table") if cours_rows
                else empty_state("Aucune note", icon_name="grades"),
                className="table-wrap", style={"marginBottom": "12px"},
            ),

            # Bouton bulletin
            html.A(
                [svg_icon("pdf", 14),
                 html.Span("Télécharger le bulletin PDF",
                            style={"marginLeft": "6px"})],
                href=f"/api/bulletin/{student_id}",
                target="_blank",
                className="btn btn-outline",
                style={"width": "100%", "justifyContent": "center"},
            ),
        ], className="card-body"),
    ], className="card", id="student-detail-panel")


def _stat_cell(value, label, color=None):
    style = {"fontSize": "18px", "fontWeight": "700"}
    if color:
        style["color"] = f"var(--{color})"
    return html.Div([
        html.Div(value, style=style),
        html.Div(label, style={"fontSize": "11px", "color": "var(--text-secondary)"}),
    ], style={"textAlign": "center", "flex": "1"})


# Layout
def layout(user=None):
    students = get_students_list()
    class_opts = get_classes_options(add_all=True)
    modal_class_opts = get_classes_options()

    content = html.Div([
        page_header(
            "Étudiants", f"{len(students)} étudiant(s) inscrit(s)",
            actions=[
                html.Button(
                    [svg_icon("plus", 15),
                     html.Span("Ajouter", style={"marginLeft": "6px"})],
                    className="btn btn-primary",
                    id="student-add-btn", n_clicks=0,
                ),
            ],
        ),

        html.Div([
            # Liste
            html.Div([
                html.Div([
                    # Barre de recherche + filtre classe
                    html.Div([
                        html.Div([
                            svg_icon("search", 15),
                            dcc.Input(
                                id="student-search",
                                placeholder="Rechercher nom, matricule, email...",
                                debounce=True,
                                style={"border": "none", "outline": "none", "flex": "1",
                                       "background": "transparent", "fontSize": "13px",
                                       "fontFamily": "var(--font-main)"},
                            ),
                        ], style={
                            "display": "flex", "alignItems": "center", "gap": "8px",
                            "flex": "1", "padding": "8px 12px",
                            "border": "1px solid var(--border)",
                            "borderRadius": "var(--radius-sm)",
                            "background": "var(--bg-input)",
                        }),
                        dcc.Dropdown(
                            id="student-class-filter",
                            options=class_opts,
                            value="", clearable=False,
                            style={"minWidth": "160px", "fontSize": "13px"},
                        ),
                    ], style={"display": "flex", "gap": "10px", "padding": "12px 16px",
                               "borderBottom": "1px solid var(--border)",
                               "alignItems": "center"}),

                    html.Div(id="students-table-container",
                             children=build_table(students)),
                ], className="card"),
            ], style={"flex": "2", "minWidth": "0"}),

            # Fiche
            html.Div(
                id="student-detail-container",
                children=student_detail_panel(None),
                style={"flex": "1", "minWidth": "280px", "maxWidth": "380px"},
            ),
        ], style={"display": "flex", "gap": "16px", "flexWrap": "wrap"}),

        # Modal ajout / édition 
        html.Div(
            html.Div([
                html.Div([
                    html.Span(id="student-modal-title", children="Ajouter un étudiant",
                              className="modal-title"),
                    html.Button(svg_icon("x"),
                                className="btn btn-icon btn-outline btn-sm",
                                id="student-modal-close", n_clicks=0),
                ], className="modal-header"),

                html.Div([
                    dcc.Store(id="student-edit-id"),

                    html.Div([
                        html.Label("Matricule *", className="form-label"),
                        dcc.Input(id="s-matricule", className="form-control",
                                  placeholder="ESP20230001"),
                    ], className="form-group"),

                    html.Div([
                        html.Div([
                            html.Label("Nom *", className="form-label"),
                            dcc.Input(id="s-nom", className="form-control",
                                      placeholder="Diallo"),
                        ], className="form-group"),
                        html.Div([
                            html.Label("Prénom *", className="form-label"),
                            dcc.Input(id="s-prenom", className="form-control",
                                      placeholder="Mamadou"),
                        ], className="form-group"),
                    ], className="form-grid"),

                    html.Div([
                        html.Label("Email", className="form-label"),
                        dcc.Input(id="s-email", type="email", className="form-control",
                                  placeholder="m.diallo@esp.sn"),
                    ], className="form-group"),

                    html.Div([
                        html.Div([
                            html.Label("Téléphone", className="form-label"),
                            dcc.Input(id="s-telephone", className="form-control",
                                      placeholder="+221 77 XXX XX XX"),
                        ], className="form-group"),
                        html.Div([
                            # Dropdown classes (créées par l'admin)
                            html.Label("Classe", className="form-label"),
                            dcc.Dropdown(
                                id="s-classe",
                                options=modal_class_opts,
                                placeholder="Sélectionner une classe",
                                clearable=True,
                            ),
                        ], className="form-group"),
                    ], className="form-grid"),

                    html.Div([
                        html.Label("Date de naissance (JJ/MM/AAAA)", className="form-label"),
                        dcc.Input(id="s-dob", type="text", className="form-control",
                                  placeholder="15/03/2002"),
                    ], className="form-group"),

                    html.Div(id="student-form-msg"),
                ], className="modal-body"),

                html.Div([
                    html.Button("Annuler", id="student-modal-cancel",
                                className="btn btn-outline", n_clicks=0),
                    html.Button("Enregistrer", id="student-modal-save",
                                className="btn btn-primary", n_clicks=0),
                ], className="modal-footer"),
            ], className="modal-box"),
            className="modal-overlay", id="student-modal",
            style={"display": "none"},
        ),

        # Modal confirmation suppression
        dcc.Store(id="student-to-delete"),
        confirm_modal(
            modal_id="student-confirm-delete",
            confirm_id="student-delete-confirm-ok",
            cancel_id="student-delete-confirm-cancel",
        ),

        dcc.Store(id="student-selected-id"),
    ])

    return main_layout(content=content, breadcrumbs=[("Étudiants",)],
                       active_page="students", user=user)

# Callbacks
def register_callbacks(app):

    # Ouvre / ferme le modal ajout/édition
    @app.callback(
        Output("student-modal", "style"),
        Output("student-modal-title", "children"),
        Output("s-matricule", "value"),
        Output("s-nom", "value"),
        Output("s-prenom", "value"),
        Output("s-email", "value"),
        Output("s-telephone", "value"),
        Output("s-classe", "value"),
        Output("s-dob", "value"),
        Output("student-edit-id", "data"),
        Input("student-add-btn", "n_clicks"),
        Input("student-modal-close", "n_clicks"),
        Input("student-modal-cancel", "n_clicks"),
        Input({"type": "student-edit-btn", "index": ALL}, "n_clicks"),
        prevent_initial_call=True,
    )
    def toggle_modal(add, close, cancel, edit_clicks):
        t = ctx.triggered_id
        if t == "student-add-btn":
            return ({"display": "flex"}, "Ajouter un étudiant",
                    "", "", "", "", "", None, "", None)
        if t in ("student-modal-close", "student-modal-cancel"):
            return ({"display": "none"},) + (no_update,) * 9
        if isinstance(t, dict) and t.get("type") == "student-edit-btn":
            if not any(edit_clicks):
                return ({"display": "none"},) + (no_update,) * 9
            db = get_session()
            try:
                s = db.query(Student).filter_by(id=t["index"]).first()
                if not s:
                    return ({"display": "none"},) + (no_update,) * 9
                dob = s.date_naissance.strftime("%d/%m/%Y") if s.date_naissance else ""
                return (
                    {"display": "flex"}, "Modifier l'étudiant",
                    s.matricule, s.nom, s.prenom,
                    s.email or "", s.telephone or "",
                    s.classe or None, dob, s.id,
                )
            finally:
                db.close()
        return ({"display": "none"},) + (no_update,) * 9

    # Enregistre l'étudiant
    @app.callback(
        Output("student-form-msg", "children"),
        Output("students-table-container", "children"),
        Input("student-modal-save", "n_clicks"),
        State("student-edit-id", "data"),
        State("s-matricule", "value"),
        State("s-nom", "value"),
        State("s-prenom", "value"),
        State("s-email", "value"),
        State("s-telephone", "value"),
        State("s-classe", "value"),
        State("s-dob", "value"),
        prevent_initial_call=True,
    )
    def save_student(n, edit_id, matricule, nom, prenom,
                     email, telephone, classe, dob):
        if not all([matricule, nom, prenom]):
            return (html.Div("Les champs * sont obligatoires.",
                             className="alert alert-warning"), no_update)
        db = get_session()
        try:
            if edit_id:
                s = db.query(Student).filter_by(id=edit_id).first()
                if not s:
                    return html.Div("Introuvable.", className="alert alert-danger"), no_update
            else:
                if db.query(Student).filter_by(matricule=matricule).first():
                    return (html.Div(f"Matricule {matricule} déjà utilisé.",
                                     className="alert alert-danger"), no_update)
                s = Student()
                db.add(s)
            s.matricule = matricule.strip()
            s.nom = nom.strip()
            s.prenom = prenom.strip()
            s.email = email.strip() if email else None
            s.telephone = telephone.strip() if telephone else None
            s.classe = classe or None
            if dob:
                for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y"):
                    try:
                        s.date_naissance = datetime.strptime(dob.strip(), fmt).date()
                        break
                    except ValueError:
                        continue
            db.commit()
        except Exception as e:
            db.rollback()
            return html.Div(f"Erreur : {e}", className="alert alert-danger"), no_update
        finally:
            db.close()
        return (html.Div("Enregistré avec succès.", className="alert alert-success"),
                build_table(get_students_list()))

    # Filtre la table
    @app.callback(
        Output("students-table-container", "children", allow_duplicate=True),
        Input("student-search", "value"),
        Input("student-class-filter", "value"),
        prevent_initial_call=True,
    )
    def filter_students(search, classe):
        return build_table(get_students_list(search=search or "", classe=classe or ""))

    # Affiche la fiche
    @app.callback(
        Output("student-detail-container", "children"),
        Input({"type": "student-view-btn", "index": ALL}, "n_clicks"),
        prevent_initial_call=True,
    )
    def show_detail(n_clicks_list):
        if not any(n_clicks_list):
            return no_update
        t = ctx.triggered_id
        if t and "index" in t:
            return student_detail_panel(t["index"])
        return no_update

    # Demande confirmation avant suppression
    @app.callback(
        Output("student-confirm-delete", "style"),
        Output("student-confirm-delete-msg", "children"),
        Output("student-to-delete", "data"),
        Input({"type": "student-delete-btn", "index": ALL}, "n_clicks"),
        Input("student-delete-confirm-cancel", "n_clicks"),
        prevent_initial_call=True,
    )
    def ask_delete_student(delete_clicks, cancel):
        t = ctx.triggered_id
        if t == "student-delete-confirm-cancel":
            return {"display": "none"}, no_update, no_update
        if isinstance(t, dict) and t.get("type") == "student-delete-btn":
            if not any(delete_clicks):
                return {"display": "none"}, no_update, no_update
            sid = t["index"]
            db = get_session()
            try:
                s = db.query(Student).filter_by(id=sid).first()
                msg = (f'Supprimer l\'étudiant "{s.prenom} {s.nom}" ({s.matricule}) ? '
                       f'Cette action est irréversible.') if s else "Supprimer cet étudiant ?"
            finally:
                db.close()
            return {"display": "flex"}, msg, sid
        return {"display": "none"}, no_update, no_update

    # Confirme la suppression
    @app.callback(
        Output("students-table-container", "children", allow_duplicate=True),
        Output("student-confirm-delete", "style", allow_duplicate=True),
        Input("student-delete-confirm-ok", "n_clicks"),
        State("student-to-delete", "data"),
        prevent_initial_call=True,
    )
    def confirm_delete_student(n, student_id):
        if not student_id:
            return no_update, {"display": "none"}
        db = get_session()
        try:
            s = db.query(Student).filter_by(id=student_id).first()
            if s:
                s.is_active = False
                db.commit()
        finally:
            db.close()
        return build_table(get_students_list()), {"display": "none"}
