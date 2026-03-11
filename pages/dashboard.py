"""
Tableau de bord principal : KPIs, graphiques de synthèse,
annonces récentes, progression des cours.
"""

from dash import html, dcc, Input, Output, callback
import plotly.graph_objects as go
import plotly.express as px
from datetime import date, timedelta
import pandas as pd

from components import main_layout, page_header, kpi_card, progress_bar, svg_icon, empty_state
from models import get_session, Student, Course, Session, Attendance, Grade
from utils.helpers import get_class_stats, get_course_progress


def get_attendance_trend():
    """Calcule le taux de présence par semaine sur les 8 dernières semaines."""
    db = get_session()
    try:
        today = date.today()
        weeks = []
        for i in range(7, -1, -1):
            week_start = today - timedelta(days=today.weekday() + 7 * i)
            week_end = week_start + timedelta(days=6)
            label = week_start.strftime("%d/%m")

            sessions = db.query(Session).filter(
                Session.date >= week_start,
                Session.date <= week_end
            ).all()

            if not sessions:
                weeks.append({"semaine": label, "taux": None})
                continue

            session_ids = [s.id for s in sessions]
            total_att = db.query(Attendance).filter(
                Attendance.session_id.in_(session_ids)
            ).count()
            absences = db.query(Attendance).filter(
                Attendance.session_id.in_(session_ids),
                Attendance.statut == "absent"
            ).count()

            taux = round((1 - absences / total_att) * 100, 1) if total_att > 0 else None
            weeks.append({"semaine": label, "taux": taux})

        return weeks
    finally:
        db.close()


def get_grades_distribution():
    """Distribution des notes par tranches."""
    db = get_session()
    try:
        grades = db.query(Grade.note).filter(Grade.note.isnot(None)).all()
        notes = [g[0] for g in grades]
        if not notes:
            return []
        tranches = [
            ("< 10", sum(1 for n in notes if n < 10)),
            ("10–12", sum(1 for n in notes if 10 <= n < 12)),
            ("12–14", sum(1 for n in notes if 12 <= n < 14)),
            ("14–16", sum(1 for n in notes if 14 <= n < 16)),
            ("≥ 16", sum(1 for n in notes if n >= 16)),
        ]
        return tranches
    finally:
        db.close()


def get_top_absents(limit=5):
    """Récupère les étudiants avec le plus d'absences."""
    db = get_session()
    try:
        from sqlalchemy import func
        result = (
            db.query(Student, func.count(Attendance.id).label("nb_absences"))
            .join(Attendance, Attendance.student_id == Student.id)
            .filter(Attendance.statut == "absent")
            .group_by(Student.id)
            .order_by(func.count(Attendance.id).desc())
            .limit(limit)
            .all()
        )
        return [
            {"nom": f"{s.prenom} {s.nom}", "absences": nb, "classe": s.classe or ""}
            for s, nb in result
        ]
    finally:
        db.close()


def attendance_chart(data):
    semaines = [d["semaine"] for d in data]
    taux = [d["taux"] for d in data]
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=semaines, y=taux,
        mode="lines+markers",
        line=dict(color="#1E3A5F", width=2.5),
        marker=dict(size=7, color="#1E3A5F"),
        fill="tozeroy",
        fillcolor="rgba(30,58,95,0.08)",
        name="Taux de présence",
        hovertemplate="%{x}: %{y:.1f}%<extra></extra>",
    ))
    fig.update_layout(
        margin=dict(l=0, r=0, t=8, b=0),
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        xaxis=dict(showgrid=False, showline=False, tickfont=dict(size=11)),
        yaxis=dict(showgrid=True, gridcolor="rgba(0,0,0,0.05)", range=[0, 105],
                   ticksuffix="%", tickfont=dict(size=11)),
        height=200,
        showlegend=False,
    )
    return fig


def grades_chart(data):
    labels = [d[0] for d in data]
    values = [d[1] for d in data]
    colors = ["#C0392B", "#E8A020", "#2471A3", "#2D6A4F", "#1E3A5F"]
    fig = go.Figure(go.Bar(
        x=labels, y=values,
        marker_color=colors,
        hovertemplate="%{x}: %{y} étudiant(s)<extra></extra>",
    ))
    fig.update_layout(
        margin=dict(l=0, r=0, t=8, b=0),
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        xaxis=dict(showgrid=False),
        yaxis=dict(showgrid=True, gridcolor="rgba(0,0,0,0.05)"),
        height=200,
        showlegend=False,
    )
    return fig


