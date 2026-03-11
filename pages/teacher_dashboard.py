"""
Tableau de bord enseignant personnalisé.
Un enseignant ne voit que ses cours, ses étudiants et ses stats.
"""

from dash import html, dcc
import plotly.graph_objects as go
from datetime import date, timedelta

from components import main_layout, page_header, svg_icon, badge, progress_bar, empty_state
from models import get_session as get_db, Course, Session as CourseSession, Student, Attendance, Grade
from sqlalchemy import func


def get_teacher_data(teacher_name: str) -> dict:
    """Récupère toutes les données liées à un enseignant."""
    db = get_db()
    try:
        # Cours dont il est responsable
        courses = db.query(Course).filter(
            Course.enseignant == teacher_name,
            Course.is_active == True,
        ).all()

        course_ids = [c.id for c in courses]

        if not course_ids:
            return {
                "courses": [], "students": set(), "total_sessions": 0,
                "total_hours": 0, "total_absences": 0, "total_students": 0,
                "course_stats": [], "recent_sessions": [], "attendance_trend": [],
            }

        # Séances
        sessions = db.query(CourseSession).filter(
            CourseSession.course_id.in_(course_ids)
        ).all()
        total_sessions = len(sessions)
        total_hours = sum(s.duree for s in sessions)

        # Étudiants impliqués (via notes)
        student_ids = [
            row[0] for row in db.query(Grade.student_id).filter(
                Grade.course_id.in_(course_ids)
            ).distinct().all()
        ]
        # Ajouter ceux via présences
        att_student_ids = [
            row[0] for row in db.query(Attendance.student_id).join(
                CourseSession, Attendance.session_id == CourseSession.id
            ).filter(CourseSession.course_id.in_(course_ids)).distinct().all()
        ]
        all_student_ids = list(set(student_ids + att_student_ids))
        total_students = len(all_student_ids)

        # Absences dans ces cours
        session_ids = [s.id for s in sessions]
        total_absences = db.query(Attendance).filter(
            Attendance.session_id.in_(session_ids),
            Attendance.statut == "absent",
        ).count() if session_ids else 0

        # Stats par cours
        course_stats = []
        for c in courses:
            c_sessions = [s for s in sessions if s.course_id == c.id]
            heures_done = sum(s.duree for s in c_sessions)
            pct = min(round(heures_done / c.volume_horaire * 100, 1)
                      if c.volume_horaire > 0 else 0, 100)
            c_session_ids = [s.id for s in c_sessions]
            c_abs = db.query(Attendance).filter(
                Attendance.session_id.in_(c_session_ids),
                Attendance.statut == "absent",
            ).count() if c_session_ids else 0
            c_att = db.query(Attendance).filter(
                Attendance.session_id.in_(c_session_ids),
            ).count() if c_session_ids else 0

            # Moyenne notes
            grade_rows = db.query(Grade.note).filter(
                Grade.course_id == c.id,
                Grade.note.isnot(None),
            ).all()
            notes = [r[0] for r in grade_rows]
            moy = round(sum(notes) / len(notes), 2) if notes else None

            course_stats.append({
                "id": c.id, "code": c.code, "libelle": c.libelle,
                "volume_horaire": c.volume_horaire,
                "heures_done": heures_done, "pct": pct,
                "nb_sessions": len(c_sessions),
                "taux_abs": round(c_abs / c_att * 100, 1) if c_att > 0 else 0,
                "moyenne": moy,
                "semestre": c.semestre or "—",
                "coefficient": c.coefficient,
            })

        # 5 séances récentes
        recent_sessions = []
        for s in sorted(sessions, key=lambda x: x.date, reverse=True)[:5]:
            course = next((c for c in courses if c.id == s.course_id), None)
            s_ids = [s.id]
            abs_count = db.query(Attendance).filter(
                Attendance.session_id == s.id, Attendance.statut == "absent"
            ).count()
            total_att = db.query(Attendance).filter(
                Attendance.session_id == s.id
            ).count()
            recent_sessions.append({
                "date": s.date.strftime("%d/%m/%Y"),
                "course_code": course.code if course else "—",
                "theme": (s.theme or "—")[:50],
                "duree": s.duree,
                "absents": abs_count,
                "total": total_att,
            })

        # Top absents parmi ses étudiants
        top_absents = []
        for sid in all_student_ids[:20]:
            st = db.query(Student).filter_by(id=sid, is_active=True).first()
            if not st:
                continue
            nb_abs = db.query(Attendance).filter(
                Attendance.student_id == sid,
                Attendance.session_id.in_(session_ids),
                Attendance.statut == "absent",
            ).count() if session_ids else 0
            if nb_abs > 0:
                top_absents.append({
                    "nom": f"{st.prenom} {st.nom}",
                    "classe": st.classe or "—",
                    "nb_abs": nb_abs,
                    "total": len(session_ids),
                })
        top_absents = sorted(top_absents, key=lambda x: x["nb_abs"], reverse=True)[:6]

        return {
            "courses": courses,
            "course_stats": course_stats,
            "total_sessions": total_sessions,
            "total_hours": total_hours,
            "total_absences": total_absences,
            "total_students": total_students,
            "recent_sessions": recent_sessions,
            "top_absents": top_absents,
            "session_ids": session_ids,
        }
    finally:
        db.close()


