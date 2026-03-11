"""
Page Séances : enregistrement, appel numérique, historique.
"""

from dash import html, dcc, Input, Output, State, no_update, ctx
from datetime import date, datetime

from components import main_layout, page_header, svg_icon, badge, empty_state
from models import get_session as get_db, Course, Session as CourseSession, Student, Attendance


def get_courses_options():
    db = get_db()
    try:
        courses = db.query(Course).filter_by(is_active=True).order_by(Course.code).all()
        return [{"label": f"{c.code} — {c.libelle}", "value": c.id} for c in courses]
    finally:
        db.close()


def get_sessions_history(course_id=None):
    db = get_db()
    try:
        q = db.query(CourseSession)
        if course_id:
            q = q.filter_by(course_id=int(course_id))
        sessions = q.order_by(CourseSession.date.desc()).limit(50).all()
        result = []
        for s in sessions:
            try:
                absents = db.query(Attendance).filter_by(session_id=s.id, statut="absent").count()
                total_att = db.query(Attendance).filter_by(session_id=s.id).count()
                result.append({
                    "id": s.id,
                    "course_code": s.course.code if s.course else "—",
                    "date": s.date.strftime("%d/%m/%Y") if s.date else "—",
                    "duree": s.duree,
                    "theme": (s.theme or "—")[:60] + ("…" if s.theme and len(s.theme) > 60 else ""),
                    "salle": s.salle or "—",
                    "absents": absents,
                    "total": total_att,
                })
            except Exception:
                continue
        return result
    finally:
        db.close()


def get_students_checklist():
    db = get_db()
    try:
        students = db.query(Student).filter_by(is_active=True).order_by(Student.nom).all()
        return [
            {"label": f"{s.nom} {s.prenom} ({s.matricule})", "value": s.id}
            for s in students
        ]
    finally:
        db.close()


def sessions_history_table(sessions):
    if not sessions:
        return empty_state("Aucune séance enregistrée", icon_name="sessions")
    rows = []
    for s in sessions:
        taux_abs = round(s["absents"] / s["total"] * 100) if s["total"] > 0 else 0
        rows.append(html.Tr([
            html.Td(s["date"], style={"fontWeight": "500", "whiteSpace": "nowrap"}),
            html.Td(html.Span(s["course_code"], className="badge badge-primary")),
            html.Td(s["theme"], style={"fontSize": "12px", "color": "var(--text-secondary)"}),
            html.Td(f"{s['duree']}h", style={"textAlign": "center", "whiteSpace": "nowrap"}),
            html.Td(s["salle"]),
            html.Td(
                html.Span(
                    f"{s['absents']} / {s['total']}",
                    className=f"badge badge-{'danger' if taux_abs > 30 else 'success'}",
                ),
                style={"textAlign": "center"},
            ),
        ]))
    return html.Div(
        html.Table([
            html.Thead(html.Tr([
                html.Th("Date"), html.Th("Cours"), html.Th("Thème"),
                html.Th("Durée", style={"textAlign": "center"}), html.Th("Salle"),
                html.Th("Absences", style={"textAlign": "center"}),
            ])),
            html.Tbody(rows),
        ], className="sga-table"),
        className="table-wrap",
    )


