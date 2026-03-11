"""
Page Cours : cartes, détail d'un cours avec séances et absents,
CRUD avec confirmation de suppression.
"""

from dash import html, dcc, Input, Output, State, no_update, ctx, ALL
from sqlalchemy import func
from datetime import date

from components import (
    main_layout, page_header, svg_icon, badge, progress_bar,
    empty_state, confirm_modal
)
from models import get_session, Course, Session as CourseSession, User, Student, Attendance


def get_teachers():
    db = get_session()
    try:
        users = db.query(User).filter_by(is_active=True).order_by(User.full_name).all()
        return [{"label": u.full_name, "value": u.full_name} for u in users]
    finally:
        db.close()


def get_all_courses(search=""):
    db = get_session()
    try:
        q = db.query(Course).filter_by(is_active=True)
        if search:
            term = f"%{search}%"
            q = q.filter(
                (Course.code.ilike(term)) |
                (Course.libelle.ilike(term)) |
                (Course.enseignant.ilike(term))
            )
        courses = q.order_by(Course.code).all()
        result = []
        for c in courses:
            heures_done = db.query(func.sum(CourseSession.duree)).filter_by(
                course_id=c.id).scalar() or 0
            result.append({
                "id": c.id, "code": c.code, "libelle": c.libelle,
                "volume_horaire": c.volume_horaire, "heures_done": float(heures_done),
                "enseignant": c.enseignant or "—", "coefficient": c.coefficient,
                "semestre": c.semestre or "—", "description": c.description or "",
                "nb_sessions": db.query(CourseSession).filter_by(course_id=c.id).count(),
            })
        return result
    finally:
        db.close()


def get_course_detail(course_id):
    """Retourne détails d'un cours + liste des séances avec absents."""
    db = get_session()
    try:
        c = db.query(Course).filter_by(id=course_id).first()
        if not c:
            return None
        sessions = db.query(CourseSession).filter_by(course_id=course_id).order_by(
            CourseSession.date.desc()
        ).all()
        sessions_data = []
        for s in sessions:
            absents = (
                db.query(Attendance, Student)
                .join(Student, Attendance.student_id == Student.id)
                .filter(Attendance.session_id == s.id, Attendance.statut == "absent")
                .all()
            )
            total = db.query(Attendance).filter_by(session_id=s.id).count()
            sessions_data.append({
                "id": s.id,
                "date": s.date.strftime("%d/%m/%Y") if s.date else "—",
                "duree": s.duree,
                "theme": s.theme or "—",
                "salle": s.salle or "—",
                "observations": s.observations or "",
                "absents": [
                    {"nom": f"{st.prenom} {st.nom}", "matricule": st.matricule}
                    for _, st in absents
                ],
                "total": total,
            })
        heures_done = sum(s["duree"] for s in sessions_data)
        return {
            "id": c.id, "code": c.code, "libelle": c.libelle,
            "volume_horaire": c.volume_horaire, "heures_done": heures_done,
            "enseignant": c.enseignant or "—", "coefficient": c.coefficient,
            "semestre": c.semestre or "—", "description": c.description or "",
            "sessions": sessions_data,
        }
    finally:
        db.close()


def absence_list(absents):
    """Affiche la liste des absents d'une séance de manière compacte et professionnelle."""
    if not absents:
        return html.Span("Aucune absence", style={"fontSize": "12px", "color": "var(--success)",
                                                    "fontStyle": "italic"})
    chips = [
        html.Span(
            a["nom"],
            title=a["matricule"],
            style={
                "display": "inline-block", "padding": "2px 8px",
                "background": "var(--danger-light)", "color": "var(--danger)",
                "borderRadius": "100px", "fontSize": "11px", "fontWeight": "500",
                "margin": "2px",
            }
        )
        for a in absents
    ]
    return html.Div(
        [
            html.Div(
                html.Span(f"{len(absents)} absent(s)",
                          className="badge badge-danger",
                          style={"marginBottom": "6px", "display": "inline-block"}),
            ),
            html.Div(chips, style={"lineHeight": "1.8"}),
        ]
    )