def attendance_chart(session_ids):
    """Graphique présence/absence sur les dernières séances."""
    if not session_ids:
        return go.Figure()
    db = get_db()
    try:
        # Les 10 dernières séances
        recent = db.query(CourseSession).filter(
            CourseSession.id.in_(session_ids)
        ).order_by(CourseSession.date.desc()).limit(10).all()
        recent = list(reversed(recent))

        labels = [s.date.strftime("%d/%m") for s in recent]
        presents = []
        absents = []
        for s in recent:
            p = db.query(Attendance).filter_by(session_id=s.id, statut="present").count()
            a = db.query(Attendance).filter_by(session_id=s.id, statut="absent").count()
            presents.append(p)
            absents.append(a)

        fig = go.Figure()
        fig.add_bar(name="Présents", x=labels, y=presents,
                    marker_color="#2D6A4F", marker_line_width=0)
        fig.add_bar(name="Absents", x=labels, y=absents,
                    marker_color="#C0392B", marker_line_width=0)
        fig.update_layout(
            barmode="stack",
            margin=dict(l=10, r=10, t=10, b=30),
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            font=dict(family="DM Sans, sans-serif", size=11),
            xaxis=dict(showgrid=False, color="var(--text-secondary)"),
            yaxis=dict(showgrid=True, gridcolor="rgba(0,0,0,0.06)"),
            legend=dict(orientation="h", yanchor="bottom", y=1, xanchor="right", x=1),
            height=200,
        )
        return fig
    finally:
        db.close()


def grades_chart(course_ids):
    """Distribution des notes par cours."""
    if not course_ids:
        return go.Figure()
    db = get_db()
    try:
        courses = db.query(Course).filter(Course.id.in_(course_ids)).all()
        fig = go.Figure()
        for c in courses[:5]:  # max 5 cours
            notes = [g[0] for g in db.query(Grade.note).filter(
                Grade.course_id == c.id, Grade.note.isnot(None)
            ).all()]
            if notes:
                fig.add_box(y=notes, name=c.code, boxpoints="outliers",
                            marker_size=4, line_width=1.5)
        fig.update_layout(
            margin=dict(l=10, r=10, t=10, b=30),
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            font=dict(family="DM Sans, sans-serif", size=11),
            yaxis=dict(range=[0, 20], showgrid=True,
                       gridcolor="rgba(0,0,0,0.06)", title="Note /20"),
            height=220,
        )
        return fig
    finally:
        db.close()


def no_courses_banner():
    return html.Div([
        html.Div([
            svg_icon("info", 32),
            html.H3("Aucun cours attribué",
                    style={"fontWeight": "700", "margin": "12px 0 4px"}),
            html.P("Vous n'êtes responsable d'aucun cours pour le moment. "
                   "Contactez un administrateur pour que des cours vous soient assignés.",
                   style={"color": "var(--text-secondary)", "fontSize": "13px",
                           "maxWidth": "400px", "textAlign": "center"}),
        ], style={"display": "flex", "flexDirection": "column",
                   "alignItems": "center", "padding": "40px"}),
    ], className="card")


