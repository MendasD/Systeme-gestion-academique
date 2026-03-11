"""
Page de connexion.
"""

from dash import html, dcc, Input, Output, State, callback, no_update
import flask
from utils.auth import login_user


def layout():
    return html.Div(
        html.Div(
            [
                html.Div(
                    [
                        html.Div(
                            html.Img(src="data:image/svg+xml,%3Csvg%20xmlns%3D%22http%3A//www.w3.org/2000/svg%22%20viewBox%3D%220%200%2024%2024%22%20width%3D%2226%22%20height%3D%2226%22%20fill%3D%22white%22%20stroke%3D%22none%22%3E%3Cpath%20d%3D%22M12%202L2%207l10%205%2010-5-10-5z%20M2%2017l10%205%2010-5%20M2%2012l10%205%2010-5%22/%3E%3C/svg%3E", style={"width": 26, "height": 26}),
                            className="login-logo-icon",
                        ),
                        html.Div([
                            html.H1("SGA"),
                            html.P("Système de Gestion Académique"),
                        ], className="login-logo-text"),
                    ],
                    className="login-logo",
                ),

                html.H2("Connexion", className="login-title"),
                html.P("Accédez à votre espace de gestion", className="login-subtitle"),

                html.Div(id="login-error"),

                html.Div([
                    html.Label("Identifiant", className="form-label"),
                    dcc.Input(
                        id="login-username",
                        type="text",
                        placeholder="Entrez votre identifiant",
                        className="form-control",
                        debounce=False,
                        autoComplete="username",
                    ),
                ], className="form-group"),

                html.Div([
                    html.Label("Mot de passe", className="form-label"),
                    dcc.Input(
                        id="login-password",
                        type="password",
                        placeholder="Entrez votre mot de passe",
                        className="form-control",
                        debounce=False,
                        autoComplete="current-password",
                    ),
                ], className="form-group"),

                html.Button(
                    "Se connecter",
                    id="login-btn",
                    className="btn btn-primary",
                    style={"width": "100%", "marginTop": "8px", "padding": "11px", "text-align": "center"},
                    n_clicks=0,
                ),

                dcc.Location(id="login-redirect", refresh=True),
            ],
            className="login-card",
        ),
        className="login-page",
    )


def register_callbacks(app):
    @app.callback(
        Output("login-redirect", "href"),
        Output("login-error", "children"),
        Input("login-btn", "n_clicks"),
        State("login-username", "value"),
        State("login-password", "value"),
        prevent_initial_call=True,
    )
    def handle_login(n, username, password):
        if not username or not password:
            return no_update, html.Div(
                "Veuillez renseigner tous les champs.",
                className="alert alert-warning",
                style={"marginBottom": "12px"},
            )

        user = login_user(username.strip(), password)
        if user:
            return "/", None

        return no_update, html.Div(
            "Identifiant ou mot de passe incorrect.",
            className="alert alert-danger",
            style={"marginBottom": "12px"},
        )
