"""
Page Export - Export Excel global multi-feuilles.
Étudiants, notes, présences, cours, statistiques de classe.
"""

import io
from datetime import date

from dash import html, dcc, Input, Output, no_update
import flask

from components import main_layout, page_header, svg_icon, badge, empty_state
from models import get_session as get_db, Student, Course, Session as CourseSession, Attendance, Grade


def get_export_stats():
    """Compte rapide des données disponibles."""
    db = get_db()
    try:
        return {
            "etudiants": db.query(Student).filter_by(is_active=True).count(),
            "cours": db.query(Course).filter_by(is_active=True).count(),
            "seances": db.query(CourseSession).count(),
            "notes": db.query(Grade).count(),
            "absences": db.query(Attendance).filter_by(statut="absent").count(),
        }
    finally:
        db.close()


def generate_global_excel() -> bytes:
    """Génère un fichier Excel multi-feuilles avec toutes les données."""
    db = get_db()
    try:
        import openpyxl
        from openpyxl.styles import (
            PatternFill, Font, Alignment, Border, Side, numbers
        )
        from openpyxl.utils import get_column_letter

        wb = openpyxl.Workbook()
        wb.remove(wb.active)  # Supprime la feuille vide par défaut

        # Couleurs et styles
        HEADER_FILL = PatternFill("solid", fgColor="1E3A5F")
        ALT_FILL    = PatternFill("solid", fgColor="F0F4FA")
        HEADER_FONT = Font(name="Calibri", bold=True, color="FFFFFF", size=11)
        CELL_FONT   = Font(name="Calibri", size=10)
        BOLD_FONT   = Font(name="Calibri", bold=True, size=10)
        CENTER      = Alignment(horizontal="center", vertical="center", wrap_text=True)
        LEFT        = Alignment(horizontal="left",  vertical="center")
        THIN        = Side(style="thin", color="DDDDDD")
        BORDER      = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)

        def style_header_row(ws, row_num, col_count):
            for col in range(1, col_count + 1):
                cell = ws.cell(row=row_num, column=col)
                cell.fill   = HEADER_FILL
                cell.font   = HEADER_FONT
                cell.alignment = CENTER
                cell.border = BORDER

        def style_data_row(ws, row_num, col_count, alt=False):
            for col in range(1, col_count + 1):
                cell = ws.cell(row=row_num, column=col)
                if alt:
                    cell.fill = ALT_FILL
                cell.font      = CELL_FONT
                cell.alignment = LEFT
                cell.border    = BORDER

        def auto_width(ws, min_w=10, max_w=40):
            for col_cells in ws.columns:
                max_len = max((len(str(c.value or "")) for c in col_cells), default=0)
                ws.column_dimensions[get_column_letter(col_cells[0].column)].width = \
                    min(max(max_len + 3, min_w), max_w)

        def add_title(ws, title, col_count):
            ws.merge_cells(f"A1:{get_column_letter(col_count)}1")
            cell = ws["A1"]
            cell.value     = title
            cell.font      = Font(name="Calibri", bold=True, size=13, color="1E3A5F")
            cell.alignment = CENTER
            ws.row_dimensions[1].height = 28

        # Feuille 1 - Étudiants
        ws1 = wb.create_sheet("Étudiants")
        ws1.freeze_panes = "A3"
        headers = ["Matricule", "Nom", "Prénom", "Email", "Téléphone",
                   "Classe", "Date naissance", "Année entrée"]
        add_title(ws1, f"Liste des Étudiants — Export {date.today().strftime('%d/%m/%Y')}",
                  len(headers))
        ws1.append(headers)
        style_header_row(ws1, 2, len(headers))

        students = db.query(Student).filter_by(is_active=True).order_by(
            Student.classe, Student.nom).all()
        for i, s in enumerate(students):
            row = [
                s.matricule, s.nom, s.prenom,
                s.email or "", s.telephone or "",
                s.classe or "", 
                s.date_naissance.strftime("%d/%m/%Y") if s.date_naissance else "",
                s.annee_entree or "",
            ]
            ws1.append(row)
            style_data_row(ws1, i + 3, len(headers), alt=(i % 2 == 1))
        auto_width(ws1)

        # Feuille 2 - Notes détaillées
        ws2 = wb.create_sheet("Notes")
        ws2.freeze_panes = "A3"
        headers2 = ["Matricule", "Nom", "Prénom", "Classe",
                    "Code Cours", "Matière", "Note /20", "Coefficient",
                    "Type éval.", "Date éval."]
        add_title(ws2, "Notes et Évaluations", len(headers2))
        ws2.append(headers2)
        style_header_row(ws2, 2, len(headers2))

        grades = (
            db.query(Grade, Student, Course)
            .join(Student, Grade.student_id == Student.id)
            .join(Course, Grade.course_id == Course.id)
            .filter(Student.is_active == True)
            .order_by(Student.classe, Student.nom, Course.code)
            .all()
        )
        for i, (g, s, c) in enumerate(grades):
            row2 = [
                s.matricule, s.nom, s.prenom, s.classe or "",
                c.code, c.libelle,
                round(g.note, 2) if g.note is not None else "",
                g.coefficient,
                g.type_evaluation or "examen",
                g.date_evaluation.strftime("%d/%m/%Y") if g.date_evaluation else "",
            ]
            ws2.append(row2)
            row_obj = ws2.cell(row=i + 3, column=7)  # Note
            if g.note is not None:
                color = ("C8F7C5" if g.note >= 14 else
                         "FEF9E7" if g.note >= 10 else "FDEDEC")
                row_obj.fill = PatternFill("solid", fgColor=color)
            style_data_row(ws2, i + 3, len(headers2), alt=(i % 2 == 1))
        auto_width(ws2)

        # Feuille 3 - Moyennes par étudiant
        ws3 = wb.create_sheet("Moyennes générales")
        ws3.freeze_panes = "A3"
        headers3 = ["Matricule", "Nom", "Prénom", "Classe",
                    "Moyenne /20", "Appréciation", "Absences", "Taux abs. %"]
        add_title(ws3, "Récapitulatif des Moyennes", len(headers3))
        ws3.append(headers3)
        style_header_row(ws3, 2, len(headers3))

        all_students = db.query(Student).filter_by(is_active=True).order_by(
            Student.classe, Student.nom).all()
        for i, s in enumerate(all_students):
            # Calcul moyenne pondérée
            student_grades = (
                db.query(Grade, Course)
                .join(Course, Grade.course_id == Course.id)
                .filter(Grade.student_id == s.id, Grade.note.isnot(None))
                .all()
            )
            if student_grades:
                total_pts = sum(g.note * c.coefficient for g, c in student_grades)
                total_coef = sum(c.coefficient for _, c in student_grades)
                moy = round(total_pts / total_coef, 2) if total_coef > 0 else None
            else:
                moy = None

            appreciation = ""
            if moy is not None:
                appreciation = ("Très Bien" if moy >= 16 else
                                "Bien" if moy >= 14 else
                                "Assez Bien" if moy >= 12 else
                                "Passable" if moy >= 10 else "Insuffisant")

            total_sess = db.query(CourseSession).count()
            nb_abs = db.query(Attendance).filter_by(
                student_id=s.id, statut="absent").count()
            taux_abs = round(nb_abs / total_sess * 100, 1) if total_sess > 0 else 0

            row3 = [
                s.matricule, s.nom, s.prenom, s.classe or "",
                moy if moy is not None else "N/A",
                appreciation, nb_abs, taux_abs,
            ]
            ws3.append(row3)
            style_data_row(ws3, i + 3, len(headers3), alt=(i % 2 == 1))
            # Coloration de la moyenne
            moy_cell = ws3.cell(row=i + 3, column=5)
            moy_cell.font = BOLD_FONT
            if moy is not None:
                moy_cell.fill = PatternFill("solid", fgColor=(
                    "C8F7C5" if moy >= 14 else
                    "FEF9E7" if moy >= 10 else "FDEDEC"
                ))
        auto_width(ws3)

        # Feuille 4 - Présences / Absences par séance
        ws4 = wb.create_sheet("Présences")
        ws4.freeze_panes = "A3"
        headers4 = ["Date", "Cours", "Matricule", "Nom", "Prénom",
                    "Classe", "Statut", "Motif"]
        add_title(ws4, "Registre des Présences", len(headers4))
        ws4.append(headers4)
        style_header_row(ws4, 2, len(headers4))

        presences = (
            db.query(Attendance, Student, CourseSession, Course)
            .join(Student, Attendance.student_id == Student.id)
            .join(CourseSession, Attendance.session_id == CourseSession.id)
            .join(Course, CourseSession.course_id == Course.id)
            .order_by(CourseSession.date.desc(), Student.nom)
            .all()
        )
        for i, (att, s, sess, c) in enumerate(presences):
            row4 = [
                sess.date.strftime("%d/%m/%Y") if sess.date else "",
                f"{c.code} — {c.libelle}",
                s.matricule, s.nom, s.prenom, s.classe or "",
                att.statut.upper(),
                att.motif or "",
            ]
            ws4.append(row4)
            style_data_row(ws4, i + 3, len(headers4), alt=(i % 2 == 1))
            statut_cell = ws4.cell(row=i + 3, column=7)
            if att.statut == "absent":
                statut_cell.fill = PatternFill("solid", fgColor="FDEDEC")
                statut_cell.font = Font(name="Calibri", color="C0392B", bold=True, size=10)
            else:
                statut_cell.fill = PatternFill("solid", fgColor="D8F3DC")
                statut_cell.font = Font(name="Calibri", color="2D6A4F", bold=True, size=10)
        auto_width(ws4)

        # Feuille 5 — Cours et progression
        ws5 = wb.create_sheet("Cours")
        ws5.freeze_panes = "A3"
        headers5 = ["Code", "Intitulé", "Enseignant", "Volume horaire",
                    "Heures effectuées", "Progression %", "Séances", "Coefficient", "Semestre"]
        add_title(ws5, "Catalogue des Cours", len(headers5))
        ws5.append(headers5)
        style_header_row(ws5, 2, len(headers5))

        from sqlalchemy import func
        courses = db.query(Course).filter_by(is_active=True).order_by(Course.code).all()
        for i, c in enumerate(courses):
            heures = db.query(func.sum(CourseSession.duree)).filter_by(
                course_id=c.id).scalar() or 0
            nb_sess = db.query(CourseSession).filter_by(course_id=c.id).count()
            pct = round(heures / c.volume_horaire * 100, 1) if c.volume_horaire > 0 else 0
            row5 = [
                c.code, c.libelle, c.enseignant or "—",
                c.volume_horaire, round(heures, 1), min(pct, 100),
                nb_sess, c.coefficient, c.semestre or "—",
            ]
            ws5.append(row5)
            style_data_row(ws5, i + 3, len(headers5), alt=(i % 2 == 1))
            pct_cell = ws5.cell(row=i + 3, column=6)
            pct_cell.font = BOLD_FONT
            pct_cell.fill = PatternFill("solid", fgColor=(
                "C8F7C5" if pct >= 90 else "FEF9E7" if pct >= 50 else "FDEDEC"
            ))
        auto_width(ws5)

        # Feuille 6 — Tableau de bord par classe
        ws6 = wb.create_sheet("Stats par classe")
        ws6.freeze_panes = "A3"
        headers6 = ["Classe", "Nb étudiants", "Moyenne classe",
                    "Meilleure moyenne", "Moins bonne", "Taux absences %"]
        add_title(ws6, "Statistiques par Classe", len(headers6))
        ws6.append(headers6)
        style_header_row(ws6, 2, len(headers6))

        classes = db.query(Student.classe).filter(
            Student.is_active == True, Student.classe.isnot(None)
        ).distinct().order_by(Student.classe).all()

        for i, (classe,) in enumerate(classes):
            class_students = db.query(Student).filter_by(
                is_active=True, classe=classe).all()
            moyennes = []
            for st in class_students:
                st_grades = (
                    db.query(Grade, Course)
                    .join(Course, Grade.course_id == Course.id)
                    .filter(Grade.student_id == st.id, Grade.note.isnot(None))
                    .all()
                )
                if st_grades:
                    pts = sum(g.note * c.coefficient for g, c in st_grades)
                    coef = sum(c.coefficient for _, c in st_grades)
                    moyennes.append(pts / coef if coef > 0 else 0)

            total_sess = db.query(CourseSession).count()
            total_abs = sum(
                db.query(Attendance).filter_by(
                    student_id=st.id, statut="absent").count()
                for st in class_students
            )
            total_att = total_sess * len(class_students)
            taux_abs = round(total_abs / total_att * 100, 1) if total_att > 0 else 0

            row6 = [
                classe,
                len(class_students),
                round(sum(moyennes) / len(moyennes), 2) if moyennes else "N/A",
                round(max(moyennes), 2) if moyennes else "N/A",
                round(min(moyennes), 2) if moyennes else "N/A",
                taux_abs,
            ]
            ws6.append(row6)
            style_data_row(ws6, i + 3, len(headers6), alt=(i % 2 == 1))
        auto_width(ws6)

        # Sauvegarde
        buf = io.BytesIO()
        wb.save(buf)
        return buf.getvalue()
    finally:
        db.close()


