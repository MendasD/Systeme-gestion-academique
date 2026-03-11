"""
Page Calendrier — Vue agenda mensuelle des séances.
Navigation mois/mois, couleurs par cours, détail au clic.
"""

from dash import html, dcc, Input, Output, State, no_update, ctx, ALL
from datetime import date, datetime, timedelta
import calendar

from components import main_layout, page_header, svg_icon, badge, empty_state
from models import get_session as get_db, Course, Session as CourseSession, Attendance, Student


# Palette de couleurs pour les cours 
COURSE_COLORS = [
    "#1E3A5F", "#2D6A4F", "#C0392B", "#8E44AD", "#2471A3",
    "#D35400", "#1A5276", "#117A65", "#784212", "#1B2631",
]


def get_month_sessions(year, month):
    """Retourne toutes les séances du mois avec infos cours."""
    db = get_db()
    try:
        first_day = date(year, month, 1)
        last_day = date(year, month, calendar.monthrange(year, month)[1])

        sessions = (
            db.query(CourseSession, Course)
            .join(Course, CourseSession.course_id == Course.id)
            .filter(CourseSession.date >= first_day, CourseSession.date <= last_day)
            .order_by(CourseSession.date)
            .all()
        )

        # Assign a stable color per course
        course_ids = sorted(set(c.id for _, c in sessions))
        color_map = {cid: COURSE_COLORS[i % len(COURSE_COLORS)]
                     for i, cid in enumerate(course_ids)}

        events = {}
        for sess, course in sessions:
            d = sess.date
            key = d.isoformat()
            if key not in events:
                events[key] = []
            events[key].append({
                "id": sess.id,
                "date": d,
                "course_code": course.code,
                "course_libelle": course.libelle,
                "duree": sess.duree,
                "theme": sess.theme or "—",
                "salle": sess.salle or "—",
                "color": color_map.get(course.id, COURSE_COLORS[0]),
            })
        return events
    finally:
        db.close()


def get_session_detail(session_id):
    db = get_db()
    try:
        s = db.query(CourseSession).filter_by(id=session_id).first()
        if not s:
            return None
        absents = (
            db.query(Attendance, Student)
            .join(Student, Attendance.student_id == Student.id)
            .filter(Attendance.session_id == session_id, Attendance.statut == "absent")
            .all()
        )
        total = db.query(Attendance).filter_by(session_id=session_id).count()
        return {
            "id": s.id,
            "date": s.date.strftime("%A %d %B %Y") if s.date else "—",
            "duree": s.duree,
            "theme": s.theme or "—",
            "salle": s.salle or "—",
            "observations": s.observations or "",
            "course_code": s.course.code if s.course else "—",
            "course_libelle": s.course.libelle if s.course else "—",
            "absents": [{"nom": f"{st.prenom} {st.nom}", "matricule": st.matricule}
                        for _, st in absents],
            "total": total,
            "nb_absents": len(absents),
        }
    finally:
        db.close()


def get_upcoming_sessions(limit=8):
    """Prochaines séances dans les 30 jours."""
    db = get_db()
    try:
        today = date.today()
        limit_date = today + timedelta(days=30)
        rows = (
            db.query(CourseSession, Course)
            .join(Course, CourseSession.course_id == Course.id)
            .filter(CourseSession.date >= today, CourseSession.date <= limit_date)
            .order_by(CourseSession.date)
            .limit(limit)
            .all()
        )
        return [
            {
                "date": s.date.strftime("%d/%m"),
                "jour": s.date.strftime("%a").capitalize(),
                "course_code": c.code,
                "course_libelle": c.libelle,
                "duree": s.duree,
                "salle": s.salle or "—",
                "theme": (s.theme or "")[:40] + ("…" if s.theme and len(s.theme) > 40 else ""),
                "is_today": s.date == today,
            }
            for s, c in rows
        ]
    finally:
        db.close()