def layout(user=None):
    user = user or {}
    teacher_name = user.get("name", "")
    data = get_teacher_data(teacher_name)

    if not data["course_stats"]:
        content = html.Div([
            page_header(f"Bonjour, {teacher_name.split()[0]} 👋",
                        "Tableau de bord enseignant"),
            no_courses_banner(),
        ])
        return main_layout(content=content, breadcrumbs=[("Mon tableau de bord",)],
                           active_page="dashboard", user=user)

    course_ids = [c["id"] for c in data["course_stats"]]

    content = html.Div([
        page_header(
            f"Bonjour, {teacher_name.split()[0]} 👋",
            f"Vous enseignez {len(data['course_stats'])} cours · "
            f"{data['total_students']} étudiant(s) concerné(s)",
        ),

        # ── KPIs ──────────────────────────────────────────────────
        html.Div([
            _kpi(str(len(data["course_stats"])), "Mes cours", "courses", "blue"),
            _kpi(str(data["total_sessions"]), "Séances", "sessions", "green"),
            _kpi(f"{data['total_hours']:.0f}h", "Heures enseignées", "clock", "orange"),
            _kpi(str(data["total_students"]), "Étudiants", "students", "purple"),
        ], style={"display": "grid",
                   "gridTemplateColumns": "repeat(auto-fill, minmax(160px, 1fr))",
                   "gap": "12px", "marginBottom": "20px"}),

        # ── Mes cours ─────────────────────────────────────────────
        html.Div([
            html.Div([
                html.Div([svg_icon("courses", 18),
                          html.Span("Mes cours", style={"marginLeft": "8px"})],
                         className="card-title"),
            ], className="card-header"),
            html.Div([
                html.Div([
                    _course_row(c) for c in data["course_stats"]
                ], style={"display": "flex", "flexDirection": "column", "gap": "10px"}),
            ], className="card-body"),
        ], className="card", style={"marginBottom": "16px"}),

        html.Div([
            # ── Graphiques ────────────────────────────────────────
            html.Div([
                html.Div([
                    html.Div([svg_icon("attendance", 18),
                              html.Span("Présences (dernières séances)",
                                         style={"marginLeft": "8px"})],
                             className="card-title"),
                ], className="card-header"),
                html.Div(
                    dcc.Graph(figure=attendance_chart(data.get("session_ids", [])),
                              config={"displayModeBar": False}),
                    style={"padding": "8px"},
                ),
            ], className="card", style={"flex": "1", "minWidth": "280px"}),

            html.Div([
                html.Div([
                    html.Div([svg_icon("grades", 18),
                              html.Span("Distribution des notes",
                                         style={"marginLeft": "8px"})],
                             className="card-title"),
                ], className="card-header"),
                html.Div(
                    dcc.Graph(figure=grades_chart(course_ids),
                              config={"displayModeBar": False}),
                    style={"padding": "8px"},
                ),
            ], className="card", style={"flex": "1", "minWidth": "280px"}),
        ], style={"display": "flex", "gap": "16px", "flexWrap": "wrap",
                   "marginBottom": "16px"}),

        html.Div([
            # ── Séances récentes ──────────────────────────────────
            html.Div([
                html.Div([
                    html.Div([svg_icon("sessions", 18),
                              html.Span("Dernières séances",
                                         style={"marginLeft": "8px"})],
                             className="card-title"),
                ], className="card-header"),
                html.Div(
                    html.Table([
                        html.Thead(html.Tr([
                            html.Th("Date"), html.Th("Cours"), html.Th("Thème"),
                            html.Th("Durée"),
                            html.Th("Abs.", style={"textAlign": "center"}),
                        ])),
                        html.Tbody([
                            html.Tr([
                                html.Td(s["date"],
                                        style={"fontWeight": "500", "whiteSpace": "nowrap"}),
                                html.Td(html.Span(s["course_code"],
                                                  className="badge badge-primary")),
                                html.Td(s["theme"],
                                        style={"fontSize": "11px",
                                               "color": "var(--text-secondary)"}),
                                html.Td(f"{s['duree']}h"),
                                html.Td(
                                    html.Span(
                                        f"{s['absents']}/{s['total']}",
                                        className=f"badge badge-{'danger' if s['absents'] > 0 else 'success'}",
                                    ),
                                    style={"textAlign": "center"},
                                ),
                            ]) for s in data["recent_sessions"]
                        ]),
                    ], className="sga-table") if data["recent_sessions"]
                    else empty_state("Aucune séance", icon_name="sessions"),
                    style={"padding": "0 0 8px"},
                ),
            ], className="card", style={"flex": "3"}),

            # ── Top absents ───────────────────────────────────────
            html.Div([
                html.Div([
                    html.Div([svg_icon("warning", 18),
                              html.Span("Absences fréquentes",
                                         style={"marginLeft": "8px"})],
                             className="card-title"),
                ], className="card-header"),
                html.Div([
                    html.Div([
                        html.Div([
                            html.Span(a["nom"],
                                      style={"fontWeight": "600", "fontSize": "13px",
                                             "display": "block"}),
                            html.Span(a["classe"],
                                      style={"fontSize": "11px",
                                             "color": "var(--text-secondary)"}),
                        ], style={"flex": "1"}),
                        html.Div([
                            html.Span(str(a["nb_abs"]),
                                      style={"fontWeight": "800", "fontSize": "16px",
                                             "color": "var(--danger)"}),
                            html.Span(f" / {a['total']}",
                                      style={"fontSize": "11px",
                                             "color": "var(--text-secondary)"}),
                        ]),
                    ], style={
                        "display": "flex", "alignItems": "center",
                        "padding": "8px 0",
                        "borderBottom": "1px solid var(--border)",
                    })
                    for a in data["top_absents"]
                ] if data["top_absents"]
                  else [empty_state("Aucune absence", icon_name="check")],
                className="card-body"),
            ], className="card", style={"flex": "2"}),
        ], style={"display": "flex", "gap": "16px", "flexWrap": "wrap"}),
    ])

    return main_layout(content=content, breadcrumbs=[("Tableau de bord",)],
                       active_page="dashboard", user=user)