def export_card(title, description, icon_name, href, sheets_info, stats_key, count):
    return html.Div([
        html.Div([
            html.Div([
                html.Div(svg_icon(icon_name, 22), style={
                    "width": "44px", "height": "44px",
                    "background": "var(--primary-ultra-light)",
                    "borderRadius": "var(--radius-sm)",
                    "display": "flex", "alignItems": "center",
                    "justifyContent": "center", "flexShrink": 0,
                }),
                html.Div([
                    html.H3(title, style={"fontSize": "14px", "fontWeight": "700",
                                          "marginBottom": "2px"}),
                    html.P(description, style={"fontSize": "12px",
                                               "color": "var(--text-secondary)"}),
                ]),
            ], style={"display": "flex", "gap": "12px",
                       "alignItems": "flex-start", "marginBottom": "12px"}),

            html.Div([
                html.Span(f"{count} enregistrement(s)",
                          className="badge badge-primary"),
            ], style={"marginBottom": "12px"}),

            html.Div([
                html.Div([
                    html.Span("Feuilles incluses :", style={"fontSize": "11px",
                                                              "fontWeight": "600",
                                                              "color": "var(--text-secondary)"}),
                    *[html.Span(s, style={
                        "fontSize": "10px", "padding": "2px 7px",
                        "background": "var(--primary-ultra-light)",
                        "color": "var(--primary)", "borderRadius": "4px",
                        "fontWeight": "500",
                    }) for s in sheets_info],
                ], style={"display": "flex", "flexWrap": "wrap", "gap": "4px",
                           "alignItems": "center", "marginBottom": "12px"}),
            ]),

            html.A(
                [svg_icon("download", 15),
                 html.Span("Télécharger Excel", style={"marginLeft": "6px"})],
                href=href,
                className="btn btn-primary",
                style={"width": "100%", "justifyContent": "center"},
            ),
        ], className="card-body"),
    ], className="card")


