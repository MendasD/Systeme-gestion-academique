"""
Page Notes : saisie manuelle, téléchargement template Excel,
upload fichier notes, tableau récapitulatif.
"""

import base64
from dash import html, dcc, Input, Output, State, callback, no_update, ctx

from components import main_layout, page_header, svg_icon, badge, empty_state
from models import get_session as get_db, Student, Course, Grade
from utils.helpers import generate_grade_template, import_grades_from_excel


def get_courses_options():
    db = get_db()
    try:
        courses = db.query(Course).filter_by(is_active=True).order_by(Course.code).all()
        return [{"label": f"{c.code} — {c.libelle}", "value": c.id} for c in courses]
    finally:
        db.close()


def get_grades_table(course_id=None):
    """Retourne les notes sous forme de tableau."""
    db = get_db()
    try:
        q = db.query(Grade).join(Student).join(Course)
        if course_id:
            q = q.filter(Grade.course_id == course_id)
        grades = q.order_by(Student.nom, Course.code).all()

        if not grades:
            return empty_state("Aucune note enregistrée pour ce cours", icon_name="grades")

        rows = []
        for g in grades:
            note = g.note
            cls = ""
            appreciation = "—"
            if note is not None:
                if note >= 16:
                    cls = "note-excellent"
                    appreciation = "Très Bien"
                elif note >= 14:
                    cls = "note-excellent"
                    appreciation = "Bien"
                elif note >= 12:
                    cls = ""
                    appreciation = "Assez Bien"
                elif note >= 10:
                    cls = "note-passable"
                    appreciation = "Passable"
                else:
                    cls = "note-insuffisant"
                    appreciation = "Insuffisant"

            rows.append(html.Tr([
                html.Td(g.student.matricule,
                        style={"fontFamily": "var(--font-mono)", "fontSize": "12px"}),
                html.Td(f"{g.student.nom} {g.student.prenom}", style={"fontWeight": "500"}),
                html.Td(html.Span(g.course.code, className="badge badge-primary")),
                html.Td(
                    html.Span(f"{note:.2f}" if note is not None else "—", className=cls),
                    style={"textAlign": "center", "fontWeight": "600"},
                ),
                html.Td(appreciation, style={"color": "var(--text-secondary)", "fontSize": "12px"}),
                html.Td(g.type_evaluation or "—"),
                html.Td(
                    g.date_evaluation.strftime("%d/%m/%Y") if g.date_evaluation else "—",
                    style={"color": "var(--text-secondary)", "fontSize": "12px"},
                ),
            ]))

        return html.Div(
            html.Table([
                html.Thead(html.Tr([
                    html.Th("Matricule"),
                    html.Th("Étudiant"),
                    html.Th("Cours"),
                    html.Th("Note /20", style={"textAlign": "center"}),
                    html.Th("Appréciation"),
                    html.Th("Type"),
                    html.Th("Date"),
                ])),
                html.Tbody(rows),
            ], className="sga-table"),
            className="table-wrap",
        )
    finally:
        db.close()


def manual_grade_form():
    """Formulaire de saisie manuelle d'une note."""
    db = get_db()
    try:
        courses = db.query(Course).filter_by(is_active=True).order_by(Course.code).all()
        students = db.query(Student).filter_by(is_active=True).order_by(Student.nom).all()

        course_opts = [{"label": f"{c.code} — {c.libelle}", "value": c.id} for c in courses]
        student_opts = [
            {"label": f"{s.nom} {s.prenom} ({s.matricule})", "value": s.id}
            for s in students
        ]
    finally:
        db.close()

    return html.Div([
        html.Div([
            html.Div([svg_icon("grades", 18), html.Span("Saisie manuelle")], className="card-title"),
        ], className="card-header"),
        html.Div([
            html.Div([
                html.Label("Étudiant *", className="form-label"),
                dcc.Dropdown(id="g-student", options=student_opts,
                             placeholder="Sélectionner un étudiant", clearable=False),
            ], className="form-group"),
            html.Div([
                html.Label("Cours *", className="form-label"),
                dcc.Dropdown(id="g-course", options=course_opts,
                             placeholder="Sélectionner un cours", clearable=False),
            ], className="form-group"),
            html.Div([
                html.Div([
                    html.Label("Note /20 *", className="form-label"),
                    dcc.Input(id="g-note", type="number", min=0, max=20, step=0.25,
                              className="form-control", placeholder="Ex: 14.5"),
                ], className="form-group"),
                html.Div([
                    html.Label("Type *", className="form-label"),
                    dcc.Dropdown(id="g-type",
                                 options=[
                                     {"label": "Devoir", "value": "devoir"},
                                     {"label": "Examen", "value": "examen"},
                                     {"label": "Rattrapage", "value": "rattrapage"},
                                 ],
                                 value="examen", clearable=False),
                ], className="form-group"),
            ], className="form-grid"),
            html.Div([
                html.Label("Commentaire", className="form-label"),
                dcc.Textarea(id="g-comment", className="form-control", rows=2),
            ], className="form-group"),
            html.Div(id="grade-manual-msg"),
            html.Button(
                [svg_icon("check", 15), html.Span("Enregistrer")],
                id="grade-manual-save", className="btn btn-primary",
                style={"width": "100%", "marginTop": "8px", "justifyContent": "center"},
                n_clicks=0,
            ),
        ], className="card-body"),
    ], className="card")