def course_detail_panel(course_id=None):
    """Panneau de détail d'un cours avec ses séances."""
    if not course_id:
        return html.Div([
            html.Div(
                empty_state("Sélectionner un cours",
                            "Cliquez sur une carte de cours pour voir ses détails.", "courses"),
                className="card-body",
            ),
        ], className="card", id="course-detail-panel")

    data = get_course_detail(course_id)
    if not data:
        return html.Div(id="course-detail-panel")

    pct = min(round(data["heures_done"] / data["volume_horaire"] * 100, 1)
              if data["volume_horaire"] > 0 else 0, 100)

    # Accordéon de séances
    session_items = []
    for i, s in enumerate(data["sessions"]):
        session_items.append(
            html.Div([
                # En-tête séance
                html.Div([
                    html.Div([
                        html.Span(s["date"], style={"fontWeight": "600", "fontSize": "13px"}),
                        html.Span(f"{s['duree']}h",
                                  style={"fontSize": "11px", "color": "var(--text-secondary)",
                                         "marginLeft": "8px"}),
                        html.Span(s["salle"],
                                  style={"fontSize": "11px", "color": "var(--text-muted)",
                                         "marginLeft": "8px"}) if s["salle"] != "—" else None,
                    ], style={"display": "flex", "alignItems": "center", "flex": "1"}),
                    html.Span(
                        f"{len(s['absents'])} abs." if s["absents"] else "Complet",
                        className=f"badge badge-{'danger' if s['absents'] else 'success'}",
                    ),
                ], style={"display": "flex", "alignItems": "center", "justifyContent": "space-between",
                           "marginBottom": "6px"}),
                # Thème
                html.P(s["theme"], style={"fontSize": "12px", "color": "var(--text-secondary)",
                                          "marginBottom": "8px", "fontStyle": "italic"}),
                # Absents
                absence_list(s["absents"]),
                # Observations
                html.P(s["observations"],
                       style={"fontSize": "11px", "color": "var(--text-muted)",
                               "marginTop": "6px", "borderTop": "1px solid var(--border)",
                               "paddingTop": "6px"}) if s["observations"] else None,
            ], style={
                "padding": "12px", "borderRadius": "var(--radius-sm)",
                "border": "1px solid var(--border)", "marginBottom": "8px",
                "background": "var(--bg)",
            })
        )

    return html.Div([
        html.Div([
            # Header du cours
            html.Div([
                html.Div([
                    html.Span(data["code"], className="badge badge-primary"),
                    html.Span(data["semestre"], className="badge badge-info",
                              style={"fontSize": "10px"}) if data["semestre"] != "—" else None,
                ], style={"display": "flex", "gap": "6px", "marginBottom": "8px"}),
                html.H3(data["libelle"], style={"fontSize": "16px", "fontWeight": "700",
                                                 "marginBottom": "4px"}),
                html.P(data["enseignant"],
                       style={"fontSize": "13px", "color": "var(--text-secondary)",
                               "marginBottom": "12px"}),

                # Progression
                html.Div([
                    html.Div([
                        html.Span(f"{data['heures_done']:.0f}h / {data['volume_horaire']:.0f}h",
                                  style={"fontSize": "12px", "color": "var(--text-secondary)"}),
                        html.Span(f"{pct:.0f}%", style={
                            "fontSize": "12px", "fontWeight": "700",
                            "color": f"var(--{'success' if pct >= 90 else 'accent' if pct >= 50 else 'danger'})",
                        }),
                    ], style={"display": "flex", "justifyContent": "space-between",
                               "marginBottom": "6px"}),
                    progress_bar(pct),
                ], style={"marginBottom": "12px"}),

                # Stats en ligne
                html.Div([
                    html.Div([
                        html.Span(str(len(data["sessions"])),
                                  style={"fontWeight": "700", "fontSize": "18px"}),
                        html.Div("séances", style={"fontSize": "11px", "color": "var(--text-secondary)"}),
                    ], style={"textAlign": "center", "flex": "1"}),
                    html.Div(style={"width": "1px", "background": "var(--border)"}),
                    html.Div([
                        html.Span(f"{data['coefficient']:.1f}",
                                  style={"fontWeight": "700", "fontSize": "18px"}),
                        html.Div("coefficient", style={"fontSize": "11px", "color": "var(--text-secondary)"}),
                    ], style={"textAlign": "center", "flex": "1"}),
                    html.Div(style={"width": "1px", "background": "var(--border)"}),
                    html.Div([
                        html.Span(str(data["semestre"]),
                                  style={"fontWeight": "700", "fontSize": "18px"}),
                        html.Div("semestre", style={"fontSize": "11px", "color": "var(--text-secondary)"}),
                    ], style={"textAlign": "center", "flex": "1"}),
                ], style={
                    "display": "flex", "background": "var(--bg)", "borderRadius": "var(--radius-sm)",
                    "padding": "12px", "marginBottom": "16px",
                }),

                # Description
                html.P(data["description"],
                       style={"fontSize": "12px", "color": "var(--text-secondary)",
                               "fontStyle": "italic", "marginBottom": "16px",
                               "borderLeft": "3px solid var(--border)", "paddingLeft": "10px"})
                if data["description"] else None,
            ]),

            # Séances
            html.H4(f"Séances ({len(data['sessions'])})", style={
                "fontSize": "11px", "fontWeight": "600", "color": "var(--text-secondary)",
                "textTransform": "uppercase", "letterSpacing": "0.06em", "marginBottom": "10px",
            }),
            html.Div(
                session_items if session_items
                else empty_state("Aucune séance", "Ajoutez une séance depuis l'onglet Séances.",
                                  "sessions"),
                style={"maxHeight": "400px", "overflowY": "auto", "paddingRight": "4px"},
            ),
        ], className="card-body"),
    ], className="card", id="course-detail-panel")