def build_calendar(year, month, events):
    """Construit la grille calendrier HTML."""
    cal = calendar.Calendar(firstweekday=0)  # Lundi en premier
    weeks = cal.monthdayscalendar(year, month)
    today = date.today()
    month_name = date(year, month, 1).strftime("%B %Y").capitalize()

    day_headers = [
        html.Th(d, style={"textAlign": "center", "fontSize": "11px",
                           "fontWeight": "600", "color": "var(--text-secondary)",
                           "padding": "8px 4px", "textTransform": "uppercase"})
        for d in ["Lun", "Mar", "Mer", "Jeu", "Ven", "Sam", "Dim"]
    ]

    rows = []
    for week in weeks:
        cells = []
        for day_num in week:
            if day_num == 0:
                cells.append(html.Td("", style={
                    "background": "var(--bg)",
                    "border": "1px solid var(--border)",
                }))
                continue

            d = date(year, month, day_num)
            key = d.isoformat()
            day_events = events.get(key, [])
            is_today = (d == today)
            is_weekend = d.weekday() >= 5

            # Chips d'événements (max 3 visibles)
            event_chips = []
            for ev in day_events[:3]:
                event_chips.append(
                    html.Div(
                        ev["course_code"],
                        id={"type": "cal-event", "index": ev["id"]},
                        n_clicks=0,
                        style={
                            "background": ev["color"],
                            "color": "white",
                            "fontSize": "10px",
                            "fontWeight": "600",
                            "padding": "2px 6px",
                            "borderRadius": "4px",
                            "marginBottom": "2px",
                            "cursor": "pointer",
                            "overflow": "hidden",
                            "textOverflow": "ellipsis",
                            "whiteSpace": "nowrap",
                            "lineHeight": "1.4",
                        },
                        title=ev["course_libelle"],
                    )
                )
            if len(day_events) > 3:
                event_chips.append(
                    html.Div(f"+{len(day_events) - 3} autre(s)",
                             style={"fontSize": "9px", "color": "var(--text-muted)",
                                    "fontStyle": "italic"})
                )

            cells.append(html.Td(
                html.Div([
                    html.Div(
                        str(day_num),
                        style={
                            "fontSize": "12px",
                            "fontWeight": "700" if is_today else "500",
                            "color": "white" if is_today else (
                                "var(--text-muted)" if is_weekend else "var(--text-primary)"
                            ),
                            "background": "var(--primary)" if is_today else "transparent",
                            "width": "24px", "height": "24px",
                            "borderRadius": "50%",
                            "display": "flex", "alignItems": "center",
                            "justifyContent": "center",
                            "marginBottom": "4px",
                        }
                    ),
                    *event_chips,
                ], style={
                    "padding": "6px",
                    "minHeight": "80px",
                    "verticalAlign": "top",
                }),
                style={
                    "border": "1px solid var(--border)",
                    "background": "var(--bg-card)" if not is_weekend else "var(--bg)",
                    "verticalAlign": "top",
                    "width": f"{100/7:.2f}%",
                },
            ))
        rows.append(html.Tr(cells))

    return html.Div([
        # Navigation
        html.Div([
            html.Button(
                svg_icon("arrow-right", 16),
                id="cal-prev-month", n_clicks=0,
                className="btn btn-icon btn-outline btn-sm",
                style={"transform": "rotate(180deg)"},
            ),
            html.H2(month_name, style={
                "fontSize": "18px", "fontWeight": "700",
                "textTransform": "capitalize", "flex": "1",
                "textAlign": "center",
            }),
            html.Button(
                svg_icon("arrow-right", 16),
                id="cal-next-month", n_clicks=0,
                className="btn btn-icon btn-outline btn-sm",
            ),
        ], style={"display": "flex", "alignItems": "center", "gap": "12px",
                   "marginBottom": "16px"}),

        # Grille
        html.Table(
            [html.Thead(html.Tr(day_headers))] + [html.Tbody(rows)],
            style={"width": "100%", "borderCollapse": "collapse", "tableLayout": "fixed"},
        ),
    ])