def layout(user=None):
    course_opts = get_courses_options()
    sessions = get_sessions_history()
    student_opts = get_students_checklist()

    content = html.Div([
        page_header("Séances", "Cahier de texte et gestion des présences"),

        html.Div([
            # Formulaire de saisie
            html.Div([
                html.Div([
                    html.Div([svg_icon("sessions", 18), html.Span("Enregistrer une séance")],
                             className="card-title"),
                ], className="card-header"),
                html.Div([
                    html.Div([
                        html.Label("Cours *", className="form-label"),
                        dcc.Dropdown(id="sess-course", options=course_opts,
                                     placeholder="Sélectionner un cours", clearable=False),
                    ], className="form-group"),

                    html.Div([
                        html.Div([
                            html.Label("Date *", className="form-label"),
                            # type="text" pour éviter les incompatibilités
                            dcc.Input(id="sess-date", type="text",
                                      value=date.today().strftime("%d/%m/%Y"),
                                      className="form-control",
                                      placeholder="JJ/MM/AAAA"),
                        ], className="form-group"),
                        html.Div([
                            html.Label("Durée (h) *", className="form-label"),
                            dcc.Input(id="sess-duree", type="number", value=2,
                                      min=0.5, step=0.5, className="form-control"),
                        ], className="form-group"),
                        html.Div([
                            html.Label("Salle", className="form-label"),
                            dcc.Input(id="sess-salle", placeholder="Amphi A",
                                      className="form-control"),
                        ], className="form-group"),
                    ], className="form-grid"),

                    html.Div([
                        html.Label("Thème / Contenu *", className="form-label"),
                        dcc.Textarea(id="sess-theme",
                                     placeholder="Contenu pédagogique de cette séance...",
                                     className="form-control", rows=3),
                    ], className="form-group"),

                    html.Div([
                        html.Label("Observations", className="form-label"),
                        dcc.Textarea(id="sess-obs", className="form-control", rows=2),
                    ], className="form-group"),

                    html.Hr(style={"border": "none", "borderTop": "1px solid var(--border)",
                                   "margin": "4px 0 16px"}),

                    html.Div([
                        html.H4([svg_icon("attendance", 15), html.Span("Appel — Absents")],
                                style={"fontSize": "13px", "fontWeight": "600",
                                       "display": "flex", "alignItems": "center", "gap": "6px",
                                       "color": "var(--text-secondary)", "marginBottom": "8px"}),
                        html.P("Cochez les étudiants absents :",
                               style={"fontSize": "12px", "color": "var(--text-muted)",
                                      "marginBottom": "8px"}),
                        html.Div(
                            dcc.Checklist(
                                id="sess-absents",
                                options=student_opts,
                                value=[],
                                className="dash-checklist",
                                labelStyle={"display": "flex"},
                            ),
                            style={"maxHeight": "220px", "overflowY": "auto",
                                   "border": "1px solid var(--border)",
                                   "borderRadius": "var(--radius-sm)", "padding": "6px"},
                        ),
                    ]),

                    html.Div(id="session-form-msg", style={"marginTop": "12px"}),

                    html.Button(
                        [svg_icon("check", 15), html.Span("Enregistrer la séance")],
                        id="session-save-btn", className="btn btn-primary",
                        style={"width": "100%", "marginTop": "14px", "justifyContent": "center"},
                        n_clicks=0,
                    ),
                ], className="card-body"),
            ], className="card", style={"flex": "1", "minWidth": "320px"}),

            # Historique
            html.Div([
                html.Div([
                    html.Div([
                        html.Div([svg_icon("sessions", 18), html.Span("Historique")],
                                 className="card-title"),
                        dcc.Dropdown(
                            id="hist-course-filter",
                            options=[{"label": "Tous les cours", "value": ""}] + course_opts,
                            value="", clearable=False,
                            style={"minWidth": "180px", "fontSize": "12px"},
                        ),
                    ], className="card-header"),
                    html.Div(
                        id="sessions-history-container",
                        children=sessions_history_table(sessions),
                        style={"padding": "0 0 8px"},
                    ),
                ], className="card"),
            ], style={"flex": "2", "minWidth": "320px"}),
        ], style={"display": "flex", "gap": "16px", "flexWrap": "wrap"}),
    ])

    return main_layout(content=content, breadcrumbs=[("Séances",)],
                       active_page="sessions", user=user)


def register_callbacks(app):

    @app.callback(
        Output("session-form-msg", "children"),
        Output("sessions-history-container", "children"),
        Input("session-save-btn", "n_clicks"),
        State("sess-course", "value"),
        State("sess-date", "value"),
        State("sess-duree", "value"),
        State("sess-theme", "value"),
        State("sess-salle", "value"),
        State("sess-obs", "value"),
        State("sess-absents", "value"),
        prevent_initial_call=True,
    )
    def save_session(n, course_id, sess_date, duree, theme, salle, obs, absents):
        if not all([course_id, sess_date, duree, theme]):
            return html.Div("Veuillez remplir tous les champs obligatoires (*)",
                            className="alert alert-warning"), no_update

        db = get_db()
        try:
            # Accepte JJ/MM/AAAA ou AAAA-MM-JJ
            session_date = None
            for fmt in ("%d/%m/%Y", "%Y-%m-%d"):
                try:
                    session_date = datetime.strptime(sess_date.strip(), fmt).date()
                    break
                except ValueError:
                    continue
            if not session_date:
                return html.Div("Format de date invalide. Utilisez JJ/MM/AAAA.",
                                className="alert alert-warning"), no_update

            session = CourseSession(
                course_id=int(course_id),
                date=session_date,
                duree=float(duree),
                theme=theme.strip(),
                salle=salle.strip() if salle else None,
                observations=obs.strip() if obs else None,
            )
            db.add(session)
            db.flush()

            students = db.query(Student).filter_by(is_active=True).all()
            absent_ids = set(absents or [])
            for student in students:
                db.add(Attendance(
                    session_id=session.id,
                    student_id=student.id,
                    statut="absent" if student.id in absent_ids else "present",
                ))
            db.commit()
        except Exception as e:
            db.rollback()
            return html.Div(f"Erreur : {str(e)}", className="alert alert-danger"), no_update
        finally:
            db.close()

        return (
            html.Div("Séance enregistrée avec succès.", className="alert alert-success"),
            sessions_history_table(get_sessions_history()),
        )

    @app.callback(
        Output("sessions-history-container", "children", allow_duplicate=True),
        Input("hist-course-filter", "value"),
        prevent_initial_call=True,
    )
    def filter_history(course_id):
        return sessions_history_table(
            get_sessions_history(course_id=course_id if course_id else None)
        )
