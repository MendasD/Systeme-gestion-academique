"""
Page Analyses : graphiques Plotly avancés, statistiques détaillées.
"""

from dash import html, dcc, Input, Output, callback
import plotly.graph_objects as go
import plotly.express as px
from sqlalchemy import func

from components import main_layout, page_header, svg_icon, empty_state
from models import get_session as get_db, Student, Course, Grade, Attendance, Session as CourseSession


CHART_LAYOUT = dict(
    margin=dict(l=10, r=10, t=30, b=10),
    plot_bgcolor="rgba(0,0,0,0)",
    paper_bgcolor="rgba(0,0,0,0)",
    font=dict(family="DM Sans, sans-serif", size=12),
    showlegend=True,
    legend=dict(orientation="h", yanchor="bottom", y=-0.25),
)

COLORS = ["#1E3A5F", "#2D6A4F", "#E8A020", "#C0392B", "#2471A3", "#7B2D8B", "#1ABC9C"]


def get_notes_by_course():
    """Moyennes par cours."""
    db = get_db()
    try:
        result = (
            db.query(Course.code, Course.libelle, func.avg(Grade.note).label("moyenne"))
            .join(Grade, Grade.course_id == Course.id)
            .filter(Grade.note.isnot(None))
            .group_by(Course.id)
            .order_by(func.avg(Grade.note).desc())
            .all()
        )
        return [(r.code, r.libelle, round(r.moyenne, 2)) for r in result]
    finally:
        db.close()


def get_notes_distribution():
    """Histogramme des notes."""
    db = get_db()
    try:
        notes = [g[0] for g in db.query(Grade.note).filter(Grade.note.isnot(None)).all()]
        return notes
    finally:
        db.close()


def get_absences_by_course():
    """Taux d'absences par cours."""
    db = get_db()
    try:
        result = (
            db.query(
                Course.code,
                func.count(Attendance.id).label("total"),
                func.sum(
                    (Attendance.statut == "absent").cast(db.bind.dialect.name == "sqlite"
                     and __import__('sqlalchemy').Integer or __import__('sqlalchemy').Integer)
                ).label("absences")
            )
            .join(CourseSession, CourseSession.course_id == Course.id)
            .join(Attendance, Attendance.session_id == CourseSession.id)
            .group_by(Course.id)
            .all()
        )
        return result
    finally:
        db.close()


def get_top_students(limit=10):
    """Top étudiants par moyenne."""
    db = get_db()
    try:
        result = (
            db.query(
                Student.nom,
                Student.prenom,
                Student.classe,
                func.avg(Grade.note).label("moyenne")
            )
            .join(Grade, Grade.student_id == Student.id)
            .filter(Grade.note.isnot(None))
            .group_by(Student.id)
            .order_by(func.avg(Grade.note).desc())
            .limit(limit)
            .all()
        )
        return [
            {"nom": f"{r.prenom} {r.nom}", "classe": r.classe or "", "moyenne": round(r.moyenne, 2)}
            for r in result
        ]
    finally:
        db.close()


def get_classe_stats():
    """Statistiques par classe."""
    db = get_db()
    try:
        classes = db.query(Student.classe).distinct().filter(
            Student.classe.isnot(None), Student.is_active == True
        ).all()
        result = []
        for (classe,) in classes:
            students = db.query(Student).filter_by(classe=classe, is_active=True).all()
            s_ids = [s.id for s in students]
            if not s_ids:
                continue
            grades = db.query(Grade.note).filter(
                Grade.student_id.in_(s_ids), Grade.note.isnot(None)
            ).all()
            notes = [g[0] for g in grades]
            moy = round(sum(notes) / len(notes), 2) if notes else 0
            result.append({"classe": classe, "nb": len(students), "moyenne": moy})
        return result
    finally:
        db.close()


def chart_notes_by_course(data):
    if not data:
        return go.Figure()
    codes = [d[0] for d in data]
    moyennes = [d[2] for d in data]
    colors = [
        "#2D6A4F" if m >= 14 else "#E8A020" if m >= 10 else "#C0392B"
        for m in moyennes
    ]
    fig = go.Figure(go.Bar(
        x=codes, y=moyennes,
        marker_color=colors,
        hovertemplate="<b>%{x}</b><br>Moyenne : %{y:.2f}/20<extra></extra>",
    ))
    fig.add_hline(y=10, line_dash="dot", line_color="rgba(192,57,43,0.5)",
                  annotation_text="Seuil 10/20")
    fig.update_layout(**CHART_LAYOUT, title="Moyennes par matière", height=300,
                      yaxis=dict(range=[0, 20], title="Moyenne /20"),
                      xaxis=dict(title="Matière"))
    return fig