def session_detail_card(session_id=None):
    """Carte détail d'une séance (panneau latéral)."""
    if not session_id:
        return html.Div([
            html.Div(
                empty_state("Cliquer sur une séance",
                            "Sélectionnez une séance dans le calendrier pour afficher ses détails.",
                            "sessions"),
                className="card-body",
            ),
        ], className="card", id="session-detail-card")

    s = get_session_detail(session_id)
    if not s:
        return html.Div(id="session-detail-card")

    absent_chips = [
        html.Span(a["nom"], title=a["matricule"],
                  style={
                      "display": "inline-block", "padding": "3px 10px",
                      "background": "var(--danger-light)", "color": "var(--danger)",
                      "borderRadius": "100px", "fontSize": "11px",
                      "fontWeight": "500", "margin": "2px",
                  })
        for a in s["absents"]
    ]

    taux = round(s["nb_absents"] / s["total"] * 100) if s["total"] > 0 else 0

    return html.Div([
        html.Div([
            # Header
            html.Div([
                html.Span(s["course_code"], className="badge badge-primary",
                          style={"fontSize": "13px", "marginBottom": "8px",
                                 "display": "inline-block"}),
                html.H3(s["course_libelle"],
                        style={"fontSize": "15px", "fontWeight": "700",
                               "marginBottom": "4px"}),
                html.P(s["date"].capitalize(),
                       style={"fontSize": "12px", "color": "var(--text-secondary)"}),
            ], style={"marginBottom": "16px"}),

            # Méta-infos
            html.Div([
                _info_row(svg_icon("clock", 14), f"{s['duree']}h de cours"),
                _info_row(svg_icon("sessions", 14), s["salle"]),
            ], style={"marginBottom": "14px"}),

            # Thème
            html.Div([
                html.H4("Thème abordé", style=_section_label_style()),
                html.P(s["theme"], style={"fontSize": "13px", "fontStyle": "italic",
                                           "color": "var(--text-secondary)",
                                           "borderLeft": "3px solid var(--border)",
                                           "paddingLeft": "10px"}),
            ], style={"marginBottom": "14px"}),

            # Absences
            html.Div([
                html.Div([
                    html.H4("Absences", style=_section_label_style()),
                    html.Span(
                        f"{s['nb_absents']} / {s['total']} ({taux}%)",
                        className=f"badge badge-{'danger' if taux > 30 else 'success'}",
                    ),
                ], style={"display": "flex", "alignItems": "center", "gap": "8px",
                           "marginBottom": "8px"}),
                html.Div(absent_chips if absent_chips
                         else html.Span("Aucune absence 🎉",
                                        style={"fontSize": "12px", "color": "var(--success)",
                                               "fontStyle": "italic"}),
                         style={"lineHeight": "1.8"}),
            ], style={"marginBottom": "14px"}),

            # Observations
            html.Div([
                html.H4("Observations", style=_section_label_style()),
                html.P(s["observations"],
                       style={"fontSize": "12px", "color": "var(--text-secondary)"}),
            ]) if s["observations"] else None,
        ], className="card-body"),
    ], className="card", id="session-detail-card")


def _info_row(icon, text):
    return html.Div([icon, html.Span(text, style={"fontSize": "12px",
                                                    "color": "var(--text-secondary)"})],
                    style={"display": "flex", "alignItems": "center", "gap": "8px",
                            "marginBottom": "4px"})


def _section_label_style():
    return {"fontSize": "11px", "fontWeight": "600", "color": "var(--text-secondary)",
            "textTransform": "uppercase", "letterSpacing": "0.06em", "marginBottom": "6px"}


def upcoming_list(items):
    if not items:
        return empty_state("Aucune séance à venir", icon_name="calendar")
    rows = []
    for ev in items:
        rows.append(html.Div([
            html.Div([
                html.Div(ev["jour"], style={"fontSize": "10px", "fontWeight": "600",
                                             "color": "var(--text-muted)",
                                             "textTransform": "uppercase"}),
                html.Div(ev["date"], style={"fontSize": "16px", "fontWeight": "800",
                                             "color": "var(--primary)", "lineHeight": "1"}),
            ], style={
                "minWidth": "44px", "textAlign": "center",
                "padding": "6px 10px",
                "background": "var(--primary-ultra-light)",
                "borderRadius": "var(--radius-sm)",
                "borderLeft": "3px solid var(--primary)" if not ev["is_today"]
                               else "3px solid var(--accent)",
            }),
            html.Div([
                html.Div([
                    html.Span(ev["course_code"], className="badge badge-primary",
                              style={"fontSize": "10px"}),
                    html.Span(f"{ev['duree']}h",
                              style={"fontSize": "11px", "color": "var(--text-secondary)"}),
                    html.Span(ev["salle"],
                              style={"fontSize": "11px", "color": "var(--text-muted)"})
                    if ev["salle"] != "—" else None,
                ], style={"display": "flex", "gap": "6px", "alignItems": "center",
                           "marginBottom": "2px"}),
                html.P(ev["theme"] or ev["course_libelle"],
                       style={"fontSize": "12px", "color": "var(--text-secondary)",
                               "margin": "0", "fontStyle": "italic"}),
            ], style={"flex": "1", "minWidth": "0"}),
        ], style={
            "display": "flex", "gap": "10px", "alignItems": "center",
            "padding": "8px 0",
            "borderBottom": "1px solid var(--border)",
        }))
    return html.Div(rows)


