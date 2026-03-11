"""
Composants de mise en page réutilisables :
sidebar, topbar, breadcrumb, cartes KPI, modals de confirmation, icônes SVG.
"""

import urllib.parse
from dash import html, dcc
import flask


ICONS = {
    "home": "M3 9l9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z M9 22V12h6v10",
    "students": "M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2 M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8z M23 21v-2a4 4 0 0 0-3-3.87 M16 3.13a4 4 0 0 1 0 7.75",
    "courses": "M4 19.5A2.5 2.5 0 0 1 6.5 17H20 M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z",
    "sessions": "M8 6h13 M8 12h13 M8 18h13 M3 6h.01 M3 12h.01 M3 18h.01",
    "attendance": "M9 11l3 3L22 4 M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11",
    "grades": "M12 2l3.09 6.26L22 9.27l-5 4.87 1.18 6.88L12 17.77l-6.18 3.25L7 14.14 2 9.27l6.91-1.01L12 2z",
    "analytics": "M18 20V10 M12 20V4 M6 20v-6",
    "settings": "M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6z M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83-2.83l.06-.06A1.65 1.65 0 0 0 4.68 15a1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 2.83-2.83l.06.06A1.65 1.65 0 0 0 9 4.68a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 2.83l-.06.06A1.65 1.65 0 0 0 19.4 9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z",
    "logout": "M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4 M16 17l5-5-5-5 M21 12H9",
    "sun": "M12 1v2 M12 21v2 M4.22 4.22l1.42 1.42 M18.36 18.36l1.42 1.42 M1 12h2 M21 12h2 M4.22 19.78l1.42-1.42 M18.36 5.64l1.42-1.42 M12 17a5 5 0 1 0 0-10 5 5 0 0 0 0 10z",
    "moon": "M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z",
    "menu": "M3 12h18 M3 6h18 M3 18h18",
    "plus": "M12 5v14 M5 12h14",
    "edit": "M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7 M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z",
    "trash": "M3 6h18 M8 6V4h8v2 M19 6l-1 14H6L5 6",
    "download": "M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4 M7 10l5 5 5-5 M12 15V3",
    "upload": "M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4 M17 8l-5-5-5 5 M12 3v12",
    "pdf": "M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z M14 2v6h6 M16 13H8 M16 17H8 M10 9H8",
    "chart": "M3 3v18h18 M18.7 8l-5.1 5.2-2.8-2.7L7 14.3",
    "bell": "M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9 M13.73 21a2 2 0 0 1-3.46 0",
    "search": "M11 17.25a6.25 6.25 0 1 1 0-12.5 6.25 6.25 0 0 1 0 12.5z M16 16l4.5 4.5",
    "filter": "M22 3H2l8 9.46V19l4 2v-8.54L22 3z",
    "arrow-right": "M5 12h14 M12 5l7 7-7 7",
    "check": "M20 6L9 17l-5-5",
    "x": "M18 6L6 18 M6 6l12 12",
    "info": "M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20z M12 8v4 M12 16h.01",
    "users": "M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2 M9 7a4 4 0 1 0 0-8 4 4 0 0 0 0 8z M23 21v-2a4 4 0 0 0-3-3.87 M16 3.13a4 4 0 0 1 0 7.75",
    "calendar": "M3 4h18v18H3V4z M16 2v4 M8 2v4 M3 10h18",
    "clock": "M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20z M12 6v6l4 2",
    "warning": "M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z M12 9v4 M12 17h.01",
    "eye": "M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6z",
    "class": "M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2 M23 21v-2a4 4 0 0 0-3-3.87 M16 3.13a4 4 0 0 1 0 7.75 M9 7a4 4 0 1 0 0-8 4 4 0 0 0 0 8z",
    "export": "M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4 M7 10l5 5 5-5 M12 15V3",
}


def svg_icon(name, size=18, cls="", color="currentColor"):
    """Retourne un icône SVG encodé en data URI dans html.Img."""
    path_d = ICONS.get(name, ICONS["info"])
    parts = path_d.split(" M ")
    paths_html = "".join(
        '<path d="' + ("M " + p if i > 0 else p) + '"/>'
        for i, p in enumerate(parts)
    )
    svg_str = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" '
        f'width="{size}" height="{size}" fill="none" stroke="{color}" '
        f'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        f'{paths_html}</svg>'
    )
    encoded = urllib.parse.quote(svg_str)
    return html.Img(
        src=f"data:image/svg+xml,{encoded}",
        style={"width": size, "height": size, "flexShrink": 0, "display": "inline-block"},
        className=cls,
    )