def excel_workflow_panel():
    """Workflow téléchargement template / upload notes."""
    return html.Div([
        html.Div([
            html.Div([svg_icon("upload", 18), html.Span("Import Excel des notes")],
                     className="card-title"),
        ], className="card-header"),
        html.Div([
            html.P("Workflow en 3 étapes :",
                   style={"fontWeight": "600", "color": "var(--text-secondary)",
                          "marginBottom": "16px", "fontSize": "13px"}),

            html.Div([
                html.Div([
                    html.Div("1", style={
                        "width": "28px", "height": "28px", "borderRadius": "50%",
                        "background": "var(--primary)", "color": "white",
                        "display": "flex", "alignItems": "center", "justifyContent": "center",
                        "fontWeight": "700", "fontSize": "13px", "flexShrink": "0",
                    }),
                    html.Div([
                        html.P("Télécharger le template",
                               style={"fontWeight": "600", "marginBottom": "8px",
                                      "fontSize": "13px"}),
                        dcc.Dropdown(
                            id="template-course-select",
                            options=get_courses_options(),
                            placeholder="Sélectionner un cours",
                            clearable=False,
                            style={"marginBottom": "8px"},
                        ),
                        html.A(
                            [svg_icon("download", 14), html.Span("Télécharger le template")],
                            id="download-template-btn",
                            className="btn btn-outline btn-sm",
                            href="#",
                        ),
                        dcc.Download(id="download-template"),
                    ], style={"flex": "1"}),
                ], style={"display": "flex", "gap": "12px", "alignItems": "flex-start",
                           "padding": "16px", "background": "var(--primary-ultra-light)",
                           "borderRadius": "var(--radius-sm)", "marginBottom": "10px"}),

                html.Div([
                    html.Div("2", style={
                        "width": "28px", "height": "28px", "borderRadius": "50%",
                        "background": "var(--text-muted)", "color": "white",
                        "display": "flex", "alignItems": "center", "justifyContent": "center",
                        "fontWeight": "700", "fontSize": "13px", "flexShrink": "0",
                    }),
                    html.Div([
                        html.P("Remplir les notes dans le fichier Excel",
                               style={"fontWeight": "600", "fontSize": "13px",
                                      "color": "var(--text-secondary)"}),
                        html.P("Colonne 'Note /20' — valeurs entre 0 et 20",
                               style={"fontSize": "12px", "color": "var(--text-muted)"}),
                    ], style={"flex": "1"}),
                ], style={"display": "flex", "gap": "12px", "alignItems": "flex-start",
                           "padding": "16px", "marginBottom": "10px"}),

                html.Div([
                    html.Div("3", style={
                        "width": "28px", "height": "28px", "borderRadius": "50%",
                        "background": "var(--primary)", "color": "white",
                        "display": "flex", "alignItems": "center", "justifyContent": "center",
                        "fontWeight": "700", "fontSize": "13px", "flexShrink": "0",
                    }),
                    html.Div([
                        html.P("Uploader le fichier rempli",
                               style={"fontWeight": "600", "marginBottom": "8px",
                                      "fontSize": "13px"}),
                        dcc.Upload(
                            id="upload-grades",
                            children=html.Div([
                                svg_icon("upload", 18),
                                html.Span("Glissez-déposez ou cliquez pour sélectionner"),
                            ], style={"display": "flex", "flexDirection": "column",
                                       "alignItems": "center", "gap": "8px",
                                       "padding": "20px", "color": "var(--text-secondary)"}),
                            style={
                                "border": "2px dashed var(--border)",
                                "borderRadius": "var(--radius-sm)",
                                "cursor": "pointer",
                                "transition": "border-color 0.2s",
                            },
                            accept=".xlsx",
                        ),
                        html.Div(id="upload-grades-msg", style={"marginTop": "10px"}),
                    ], style={"flex": "1"}),
                ], style={"display": "flex", "gap": "12px", "alignItems": "flex-start",
                           "padding": "16px", "background": "var(--primary-ultra-light)",
                           "borderRadius": "var(--radius-sm)"}),
            ]),
        ], className="card-body"),
    ], className="card")