def course_card(c):
    pct = round(c["heures_done"] / c["volume_horaire"] * 100, 1) if c["volume_horaire"] > 0 else 0
    pct_display = min(pct, 100)

    return html.Div([
        html.Div([
            html.Div([
                html.Div([
                    html.Span(c["code"], className="badge badge-primary"),
                    html.Span(c["semestre"], className="badge badge-info",
                              style={"fontSize": "10px"}) if c["semestre"] != "—" else None,
                ], style={"display": "flex", "gap": "6px"}),
                html.Div([
                    html.Button(svg_icon("eye", 14),
                                className="btn btn-icon btn-outline btn-sm",
                                id={"type": "course-view-btn", "index": c["id"]},
                                n_clicks=0, title="Voir les détails"),
                    html.Button(svg_icon("edit", 14),
                                className="btn btn-icon btn-outline btn-sm",
                                id={"type": "course-edit-btn", "index": c["id"]},
                                n_clicks=0, title="Modifier"),
                    html.Button(svg_icon("trash", 14),
                                className="btn btn-icon btn-danger btn-sm",
                                id={"type": "course-delete-btn", "index": c["id"]},
                                n_clicks=0, title="Supprimer"),
                ], style={"display": "flex", "gap": "4px"}),
            ], style={"display": "flex", "justifyContent": "space-between",
                       "alignItems": "flex-start", "marginBottom": "8px"}),

            html.H3(c["libelle"], style={"fontSize": "13.5px", "fontWeight": "600",
                                          "marginBottom": "4px", "lineHeight": "1.3"}),
            html.P(c["enseignant"], style={"fontSize": "12px", "color": "var(--text-secondary)",
                                            "marginBottom": "10px"}),

            html.Div([
                html.Div([
                    html.Span(f"{c['heures_done']:.0f}h / {c['volume_horaire']:.0f}h",
                              style={"fontSize": "11px", "color": "var(--text-secondary)"}),
                    html.Span(f"{pct_display:.0f}%", style={
                        "fontSize": "11px", "fontWeight": "700",
                        "color": f"var(--{'success' if pct_display >= 90 else 'accent' if pct_display >= 50 else 'danger'})",
                    }),
                ], style={"display": "flex", "justifyContent": "space-between", "marginBottom": "5px"}),
                progress_bar(pct_display),
            ], style={"marginBottom": "10px"}),

            html.Div([
                html.Span([
                    html.Span(str(c["nb_sessions"]), style={"fontWeight": "700"}),
                    html.Span(" séances", style={"fontSize": "11px", "color": "var(--text-secondary)"}),
                ]),
                html.Span(f"Coef. {c['coefficient']:.1f}",
                          style={"fontSize": "11px", "color": "var(--text-secondary)"}),
            ], style={"display": "flex", "justifyContent": "space-between",
                       "borderTop": "1px solid var(--border)", "paddingTop": "8px"}),
        ], className="card-body"),
    ], className="card", style={"height": "100%", "cursor": "pointer"})