def _kpi(value, label, icon_name, color):
    colors = {
        "blue": ("var(--primary-ultra-light)", "var(--primary)"),
        "green": ("var(--success-light)", "var(--success)"),
        "orange": ("var(--warning-light)", "var(--warning)"),
        "purple": ("#F3E8FF", "#7C3AED"),
    }
    bg, fg = colors.get(color, colors["blue"])
    return html.Div([
        html.Div(svg_icon(icon_name, 20),
                 style={"width": "36px", "height": "36px", "background": bg,
                         "borderRadius": "var(--radius-sm)", "display": "flex",
                         "alignItems": "center", "justifyContent": "center",
                         "marginBottom": "8px"}),
        html.Div(value, style={"fontSize": "22px", "fontWeight": "800", "color": fg,
                                "lineHeight": "1", "marginBottom": "4px"}),
        html.Div(label, style={"fontSize": "11px", "color": "var(--text-secondary)"}),
    ], className="card", style={"padding": "14px"})


def _course_row(c):
    return html.Div([
        html.Div([
            html.Div([
                html.Span(c["code"], className="badge badge-primary"),
                html.Span(c["semestre"], style={"fontSize": "11px",
                                                 "color": "var(--text-muted)"}),
            ], style={"display": "flex", "gap": "6px", "marginBottom": "4px"}),
            html.Span(c["libelle"], style={"fontSize": "13px", "fontWeight": "600"}),
        ], style={"flex": "2"}),

        html.Div([
            html.Div(f"{c['heures_done']:.0f}h / {c['volume_horaire']:.0f}h",
                     style={"fontSize": "11px", "color": "var(--text-secondary)",
                             "marginBottom": "4px"}),
            progress_bar(c["pct"]),
        ], style={"flex": "2", "minWidth": "120px"}),

        html.Div([
            html.Span(f"{c['moyenne']:.1f} / 20" if c["moyenne"] else "—",
                      style={"fontWeight": "700", "fontSize": "15px",
                              "color": ("var(--success)" if c["moyenne"] and c["moyenne"] >= 14
                                        else "var(--accent)" if c["moyenne"] and c["moyenne"] >= 10
                                        else "var(--danger)" if c["moyenne"] else "var(--text-secondary)")}),
            html.Div("Moyenne", style={"fontSize": "10px", "color": "var(--text-secondary)"}),
        ], style={"textAlign": "center", "flex": "1"}),

        html.Div([
            html.Span(f"{c['taux_abs']:.0f}%",
                      style={"fontWeight": "700", "fontSize": "15px",
                              "color": "var(--danger)" if c["taux_abs"] > 30 else "var(--success)"}),
            html.Div("Abs. %", style={"fontSize": "10px", "color": "var(--text-secondary)"}),
        ], style={"textAlign": "center", "flex": "1"}),
    ], style={
        "display": "flex", "alignItems": "center", "gap": "16px",
        "padding": "10px 0", "borderBottom": "1px solid var(--border)",
    })