def layout(user=None):
    course_opts = get_courses_options()

    content = html.Div([
        page_header("Notes & Évaluations", "Gestion des notes et bulletins"),

        html.Div([
            html.Div([
                manual_grade_form(),
                html.Div(style={"height": "16px"}),
                excel_workflow_panel(),
            ], style={"flex": "1", "minWidth": "300px"}),

            html.Div([
                html.Div([
                    html.Div([
                        html.Div([svg_icon("grades", 18), html.Span("Tableau des notes")],
                                 className="card-title"),
                        dcc.Dropdown(
                            id="grades-filter-course",
                            options=[{"label": "Tous les cours", "value": ""}] + course_opts,
                            value="",
                            clearable=False,
                            style={"minWidth": "200px"},
                        ),
                    ], className="card-header"),
                    html.Div(
                        id="grades-table-container",
                        children=get_grades_table(),
                        className="card-body",
                        style={"padding": "0 0 8px"},
                    ),
                ], className="card"),
            ], style={"flex": "2", "minWidth": "340px"}),
        ], style={"display": "flex", "gap": "16px", "flexWrap": "wrap"}),
    ])

    return main_layout(
        content=content,
        breadcrumbs=[("Notes",)],
        active_page="grades",
        user=user,
    )


def register_callbacks(app):

    @app.callback(
        Output("download-template", "data"),
        Input("download-template-btn", "n_clicks"),
        State("template-course-select", "value"),
        prevent_initial_call=True,
    )
    def download_template(n, course_id):
        if not course_id:
            return no_update
        file_bytes = generate_grade_template(course_id)
        db = get_db()
        try:
            course = db.query(Course).filter_by(id=course_id).first()
            filename = f"notes_{course.code if course else course_id}.xlsx"
        finally:
            db.close()
        return dcc.send_bytes(file_bytes, filename=filename)

    @app.callback(
        Output("upload-grades-msg", "children"),
        Output("grades-table-container", "children", allow_duplicate=True),
        Input("upload-grades", "contents"),
        State("upload-grades", "filename"),
        prevent_initial_call=True,
    )
    def upload_grades(contents, filename):
        if not contents:
            return no_update, no_update
        content_type, content_string = contents.split(",")
        decoded = base64.b64decode(content_string)
        count, errors = import_grades_from_excel(decoded)

        if errors:
            msgs = [html.Li(e) for e in errors[:5]]
            msg = html.Div([
                html.Div(f"{count} notes importées avec {len(errors)} erreur(s) :",
                         className="alert alert-warning"),
                html.Ul(msgs, style={"fontSize": "12px", "marginTop": "6px"}),
            ])
        else:
            msg = html.Div(f"{count} notes importées avec succès.",
                           className="alert alert-success")

        return msg, get_grades_table()

    @app.callback(
        Output("grade-manual-msg", "children"),
        Output("grades-table-container", "children"),
        Input("grade-manual-save", "n_clicks"),
        State("g-student", "value"),
        State("g-course", "value"),
        State("g-note", "value"),
        State("g-type", "value"),
        State("g-comment", "value"),
        prevent_initial_call=True,
    )
    def save_manual_grade(n, student_id, course_id, note, type_eval, comment):
        if not all([student_id, course_id, note is not None, type_eval]):
            return html.Div("Tous les champs * sont obligatoires.",
                            className="alert alert-warning"), no_update
        if not (0 <= float(note) <= 20):
            return html.Div("La note doit être entre 0 et 20.",
                            className="alert alert-danger"), no_update

        db = get_db()
        try:
            from datetime import date
            existing = db.query(Grade).filter_by(
                student_id=student_id, course_id=course_id, type_evaluation=type_eval
            ).first()
            if existing:
                existing.note = float(note)
                existing.commentaire = comment or ""
            else:
                db.add(Grade(
                    student_id=student_id,
                    course_id=course_id,
                    note=float(note),
                    type_evaluation=type_eval,
                    date_evaluation=date.today(),
                    commentaire=comment or "",
                ))
            db.commit()
        except Exception as e:
            db.rollback()
            return html.Div(f"Erreur : {str(e)}", className="alert alert-danger"), no_update
        finally:
            db.close()

        return html.Div("Note enregistrée.", className="alert alert-success"), get_grades_table()

    @app.callback(
        Output("grades-table-container", "children", allow_duplicate=True),
        Input("grades-filter-course", "value"),
        prevent_initial_call=True,
    )
    def filter_grades(course_id):
        return get_grades_table(course_id=course_id if course_id else None)