def layout(user=None):
    stats = get_export_stats()
    today_str = date.today().strftime("%d/%m/%Y")

    content = html.Div([
        page_header("Export des données",
                    f"Exportez les données au format Excel — Généré le {today_str}"),

        # Vue d'ensemble
        html.Div([
            _stat_pill(stats["etudiants"], "Étudiants", "students"),
            _stat_pill(stats["cours"], "Cours", "courses"),
            _stat_pill(stats["seances"], "Séances", "sessions"),
            _stat_pill(stats["notes"], "Notes", "grades"),
            _stat_pill(stats["absences"], "Absences", "attendance"),
        ], style={
            "display": "flex", "flexWrap": "wrap", "gap": "12px",
            "marginBottom": "24px",
        }),

        # Export principal complet
        html.Div([
            html.Div([
                html.Div([
                    html.Div(svg_icon("export", 24), style={
                        "width": "40px", "height": "40px",
                        "background": "var(--primary)",
                        "borderRadius": "var(--radius)",
                        "display": "flex", "alignItems": "center",
                        "justifyContent": "center", "flexShrink": 0,
                        "marginLeft": "8px", "color": "#fff",
                    }),
                    html.Div([
                        html.H2("Export complet", style={"fontSize": "18px",
                                                          "fontWeight": "800",
                                                          "marginBottom": "4px"}),
                        html.P("Toutes les données en un seul fichier Excel multi-feuilles, "
                               "mis en forme avec couleurs et statistiques.",
                               style={"fontSize": "13px",
                                      "color": "var(--text-secondary)"}),
                    ]),
                ], style={"display": "flex", "gap": "16px", "alignItems": "center",
                           "flex": "1"}),

                html.Div([
                    html.Div([
                        *[html.Span(s, style={
                            "padding": "4px 10px", "fontSize": "11px", "fontWeight": "600",
                            "background": "var(--primary-ultra-light)",
                            "color": "var(--primary)", "borderRadius": "20px",
                        }) for s in ["Étudiants", "Notes", "Moyennes", "Présences",
                                     "Cours", "Stats classes"]],
                    ], style={"display": "flex", "flexWrap": "wrap",
                               "gap": "6px", "marginBottom": "12px", "marginTop": "8px", "marginRight": "8px"}),
                    html.A(
                        [svg_icon("download", 16),
                         html.Span("Télécharger l'export complet",
                                    style={"marginLeft": "8px"})],
                        href="/api/export/global",
                        className="btn btn-primary",
                        style={"gap": "0", "justifyContent": "center", "width": "95%", "marginBottom": "5px"},
                    ),
                ]),
            ], style={"display": "flex", "gap": "24px", "flexWrap": "wrap",
                       "alignItems": "center"}),
        ], className="card", style={"marginBottom": "20px",
                                     "borderLeft": "4px solid var(--primary)"}),

        # Infos sur le fichier
        html.Div([
            html.Div([
                html.Div([svg_icon("info", 18),
                          html.Span("À propos de l'export",
                                     style={"marginLeft": "8px"})],
                         className="card-title"),
            ], className="card-header"),
            html.Div([
                html.Div([
                    _info_item("chart", "6 feuilles Excel",
                               "Chaque type de donnée dans sa propre feuille"),
                    _info_item("edit", "Mise en forme automatique",
                               "En-têtes colorés, lignes alternées, notes en couleur"),
                    _info_item("analytics", "Calculs inclus",
                               "Moyennes pondérées, taux d'absences, progression des cours"),
                    _info_item("filter", "Données filtrées",
                               "Seuls les étudiants et cours actifs sont inclus"),
                ], style={"display": "grid",
                           "gridTemplateColumns": "repeat(auto-fill, minmax(220px, 1fr))",
                           "gap": "12px"}),
            ], className="card-body"),
        ], className="card"),

        html.Div(id="export-msg"),
    ])

    return main_layout(content=content, breadcrumbs=[("Export",)],
                       active_page="export", user=user)


def _stat_pill(count, label, icon_name):
    return html.Div([
        svg_icon(icon_name, 16),
        html.Span(str(count), style={"fontWeight": "800", "fontSize": "18px",
                                      "color": "var(--primary)"}),
        html.Span(label, style={"fontSize": "12px", "color": "var(--text-secondary)"}),
    ], style={
        "display": "flex", "alignItems": "center", "gap": "8px",
        "padding": "10px 16px", "background": "var(--bg-card)",
        "border": "1px solid var(--border)", "borderRadius": "var(--radius)",
        "boxShadow": "var(--shadow-sm)",
    })


def _info_item(icon_name, title, desc):
    # utilise un icône SVG plutôt qu'un emoji pour l'affichage
    return html.Div([
        svg_icon(icon_name, 20),
        html.Div([
            html.Span(title, style={"fontWeight": "600", "fontSize": "13px",
                                     "display": "block"}),
            html.Span(desc, style={"fontSize": "11px", "color": "var(--text-secondary)"}),
        ]),
    ], style={"display": "flex", "gap": "10px", "alignItems": "flex-start"})


def register_callbacks(app):
    pass  # Les exports se font via Flask routes dans app.py