def course_modal():
    teachers = get_teachers()
    semesters = [{"label": s, "value": s} for s in ["S1", "S2", "S3", "S4", "S5", "S6"]]
    return html.Div(
        html.Div([
            html.Div([
                html.Span(id="course-modal-title", children="Ajouter un cours",
                          className="modal-title"),
                html.Button(svg_icon("x"), className="btn btn-icon btn-outline btn-sm",
                            id="course-modal-close", n_clicks=0),
            ], className="modal-header"),
            html.Div([
                dcc.Store(id="course-edit-id"),
                html.Div([
                    html.Div([
                        html.Label("Code *", className="form-label"),
                        dcc.Input(id="c-code", className="form-control", placeholder="MATH101"),
                    ], className="form-group"),
                    html.Div([
                        html.Label("Semestre", className="form-label"),
                        dcc.Dropdown(id="c-semestre", options=semesters,
                                     placeholder="Semestre", clearable=True),
                    ], className="form-group"),
                ], className="form-grid"),
                html.Div([
                    html.Label("Intitulé *", className="form-label"),
                    dcc.Input(id="c-libelle", className="form-control",
                              placeholder="Analyse et Calcul Différentiel"),
                ], className="form-group"),
                html.Div([
                    html.Div([
                        html.Label("Volume horaire (h) *", className="form-label"),
                        dcc.Input(id="c-volume", type="number", min=1,
                                  className="form-control", placeholder="45"),
                    ], className="form-group"),
                    html.Div([
                        html.Label("Coefficient", className="form-label"),
                        dcc.Input(id="c-coef", type="number", min=0.5,
                                  step=0.5, value=1.0, className="form-control"),
                    ], className="form-group"),
                ], className="form-grid"),
                html.Div([
                    html.Label("Enseignant responsable", className="form-label"),
                    dcc.Dropdown(id="c-enseignant", options=teachers,
                                 placeholder="Sélectionner un enseignant", clearable=True),
                    dcc.Input(id="c-enseignant-libre", className="form-control",
                              placeholder="Ou saisir manuellement si non listé",
                              style={"marginTop": "6px"}),
                ], className="form-group"),
                html.Div([
                    html.Label("Description", className="form-label"),
                    dcc.Textarea(id="c-description", className="form-control", rows=2),
                ], className="form-group"),
                html.Div(id="course-form-msg"),
            ], className="modal-body"),
            html.Div([
                html.Button("Annuler", id="course-modal-cancel",
                            className="btn btn-outline", n_clicks=0),
                html.Button("Enregistrer", id="course-modal-save",
                            className="btn btn-primary", n_clicks=0),
            ], className="modal-footer"),
        ], className="modal-box"),
        className="modal-overlay", id="course-modal", style={"display": "none"},
    )


def build_grid(courses):
    if not courses:
        return empty_state("Aucun cours", "Ajoutez votre premier cours.", "courses")
    return html.Div(
        [html.Div(course_card(c), style={"minWidth": "240px", "flex": "1", "maxWidth": "320px"})
         for c in courses],
        style={"display": "flex", "flexWrap": "wrap", "gap": "14px"},
    )


