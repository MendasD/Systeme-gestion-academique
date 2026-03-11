"""
Point d'entrée SGA — Système de Gestion Académique.
"""

import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import flask
from dash import Dash, html, dcc, Input, Output, State, clientside_callback
from datetime import timedelta

from models import init_db
from utils.auth import is_authenticated, get_current_user, logout_user

from dotenv import load_dotenv
load_dotenv() 

print("Initialisation de la base de données...")
init_db()

try:
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "migrations"))
    from migrations.migrate import run_migration
    run_migration()
except Exception as e:
    print(f"Migration ignorée : {e}")

server = flask.Flask(__name__)
server.secret_key = os.environ.get("SECRET_KEY", "sga-secret-key-dev-2024-esp-dakar")
server.permanent_session_lifetime = timedelta(hours=8)

app = Dash(
    __name__,
    server=server,
    suppress_callback_exceptions=True,
    title="SGA — Gestion Académique",
    update_title=None,
    meta_tags=[
        {"name": "viewport", "content": "width=device-width, initial-scale=1"},
        {"name": "theme-color", "content": "#1E3A5F"},
    ],
)

app.layout = html.Div([
    dcc.Location(id="url", refresh=False),
    dcc.Store(id="theme-store", storage_type="local", data="light"),
    html.Div(id="page-content"),
])

# Callback clientside : toggle thème dark / light 
clientside_callback(
    """
    function(n_clicks, stored_theme) {
        var theme;
        if (!n_clicks || n_clicks === 0) {
            theme = stored_theme
                    || localStorage.getItem('sga_theme')
                    || (window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light');

        } else {
            var current = document.documentElement.getAttribute('data-theme') || 'light';
            theme = current === 'dark' ? 'light' : 'dark';
        }
        document.documentElement.setAttribute('data-theme', theme);
        localStorage.setItem('sga_theme', theme);
        return theme;
    }
    """,
    Output("theme-store", "data"),
    Input("theme-toggle-btn", "n_clicks"),
    State("theme-store", "data"),
)

clientside_callback(
    """
    function(n_clicks) {
        if (!n_clicks) return window.dash_clientside.no_update;
        var sidebar = document.getElementById('sidebar');
        var root = document.getElementById('app-root');
        if (!sidebar) return window.dash_clientside.no_update;
        var isCollapsed = sidebar.classList.toggle('collapsed');
        localStorage.setItem('sga_sidebar', isCollapsed ? 'collapsed' : 'expanded');
        return window.dash_clientside.no_update;
    }
    """,
    Output("sidebar-toggle-btn", "id"),   # output fictif — juste pour déclencher
    Input("sidebar-toggle-btn", "n_clicks"),
    prevent_initial_call=True,
)

# Routing principal : rend la page selon l'URL et le rôle de l'utilisateur
@app.callback(
    Output("page-content", "children"),
    Input("url", "pathname"),
)
def render_page(pathname):
    if pathname == "/logout":
        logout_user()
        return _redirect("/login")

    if pathname == "/login":
        from pages import login
        return login.layout()

    if not is_authenticated():
        return _redirect("/login")

    user = get_current_user()
    role = user.get("role", "teacher") if user else "teacher"

    routes = {
        "/":           "dashboard",
        "/etudiants":  "students",
        "/cours":      "courses",
        "/seances":    "sessions",
        "/notes":      "grades",
        "/analyses":   "analytics",
        "/calendrier": "calendar",
        "/export":     "export",
        "/parametres": "settings",
    }

    page_name = routes.get(pathname, "dashboard")

    # Dashboard : admin - dashboard global, teacher - dashboard perso
    if page_name == "dashboard":
        if role == "admin":
            from pages import dashboard
            return dashboard.layout(user=user)
        else:
            from pages import teacher_dashboard
            return teacher_dashboard.layout(user=user)

    elif page_name == "students":
        from pages import students
        return students.layout(user=user)

    elif page_name == "courses":
        from pages import courses
        return courses.layout(user=user)

    elif page_name == "sessions":
        from pages import sessions
        return sessions.layout(user=user)

    elif page_name == "grades":
        from pages import grades
        return grades.layout(user=user)

    elif page_name == "analytics":
        from pages import analytics
        return analytics.layout(user=user)

    elif page_name == "calendar":
        from pages import calendar
        return calendar.layout(user=user)

    elif page_name == "export":
        from pages import export_data
        return export_data.layout(user=user)

    elif page_name == "settings":
        from pages import settings
        return settings.layout(user=user)

    return html.Div("Page introuvable", style={"padding": "40px", "textAlign": "center"})


def _redirect(href):
    return html.Div(dcc.Location(id="force-redirect", href=href, refresh=True))


# Routes Flask 
@server.route("/api/bulletin/<int:student_id>")
def download_bulletin(student_id):
    if not is_authenticated():
        return flask.redirect("/login")
    from utils.helpers import generate_bulletin_pdf
    from models import get_session as get_db2, Student
    db = get_db2()
    try:
        s = db.query(Student).filter_by(id=student_id).first()
        filename = f"bulletin_{s.matricule}.pdf" if s else f"bulletin_{student_id}.pdf"
    finally:
        db.close()
    pdf_bytes = generate_bulletin_pdf(student_id)
    response = flask.make_response(pdf_bytes)
    response.headers["Content-Type"] = "application/pdf"
    response.headers["Content-Disposition"] = f"attachment; filename={filename}"
    return response


@server.route("/api/export/global")
def export_global():
    if not is_authenticated():
        return flask.redirect("/login")
    from pages.export_data import generate_global_excel
    from datetime import date as _date
    excel_bytes = generate_global_excel()
    filename = f"SGA_Export_Complet_{_date.today().strftime('%Y%m%d')}.xlsx"
    response = flask.make_response(excel_bytes)
    response.headers["Content-Type"] = (
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    response.headers["Content-Disposition"] = f"attachment; filename={filename}"
    return response


# Enregistrement des callbacks 
def register_all_callbacks():
    from pages import login, students, courses, sessions, grades, settings
    from pages import calendar, export_data, teacher_dashboard

    login.register_callbacks(app)
    students.register_callbacks(app)
    courses.register_callbacks(app)
    sessions.register_callbacks(app)
    grades.register_callbacks(app)
    settings.register_callbacks(app)
    calendar.register_callbacks(app)
    export_data.register_callbacks(app)
    # teacher_dashboard n'a pas de callbacks dynamiques (tout est calculé au chargement)


register_all_callbacks()

if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=8050)