def chart_notes_histogram(notes):
    if not notes:
        return go.Figure()
    fig = go.Figure(go.Histogram(
        x=notes,
        nbinsx=20,
        marker_color="#1E3A5F",
        opacity=0.8,
        hovertemplate="Notes %{x:.1f}: %{y} étudiant(s)<extra></extra>",
    ))
    fig.add_vline(x=10, line_dash="dot", line_color="rgba(192,57,43,0.6)",
                  annotation_text="Seuil")
    avg = sum(notes) / len(notes) if notes else 0
    fig.add_vline(x=avg, line_dash="dash", line_color="rgba(46,80,144,0.8)",
                  annotation_text=f"Moy. {avg:.1f}")
    fig.update_layout(**CHART_LAYOUT, title="Distribution des notes", height=300,
                      xaxis=dict(title="Note /20", range=[0, 20]),
                      yaxis=dict(title="Nombre d'étudiants"))
    return fig


def chart_classe_radar(stats):
    if not stats:
        return go.Figure()
    classes = [s["classe"] for s in stats]
    moyennes = [s["moyenne"] for s in stats]
    effectifs = [s["nb"] for s in stats]

    fig = go.Figure()
    fig.add_trace(go.Bar(
        name="Moyenne", x=classes, y=moyennes,
        marker_color=COLORS[:len(classes)],
        yaxis="y",
        hovertemplate="<b>%{x}</b><br>Moyenne : %{y:.2f}/20<extra></extra>",
    ))
    fig.add_trace(go.Scatter(
        name="Effectif", x=classes, y=effectifs,
        mode="lines+markers",
        marker=dict(size=8, color="#E8A020"),
        line=dict(color="#E8A020", width=2),
        yaxis="y2",
        hovertemplate="<b>%{x}</b><br>Effectif : %{y}<extra></extra>",
    ))
    fig.update_layout(
        **CHART_LAYOUT,
        title="Comparaison par classe",
        height=300,
        yaxis=dict(title="Moyenne /20", range=[0, 20]),
        yaxis2=dict(title="Effectif", overlaying="y", side="right"),
    )
    return fig


def top_students_table(students):
    if not students:
        return empty_state("Aucune donnée disponible", icon_name="students")

    rows = []
    for i, s in enumerate(students, 1):
        moy = s["moyenne"]
        medal = ""
        if i == 1:
            medal = "🥇"
        elif i == 2:
            medal = "🥈"
        elif i == 3:
            medal = "🥉"

        cls = "note-excellent" if moy >= 14 else ("note-passable" if moy >= 10 else "note-insuffisant")
        rows.append(html.Tr([
            html.Td(f"{i}. {medal}", style={"width": "40px", "color": "var(--text-muted)"}),
            html.Td(s["nom"], style={"fontWeight": "500"}),
            html.Td(s["classe"], style={"color": "var(--text-secondary)"}),
            html.Td(
                html.Span(f"{moy:.2f}", className=cls),
                style={"textAlign": "right", "fontWeight": "700"},
            ),
        ]))

    return html.Div(
        html.Table([
            html.Thead(html.Tr([
                html.Th("#"),
                html.Th("Étudiant"),
                html.Th("Classe"),
                html.Th("Moyenne", style={"textAlign": "right"}),
            ])),
            html.Tbody(rows),
        ], className="sga-table"),
        className="table-wrap",
    )


def layout(user=None):
    notes_by_course = get_notes_by_course()
    all_notes = get_notes_distribution()
    classe_stats = get_classe_stats()
    top_students = get_top_students()

    def card(title, icon_name, body, style=None):
        return html.Div([
            html.Div([
                html.Div([svg_icon(icon_name, 18), html.Span(title)], className="card-title"),
            ], className="card-header"),
            html.Div(body, className="card-body", style={"padding": "12px 16px"}),
        ], className="card", style=style or {})

    content = html.Div([
        page_header("Analyses & Statistiques", "Visualisations et indicateurs de performance"),

        html.Div([
            html.Div([
                card("Moyennes par matière", "chart",
                     dcc.Graph(figure=chart_notes_by_course(notes_by_course),
                               config={"displayModeBar": False})),
            ], style={"flex": "3", "minWidth": "300px"}),

            html.Div([
                card("Distribution des notes", "analytics",
                     dcc.Graph(figure=chart_notes_histogram(all_notes),
                               config={"displayModeBar": False})),
            ], style={"flex": "2", "minWidth": "280px"}),
        ], style={"display": "flex", "gap": "16px", "marginBottom": "16px", "flexWrap": "wrap"}),

        html.Div([
            html.Div([
                card("Comparaison par classe", "students",
                     dcc.Graph(figure=chart_classe_radar(classe_stats),
                               config={"displayModeBar": False})),
            ], style={"flex": "2", "minWidth": "300px"}),

            html.Div([
                html.Div([
                    html.Div([
                        html.Div([svg_icon("grades", 18), html.Span("Top 10 Étudiants")],
                                 className="card-title"),
                    ], className="card-header"),
                    html.Div(
                        top_students_table(top_students),
                        className="card-body",
                        style={"padding": "0 0 8px"},
                    ),
                ], className="card"),
            ], style={"flex": "1", "minWidth": "260px"}),
        ], style={"display": "flex", "gap": "16px", "flexWrap": "wrap"}),
    ])

    return main_layout(
        content=content,
        breadcrumbs=[("Analyses",)],
        active_page="analytics",
        user=user,
    )