def layout(user=None):
    courses = get_all_courses()
    content = html.Div([
        page_header(
            "Cours", f"{len(courses)} cours actif(s)",
            actions=[
                html.Button([svg_icon("plus", 15), html.Span("Ajouter un cours",
                              style={"marginLeft": "6px"})],
                            className="btn btn-primary", id="course-add-btn", n_clicks=0),
            ],
        ),

        html.Div([
            svg_icon("search", 15),
            dcc.Input(id="course-search", placeholder="Rechercher un cours, enseignant...",
                      debounce=True,
                      style={"border": "none", "outline": "none", "flex": "1",
                             "background": "transparent", "fontSize": "13px",
                             "fontFamily": "var(--font-main)"}),
        ], style={
            "display": "flex", "alignItems": "center", "gap": "10px",
            "padding": "10px 16px", "background": "var(--bg-card)",
            "border": "1px solid var(--border)", "borderRadius": "var(--radius)",
            "marginBottom": "16px", "boxShadow": "var(--shadow-sm)",
        }),

        html.Div([
            html.Div([
                html.Div(id="courses-grid", children=build_grid(courses)),
            ], style={"flex": "2", "minWidth": "0"}),

            html.Div(
                id="course-detail-container",
                children=course_detail_panel(None),
                style={"flex": "1", "minWidth": "300px", "maxWidth": "440px"},
            ),
        ], style={"display": "flex", "gap": "16px", "flexWrap": "wrap"}),

        course_modal(),
        dcc.Store(id="course-to-delete"),
        confirm_modal(
            modal_id="course-confirm-delete",
            confirm_id="course-delete-confirm-ok",
            cancel_id="course-delete-confirm-cancel",
        ),
        html.Div(id="course-action-msg"),
    ])

    return main_layout(content=content, breadcrumbs=[("Cours",)],
                       active_page="courses", user=user)