def icon(path_d, size=18, cls="", viewbox="0 0 24 24"):
    svg_str = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{viewbox}" '
        f'width="{size}" height="{size}" fill="none" stroke="currentColor" '
        f'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        f'<path d="{path_d}"/></svg>'
    )
    encoded = urllib.parse.quote(svg_str)
    return html.Img(
        src=f"data:image/svg+xml,{encoded}",
        style={"width": size, "height": size, "flexShrink": 0},
        className=cls,
    )


def sidebar_layout(active_page="dashboard", user=None):
    user = user or {}
    name = user.get("name", "Utilisateur")
    role = user.get("role", "teacher")
    initials = "".join([w[0].upper() for w in name.split()[:2]])

    # Navigation selon le rôle
    if role == "admin":
        nav_items = [
            ("dashboard", "home",      "Tableau de bord", "/"),
            ("students",  "students",  "Étudiants",        "/etudiants"),
            ("courses",   "courses",   "Cours",             "/cours"),
            ("sessions",  "sessions",  "Séances",           "/seances"),
            ("grades",    "grades",    "Notes",             "/notes"),
            ("analytics", "analytics", "Analyses",          "/analyses"),
            ("calendar",  "calendar",  "Calendrier",        "/calendrier"),
            ("export",    "export",    "Export Excel",      "/export"),
        ]
    else:
        # Enseignant : vue limitée
        nav_items = [
            ("dashboard", "home",     "Mon tableau de bord", "/"),
            ("courses",   "courses",  "Mes cours",           "/cours"),
            ("sessions",  "sessions", "Séances",             "/seances"),
            ("grades",    "grades",   "Notes",               "/notes"),
            ("calendar",  "calendar", "Calendrier",          "/calendrier"),
        ]

    admin_items = [
        ("settings", "settings", "Paramètres", "/parametres"),
    ]

    def nav_link(page_id, icon_name, label, href):
        is_active = active_page == page_id
        return dcc.Link(
            [svg_icon(icon_name, size=17), html.Span(label, style={"marginLeft": "10px"})],
            href=href,
            className=f"nav-link {'active' if is_active else ''}",
        )

    admin_section = []
    if role == "admin":
        admin_section = [
            html.Div("Administration", className="nav-section-label"),
            *[nav_link(*item) for item in admin_items],
        ]

    logo_path = "/assets/img/logo_esp.png"

    return html.Aside(
        [
            html.Div(
                dcc.Link(
                    [
                        html.Div(
                            html.Img(
                                src=logo_path,
                                style={"width": "28px", "height": "28px", "objectFit": "contain"},
                                id="sidebar-logo-img",
                            ),
                            className="brand-icon",
                            style={"background": "white", "padding": "3px"},
                        ),
                        html.Div([
                            html.Span("SGA", className="brand-title"),
                            html.Span("Gestion Académique", className="brand-subtitle"),
                        ], className="brand-name"),
                       
                    ],
                    href="/",
                    className="sidebar-brand-logo",
                    style={"textDecoration": "none"},
                ),
                className="sidebar-brand",
            ),
            html.Div(
                [
                    html.Div(initials, className="user-avatar"),
                    html.Div([
                        html.Div(name, className="user-name"),
                        html.Div(
                            "Administrateur" if role == "admin" else "Enseignant",
                            className="user-role",
                        ),
                    ], className="user-info"),
                ],
                className="sidebar-user",
            ),
            html.Nav(
                [
                    html.Div("Navigation", className="nav-section-label"),
                    *[nav_link(*item) for item in nav_items],
                    *admin_section,
                ],
                className="sidebar-nav",
            ),
            html.Div(
                dcc.Link(
                    [svg_icon("logout", size=17), html.Span("Déconnexion", style={"marginLeft": "10px"})],
                    href="/logout",
                    className="nav-link",
                    style={"color": "rgba(255,255,255,0.6)"},
                ),
                className="sidebar-footer",
            ),
        ],
        className="sga-sidebar",
        id="sidebar",
    )