def layout(user=None):
    stats = get_class_stats()

    db = get_session()
    courses = db.query(Course).filter_by(is_active=True).all()
    db.close()

    course_progress = [get_course_progress(c.id) for c in courses[:6]]
    attendance_data = get_attendance_trend()
    grades_data = get_grades_distribution()
    top_absents = get_top_absents()

    kpi_row = html.Div([
        kpi_card(stats.get("nb_students", 0), "Étudiants inscrits", "students", "blue"),
        kpi_card(stats.get("nb_courses", 0), "Cours actifs", "courses", "green"),
        kpi_card(stats.get("nb_sessions", 0), "Séances effectuées", "sessions", "orange"),
        kpi_card(
            f"{stats.get('moyenne_globale', 'N/A')}",
            "Moyenne générale /20",
            "grades",
            "info",
        ),
    ], className="kpi-grid")

    progress_rows = []
    for cp in course_progress:
        if not cp:
            continue
        pct = cp.get("pourcentage", 0)
        progress_rows.append(
            html.Div([
                html.Div([
                    html.Div([
                        html.Span(cp["code"], className="badge badge-primary",
                                  style={"fontSize": "11px"}),
                        html.Span(cp["libelle"],
                                  style={"fontSize": "13px", "fontWeight": "500",
                                         "color": "var(--text-primary)"}),
                    ], style={"display": "flex", "alignItems": "center", "gap": "8px",
                               "flexWrap": "wrap"}),
                    html.Span(f"{cp['heures_effectuees']:.0f}h / {cp['heures_prevues']:.0f}h",
                              style={"fontSize": "12px", "color": "var(--text-secondary)",
                                     "whiteSpace": "nowrap"}),
                ], style={"display": "flex", "alignItems": "center",
                           "justifyContent": "space-between", "marginBottom": "6px",
                           "gap": "8px"}),
                progress_bar(pct),
            ], style={"marginBottom": "16px"})
        )

    absent_rows = []
    for a in top_absents:
        absent_rows.append(
            html.Tr([
                html.Td(a["nom"], style={"fontWeight": "500"}),
                html.Td(a["classe"]),
                html.Td(
                    html.Span(str(a["absences"]), className="badge badge-danger"),
                    style={"textAlign": "center"},
                ),
            ])
        )

    content = html.Div([
        page_header(
            "Tableau de bord",
            f"Vue d'ensemble — {date.today().strftime('%d %B %Y')}",
        ),
        kpi_row,

        html.Div([
            # Colonne gauche
            html.Div([
                html.Div([
                    html.Div([
                        html.Div(
                            [svg_icon("chart", 18), html.Span("Taux de présence hebdomadaire")],
                            className="card-title",
                        ),
                    ], className="card-header"),
                    html.Div(
                        dcc.Graph(
                            figure=attendance_chart(attendance_data),
                            config={"displayModeBar": False},
                        ),
                        className="card-body",
                        style={"padding": "12px 16px"},
                    ),
                ], className="card", style={"marginBottom": "16px"}),

                html.Div([
                    html.Div([
                        html.Div(
                            [svg_icon("grades", 18), html.Span("Distribution des notes")],
                            className="card-title",
                        ),
                    ], className="card-header"),
                    html.Div(
                        dcc.Graph(
                            figure=grades_chart(grades_data),
                            config={"displayModeBar": False},
                        ) if grades_data else empty_state(
                            "Aucune note enregistrée", icon_name="grades"
                        ),
                        className="card-body",
                        style={"padding": "12px 16px"},
                    ),
                ], className="card"),
            ], style={"flex": "1.5", "minWidth": "300px"}),

            # Colonne droite
            html.Div([
                html.Div([
                    html.Div([
                        html.Div(
                            [svg_icon("courses", 18), html.Span("Progression des cours")],
                            className="card-title",
                        ),
                    ], className="card-header"),
                    html.Div(
                        progress_rows if progress_rows else empty_state(
                            "Aucun cours", icon_name="courses"
                        ),
                        className="card-body",
                    ),
                ], className="card", style={"marginBottom": "16px"}),

                html.Div([
                    html.Div([
                        html.Div(
                            [svg_icon("bell", 18), html.Span("Absences fréquentes")],
                            className="card-title",
                        ),
                    ], className="card-header"),
                    html.Div(
                        html.Div(
                            html.Table([
                                html.Thead(html.Tr([
                                    html.Th("Étudiant"),
                                    html.Th("Classe"),
                                    html.Th("Absences", style={"textAlign": "center"}),
                                ])),
                                html.Tbody(absent_rows),
                            ], className="sga-table"),
                            className="table-wrap",
                        ) if absent_rows else empty_state("Aucune absence", icon_name="check"),
                        className="card-body",
                        style={"padding": "0 0 8px 0"},
                    ),
                ], className="card"),
            ], style={"flex": "1", "minWidth": "260px"}),
        ], style={"display": "flex", "gap": "16px", "flexWrap": "wrap"}),
    ])

    return main_layout(
        content=content,
        breadcrumbs=[("Tableau de bord",)],
        active_page="dashboard",
        user=user,
    )