def register_callbacks(app):

    # Ouvre/ferme le modal de création/édition
    @app.callback(
        Output("course-modal", "style"),
        Output("course-modal-title", "children"),
        Output("c-code", "value"),
        Output("c-libelle", "value"),
        Output("c-volume", "value"),
        Output("c-coef", "value"),
        Output("c-enseignant", "value"),
        Output("c-enseignant-libre", "value"),
        Output("c-semestre", "value"),
        Output("c-description", "value"),
        Output("course-edit-id", "data"),
        Input("course-add-btn", "n_clicks"),
        Input("course-modal-close", "n_clicks"),
        Input("course-modal-cancel", "n_clicks"),
        Input({"type": "course-edit-btn", "index": ALL}, "n_clicks"),
        prevent_initial_call=True,
    )
    def toggle_course_modal(add, close, cancel, edit_clicks):
        triggered = ctx.triggered_id
        if triggered == "course-add-btn":
            return ({"display": "flex"}, "Ajouter un cours",
                    "", "", "", 1.0, None, "", None, "", None)
        if triggered in ("course-modal-close", "course-modal-cancel"):
            return ({"display": "none"},) + (no_update,) * 10
        if isinstance(triggered, dict) and triggered.get("type") == "course-edit-btn":
            if not any(edit_clicks):
                return ({"display": "none"},) + (no_update,) * 10
            cid = triggered["index"]
            db = get_session()
            try:
                c = db.query(Course).filter_by(id=cid).first()
                if not c:
                    return ({"display": "none"},) + (no_update,) * 10
                # Vérifie si l'enseignant est dans la liste des users
                teachers = [t["value"] for t in get_teachers()]
                ens_dropdown = c.enseignant if c.enseignant in teachers else None
                ens_libre = c.enseignant if c.enseignant not in teachers else ""
                return (
                    {"display": "flex"}, "Modifier le cours",
                    c.code, c.libelle, c.volume_horaire, c.coefficient,
                    ens_dropdown, ens_libre or "",
                    c.semestre, c.description or "", c.id,
                )
            finally:
                db.close()
        return ({"display": "none"},) + (no_update,) * 10

    # Enregistre un cours
    @app.callback(
        Output("course-form-msg", "children"),
        Output("courses-grid", "children"),
        Input("course-modal-save", "n_clicks"),
        State("course-edit-id", "data"),
        State("c-code", "value"),
        State("c-libelle", "value"),
        State("c-volume", "value"),
        State("c-coef", "value"),
        State("c-enseignant", "value"),
        State("c-enseignant-libre", "value"),
        State("c-semestre", "value"),
        State("c-description", "value"),
        prevent_initial_call=True,
    )
    def save_course(n, edit_id, code, libelle, volume, coef,
                    ens_dropdown, ens_libre, semestre, description):
        if not all([code, libelle, volume]):
            return html.Div("Les champs * sont obligatoires.",
                            className="alert alert-warning"), no_update
        enseignant = (ens_dropdown or ens_libre or "").strip() or None
        db = get_session()
        try:
            if edit_id:
                c = db.query(Course).filter_by(id=edit_id).first()
                if not c:
                    return html.Div("Cours introuvable.", className="alert alert-danger"), no_update
            else:
                existing = db.query(Course).filter_by(code=code.strip().upper()).first()
                if existing and existing.is_active:
                    return html.Div(f"Code {code.upper()} déjà utilisé.",
                                    className="alert alert-danger"), no_update
                c = Course()
                db.add(c)
            c.code = code.strip().upper()
            c.libelle = libelle.strip()
            c.volume_horaire = float(volume)
            c.coefficient = float(coef) if coef else 1.0
            c.enseignant = enseignant
            c.semestre = semestre or None
            c.description = description.strip() if description else None
            c.is_active = True
            db.commit()
        except Exception as e:
            db.rollback()
            return html.Div(f"Erreur : {str(e)}", className="alert alert-danger"), no_update
        finally:
            db.close()
        return html.Div("Cours enregistré.", className="alert alert-success"), build_grid(get_all_courses())

    # Demande confirmation avant suppression
    @app.callback(
        Output("course-confirm-delete", "style"),
        Output("course-confirm-delete-msg", "children"),
        Output("course-to-delete", "data"),
        Input({"type": "course-delete-btn", "index": ALL}, "n_clicks"),
        Input("course-delete-confirm-cancel", "n_clicks"),
        prevent_initial_call=True,
    )
    def ask_delete_course(delete_clicks, cancel):
        triggered = ctx.triggered_id
        if triggered == "course-delete-confirm-cancel":
            return {"display": "none"}, no_update, no_update
        if isinstance(triggered, dict) and triggered.get("type") == "course-delete-btn":
            if not any(delete_clicks):
                return {"display": "none"}, no_update, no_update
            cid = triggered["index"]
            db = get_session()
            try:
                c = db.query(Course).filter_by(id=cid).first()
                msg = f'Supprimer le cours "{c.libelle}" ({c.code}) ? Cette action est irréversible.' if c else "Supprimer ce cours ?"
            finally:
                db.close()
            return {"display": "flex"}, msg, cid
        return {"display": "none"}, no_update, no_update

    # Confirme la suppression
    @app.callback(
        Output("courses-grid", "children", allow_duplicate=True),
        Output("course-confirm-delete", "style", allow_duplicate=True),
        Output("course-action-msg", "children"),
        Input("course-delete-confirm-ok", "n_clicks"),
        State("course-to-delete", "data"),
        prevent_initial_call=True,
    )
    def confirm_delete_course(n, course_id):
        if not course_id:
            return no_update, {"display": "none"}, no_update
        db = get_session()
        try:
            c = db.query(Course).filter_by(id=course_id).first()
            if c:
                c.is_active = False
                db.commit()
        finally:
            db.close()
        return (build_grid(get_all_courses()), {"display": "none"},
                html.Div("Cours supprimé.", className="alert alert-success",
                         style={"marginTop": "12px"}))

    # Affiche le détail
    @app.callback(
        Output("course-detail-container", "children"),
        Input({"type": "course-view-btn", "index": ALL}, "n_clicks"),
        prevent_initial_call=True,
    )
    def show_course_detail(n_clicks_list):
        if not any(n_clicks_list):
            return no_update
        triggered = ctx.triggered_id
        if triggered and "index" in triggered:
            return course_detail_panel(triggered["index"])
        return no_update

    # Recherche
    @app.callback(
        Output("courses-grid", "children", allow_duplicate=True),
        Input("course-search", "value"),
        prevent_initial_call=True,
    )
    def search_courses(search):
        return build_grid(get_all_courses(search=search or ""))