def layout(user=None):
    today = date.today()
    year, month = today.year, today.month
    events = get_month_sessions(year, month)
    upcoming = get_upcoming_sessions()

    # Légende des cours
    course_ids = sorted(set(
        ev["id"] for evs in events.values() for ev in evs
    ))
    legend_items = []
    seen_codes = {}
    for evs in events.values():
        for ev in evs:
            if ev["course_code"] not in seen_codes:
                seen_codes[ev["course_code"]] = ev["color"]
    for code, color in seen_codes.items():
        legend_items.append(
            html.Div([
                html.Div(style={"width": "10px", "height": "10px",
                                "background": color, "borderRadius": "2px",
                                "flexShrink": 0}),
                html.Span(code, style={"fontSize": "11px"}),
            ], style={"display": "flex", "alignItems": "center", "gap": "5px"})
        )

    content = html.Div([
        page_header("Calendrier", "Vue agenda des séances",
                    actions=[
                        html.Button(
                            [svg_icon("calendar", 15),
                             html.Span("Aujourd'hui", style={"marginLeft": "6px"})],
                            id="cal-today-btn", n_clicks=0,
                            className="btn btn-outline",
                        ),
                    ]),

        dcc.Store(id="cal-year-month", data={"year": year, "month": month}),

        html.Div([
            # Calendrier 
            html.Div([
                html.Div([
                    html.Div(id="calendar-grid",
                             children=build_calendar(year, month, events)),

                    # Légende
                    html.Div([
                        html.Span("Cours :", style={"fontSize": "11px", "fontWeight": "600",
                                                     "color": "var(--text-secondary)"}),
                        *legend_items,
                    ], id="cal-legend",
                       style={"display": "flex", "flexWrap": "wrap", "gap": "10px",
                               "padding": "12px 0 4px", "alignItems": "center"}),
                ], className="card-body"),
            ], className="card", style={"flex": "3", "minWidth": "0"}),

            # Panneau latéral (détail séance + prochaines séances)
            html.Div([
                # Détail séance sélectionnée
                html.Div(id="session-detail-container",
                         children=session_detail_card(None)),

                html.Div(style={"height": "16px"}),

                # Prochaines séances
                html.Div([
                    html.Div([
                        html.Div([svg_icon("clock", 17),
                                  html.Span("À venir (30 jours)",
                                             style={"marginLeft": "8px"})],
                                 className="card-title"),
                    ], className="card-header"),
                    html.Div(upcoming_list(upcoming), className="card-body"),
                ], className="card"),
            ], style={"flex": "1", "minWidth": "280px", "maxWidth": "360px",
                       "display": "flex", "flexDirection": "column"}),
        ], style={"display": "flex", "gap": "16px", "flexWrap": "wrap"}),
    ])

    return main_layout(content=content, breadcrumbs=[("Calendrier",)],
                       active_page="calendar", user=user)


def register_callbacks(app):

    @app.callback(
        Output("calendar-grid", "children"),
        Output("cal-legend", "children"),
        Output("cal-year-month", "data"),
        Input("cal-prev-month", "n_clicks"),
        Input("cal-next-month", "n_clicks"),
        Input("cal-today-btn", "n_clicks"),
        State("cal-year-month", "data"),
        prevent_initial_call=True,
    )
    def navigate_month(prev, nxt, today_btn, current):
        triggered = ctx.triggered_id
        year, month = current["year"], current["month"]

        if triggered == "cal-today-btn":
            d = date.today()
            year, month = d.year, d.month
        elif triggered == "cal-prev-month":
            month -= 1
            if month < 1:
                month = 12
                year -= 1
        elif triggered == "cal-next-month":
            month += 1
            if month > 12:
                month = 1
                year += 1

        events = get_month_sessions(year, month)

        seen_codes = {}
        for evs in events.values():
            for ev in evs:
                if ev["course_code"] not in seen_codes:
                    seen_codes[ev["course_code"]] = ev["color"]

        legend = [
            html.Span("Cours :", style={"fontSize": "11px", "fontWeight": "600",
                                         "color": "var(--text-secondary)"}),
        ] + [
            html.Div([
                html.Div(style={"width": "10px", "height": "10px",
                                "background": color, "borderRadius": "2px",
                                "flexShrink": 0}),
                html.Span(code, style={"fontSize": "11px"}),
            ], style={"display": "flex", "alignItems": "center", "gap": "5px"})
            for code, color in seen_codes.items()
        ]

        return (
            build_calendar(year, month, events),
            legend,
            {"year": year, "month": month},
        )

    @app.callback(
        Output("session-detail-container", "children"),
        Input({"type": "cal-event", "index": ALL}, "n_clicks"),
        prevent_initial_call=True,
    )
    def show_session_detail(n_clicks_list):
        if not any(n_clicks_list):
            return no_update
        t = ctx.triggered_id
        if t and "index" in t:
            return session_detail_card(t["index"])
        return no_update