def topbar(breadcrumbs=None, show_theme_toggle=True):
    crumb_items = []
    if breadcrumbs:
        crumb_items.append(dcc.Link("Accueil", href="/", className="breadcrumb-home"))
        for i, crumb in enumerate(breadcrumbs):
            crumb_items.append(html.Span("/", className="breadcrumb-sep"))
            if isinstance(crumb, tuple):
                label = crumb[0]
                href = crumb[1] if len(crumb) > 1 else None
                if i == len(breadcrumbs) - 1 or href is None:
                    crumb_items.append(html.Span(label, className="breadcrumb-current"))
                else:
                    crumb_items.append(dcc.Link(label, href=href, className="breadcrumb-home"))
            else:
                crumb_items.append(html.Span(crumb, className="breadcrumb-current"))

    actions = []
    
    # Bouton toggle sidebar - toujours visible dans la topbar
    actions.append(
        html.Button(
            svg_icon("menu", 18),
            id="sidebar-toggle-btn",
            className="sidebar-toggle-topbar",
            title="Afficher / masquer la navigation",
            n_clicks=0,
        )
    )

    if show_theme_toggle:
        actions.append(
            html.Button(
                # Deux icônes, CSS cache l'un selon le thème
                [
                    html.Span(svg_icon("sun", 16), id="icon-sun",
                              style={"display": "inline-flex"}),
                    html.Span(svg_icon("moon", 16), id="icon-moon",
                              style={"display": "none"}),
                ],
                className="theme-toggle",
                id="theme-toggle-btn",
                title="Basculer le thème",
                n_clicks=0,
            )
        )

    return html.Div(
        [
            html.Div(crumb_items, className="topbar-breadcrumb"),
            html.Div(actions, className="topbar-actions"),
        ],
        className="sga-topbar",
    )


def confirm_modal(modal_id="confirm-modal", message="Êtes-vous sûr ?",
                  confirm_id="confirm-ok", cancel_id="confirm-cancel",
                  variant="danger"):
    """Modal de confirmation générique réutilisable."""
    btn_cls = f"btn btn-{variant}"
    return html.Div(
        html.Div([
            html.Div([
                html.Div([
                    svg_icon("warning", 20),
                    html.Span("Confirmation", className="modal-title"),
                ], style={"display": "flex", "alignItems": "center", "gap": "8px"}),
            ], className="modal-header"),
            html.Div(
                html.P(message, id=f"{modal_id}-msg",
                       style={"color": "var(--text-secondary)", "fontSize": "14px"}),
                className="modal-body",
            ),
            html.Div([
                html.Button("Annuler", id=cancel_id, className="btn btn-outline", n_clicks=0),
                html.Button("Confirmer", id=confirm_id, className=btn_cls, n_clicks=0),
            ], className="modal-footer"),
        ], className="modal-box", style={"maxWidth": "420px"}),
        className="modal-overlay",
        id=modal_id,
        style={"display": "none"},
    )


def page_header(title, description=None, actions=None):
    return html.Div(
        html.Div([
            html.Div([
                html.H1(title, className="page-title"),
                html.P(description, className="page-desc") if description else None,
            ]),
            html.Div(actions or [],
                     style={"display": "flex", "gap": "8px", "flexWrap": "wrap", "alignItems": "center"}),
        ], className="page-header-inner"),
        className="page-header",
    )


def kpi_card(value, label, icon_name, color_class="blue"):
    return html.Div(
        [
            html.Div(svg_icon(icon_name, size=24), className=f"kpi-icon {color_class}"),
            html.Div([
                html.Div(str(value), className="kpi-value"),
                html.Div(label, className="kpi-label"),
            ], className="kpi-info"),
        ],
        className="kpi-card",
    )


def progress_bar(percent):
    cls = "progress-bar-fill"
    if percent >= 90:
        cls += " success"
    elif percent >= 50:
        cls += ""
    elif percent >= 25:
        cls += " warning"
    else:
        cls += " danger"
    return html.Div(
        html.Div(style={"width": f"{min(percent, 100)}%"}, className=cls),
        className="progress-bar-wrap",
    )


def badge(text, variant="primary"):
    return html.Span(text, className=f"badge badge-{variant}")


def alert(message, variant="info", icon_name=None):
    icons = {"info": "info", "success": "check", "danger": "x", "warning": "warning"}
    icon_name = icon_name or icons.get(variant, "info")
    return html.Div(
        [svg_icon(icon_name, size=16), html.Span(message, style={"marginLeft": "8px"})],
        className=f"alert alert-{variant}",
    )


def empty_state(title, description=None, icon_name="info"):
    return html.Div(
        [
            svg_icon(icon_name, size=48),
            html.H4(title),
            html.P(description) if description else None,
        ],
        className="empty-state",
    )


def main_layout(content, breadcrumbs=None, active_page="dashboard", user=None):
    return html.Div(
        [
            sidebar_layout(active_page=active_page, user=user),
            html.Div(
                [
                    topbar(breadcrumbs=breadcrumbs),
                    html.Main(content, className="page-content"),
                ],
                className="sga-main",
            ),
        ],
        className="sga-layout",
        id="app-root",
    )
