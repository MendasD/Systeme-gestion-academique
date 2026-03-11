"""
Fonctions utilitaires : requêtes agrégées, calculs statistiques,
génération de fichiers Excel template, export PDF.
"""

import io
import os
from datetime import date, datetime
import pandas as pd
from sqlalchemy import func
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import cm
from reportlab.platypus import (
    SimpleDocTemplate, Table, TableStyle, Paragraph,
    Spacer, HRFlowable
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT

from models import get_session, Student, Course, Session, Attendance, Grade


def get_course_progress(course_id: int) -> dict:
    """Retourne les heures effectuées vs prévues pour un cours."""
    db = get_session()
    try:
        course = db.query(Course).filter_by(id=course_id).first()
        if not course:
            return {}
        done = db.query(func.sum(Session.duree)).filter_by(course_id=course_id).scalar() or 0
        return {
            "code": course.code,
            "libelle": course.libelle,
            "heures_prevues": course.volume_horaire,
            "heures_effectuees": float(done),
            "pourcentage": round(min(float(done) / course.volume_horaire * 100, 100), 1)
            if course.volume_horaire > 0 else 0,
        }
    finally:
        db.close()


def get_student_dashboard(student_id: int) -> dict:
    """Calcule les stats complètes d'un étudiant."""
    db = get_session()
    try:
        student = db.query(Student).filter_by(id=student_id).first()
        if not student:
            return {}

        total_sessions = db.query(Session).count()
        absences = db.query(Attendance).filter_by(student_id=student_id, statut="absent").count()

        taux_absenteisme = round(absences / total_sessions * 100, 1) if total_sessions > 0 else 0

        grades = db.query(Grade).filter_by(student_id=student_id).all()
        if grades:
            total_weighted = sum(g.note * g.coefficient for g in grades if g.note is not None)
            total_coef = sum(g.coefficient for g in grades if g.note is not None)
            moyenne = round(total_weighted / total_coef, 2) if total_coef > 0 else None
        else:
            moyenne = None

        grades_by_course = {}
        for g in grades:
            course = db.query(Course).filter_by(id=g.course_id).first()
            if course:
                key = course.code
                if key not in grades_by_course:
                    grades_by_course[key] = {"libelle": course.libelle, "notes": []}
                if g.note is not None:
                    grades_by_course[key]["notes"].append(g.note)

        for key in grades_by_course:
            notes = grades_by_course[key]["notes"]
            grades_by_course[key]["moyenne"] = round(sum(notes) / len(notes), 2) if notes else None

        return {
            "student": {
                "id": student.id,
                "matricule": student.matricule,
                "nom": student.nom,
                "prenom": student.prenom,
                "email": student.email,
                "classe": student.classe,
                "date_naissance": student.date_naissance,
            },
            "total_sessions": total_sessions,
            "absences": absences,
            "taux_absenteisme": taux_absenteisme,
            "moyenne_generale": moyenne,
            "notes_par_cours": grades_by_course,
        }
    finally:
        db.close()


def get_class_stats() -> dict:
    """Statistiques générales pour le tableau de bord principal."""
    db = get_session()
    try:
        nb_students = db.query(Student).filter_by(is_active=True).count()
        nb_courses = db.query(Course).filter_by(is_active=True).count()
        nb_sessions = db.query(Session).count()
        total_absences = db.query(Attendance).filter_by(statut="absent").count()

        grades = db.query(Grade).filter(Grade.note.isnot(None)).all()
        moyenne_globale = None
        if grades:
            total = sum(g.note * g.coefficient for g in grades)
            coef = sum(g.coefficient for g in grades)
            moyenne_globale = round(total / coef, 2) if coef > 0 else None

        return {
            "nb_students": nb_students,
            "nb_courses": nb_courses,
            "nb_sessions": nb_sessions,
            "total_absences": total_absences,
            "moyenne_globale": moyenne_globale,
        }
    finally:
        db.close()


def generate_grade_template(course_id: int) -> bytes:
    """Génère un fichier Excel template pour la saisie des notes."""
    db = get_session()
    try:
        course = db.query(Course).filter_by(id=course_id).first()
        students = db.query(Student).filter_by(is_active=True).order_by(Student.nom).all()

        output = io.BytesIO()
        with pd.ExcelWriter(output, engine="xlsxwriter") as writer:
            data = {
                "ID": [s.id for s in students],
                "Matricule": [s.matricule for s in students],
                "Nom": [s.nom for s in students],
                "Prénom": [s.prenom for s in students],
                "Note /20": [""] * len(students),
                "Commentaire": [""] * len(students),
            }
            df = pd.DataFrame(data)
            df.to_excel(writer, sheet_name="Notes", index=False)

            workbook = writer.book
            worksheet = writer.sheets["Notes"]

            header_fmt = workbook.add_format({
                "bold": True, "bg_color": "#1E3A5F", "font_color": "white",
                "border": 1, "align": "center", "valign": "vcenter"
            })
            locked_fmt = workbook.add_format({"locked": True, "bg_color": "#F0F4FA", "border": 1})
            unlocked_fmt = workbook.add_format({"locked": False, "bg_color": "#FFFDE7", "border": 1})

            for col, header in enumerate(df.columns):
                worksheet.write(0, col, header, header_fmt)

            for row in range(1, len(students) + 1):
                for col in range(4):
                    worksheet.write(row, col, df.iloc[row - 1, col], locked_fmt)
                worksheet.write(row, 4, "", unlocked_fmt)
                worksheet.write(row, 5, "", unlocked_fmt)

            worksheet.set_column("A:A", 8)
            worksheet.set_column("B:B", 14)
            worksheet.set_column("C:D", 16)
            worksheet.set_column("E:E", 12)
            worksheet.set_column("F:F", 30)

            meta_sheet = workbook.add_worksheet("Métadonnées")
            meta_sheet.write("A1", "course_id")
            meta_sheet.write("B1", course_id)
            meta_sheet.write("A2", "course_code")
            meta_sheet.write("B2", course.code if course else "")
            meta_sheet.write("A3", "course_libelle")
            meta_sheet.write("B3", course.libelle if course else "")
            meta_sheet.write("A4", "date_generation")
            meta_sheet.write("B4", datetime.now().strftime("%d/%m/%Y %H:%M"))

        return output.getvalue()
    finally:
        db.close()


def import_grades_from_excel(file_bytes: bytes) -> tuple[int, list[str]]:
    """
    Importe les notes depuis un fichier Excel uploadé.
    Retourne (nombre importées, liste d'erreurs).
    """
    errors = []
    count = 0
    db = get_session()
    try:
        xl = pd.ExcelFile(io.BytesIO(file_bytes))

        course_id = None
        if "Métadonnées" in xl.sheet_names:
            meta = xl.parse("Métadonnées", header=None)
            meta_dict = dict(zip(meta.iloc[:, 0], meta.iloc[:, 1]))
            course_id = int(meta_dict.get("course_id", 0))

        if not course_id:
            errors.append("Métadonnées manquantes : course_id introuvable.")
            return 0, errors

        course = db.query(Course).filter_by(id=course_id).first()
        if not course:
            errors.append(f"Cours introuvable (id={course_id}).")
            return 0, errors

        df = xl.parse("Notes")
        for _, row in df.iterrows():
            student_id = row.get("ID")
            note_val = row.get("Note /20")

            if pd.isna(student_id) or pd.isna(note_val):
                continue

            try:
                note = float(note_val)
                if not (0 <= note <= 20):
                    errors.append(f"Note hors plage pour étudiant ID {int(student_id)} : {note}")
                    continue
            except (ValueError, TypeError):
                errors.append(f"Note invalide pour étudiant ID {student_id} : {note_val}")
                continue

            existing = db.query(Grade).filter_by(
                student_id=int(student_id),
                course_id=course_id,
                type_evaluation="examen"
            ).first()

            if existing:
                existing.note = note
                existing.commentaire = str(row.get("Commentaire", "") or "")
            else:
                db.add(Grade(
                    student_id=int(student_id),
                    course_id=course_id,
                    note=note,
                    coefficient=course.coefficient,
                    type_evaluation="examen",
                    date_evaluation=date.today(),
                    commentaire=str(row.get("Commentaire", "") or ""),
                ))
            count += 1

        db.commit()
    except Exception as e:
        db.rollback()
        errors.append(f"Erreur critique : {str(e)}")
    finally:
        db.close()

    return count, errors


def generate_bulletin_pdf(student_id: int) -> bytes:
    """Génère un bulletin de notes PDF pour un étudiant."""
    stats = get_student_dashboard(student_id)
    if not stats:
        return b""

    student = stats["student"]
    output = io.BytesIO()
    doc = SimpleDocTemplate(
        output,
        pagesize=A4,
        leftMargin=2*cm, rightMargin=2*cm,
        topMargin=2*cm, bottomMargin=2*cm
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("Title", parent=styles["Heading1"],
                                  fontSize=16, alignment=TA_CENTER,
                                  textColor=colors.HexColor("#1E3A5F"))
    subtitle_style = ParagraphStyle("Sub", parent=styles["Normal"],
                                     fontSize=10, alignment=TA_CENTER,
                                     textColor=colors.grey)
    section_style = ParagraphStyle("Section", parent=styles["Heading2"],
                                    fontSize=12, textColor=colors.HexColor("#1E3A5F"))

    story = []

    # ── En-tête avec logo ESP ──────────────────────────────────────
    import os as _os
    logo_path = _os.path.join(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))),
                              "assets", "img", "logo_esp.png")
    if _os.path.exists(logo_path):
        from reportlab.platypus import Image as RLImage
        logo = RLImage(logo_path, width=1.8*cm, height=1.8*cm, kind="proportional")
        header_data = [[
            logo,
            [
                Paragraph("ÉCOLE SUPÉRIEURE POLYTECHNIQUE", title_style),
                Paragraph("Université Cheikh Anta Diop de Dakar", subtitle_style),
            ],
            ""
        ]]
        header_table = Table(header_data, colWidths=[2.5*cm, 12*cm, 3*cm])
        header_table.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("ALIGN", (1, 0), (1, 0), "CENTER"),
        ]))
        story.append(header_table)
    else:
        story.append(Paragraph("ÉCOLE SUPÉRIEURE POLYTECHNIQUE", title_style))
        story.append(Paragraph("Université Cheikh Anta Diop de Dakar", subtitle_style))

    story.append(Spacer(1, 0.4*cm))
    story.append(HRFlowable(width="100%", thickness=2, color=colors.HexColor("#1E3A5F")))
    story.append(Spacer(1, 0.2*cm))
    story.append(Paragraph("BULLETIN DE NOTES", title_style))
    story.append(Spacer(1, 0.5*cm))

    info_data = [
        ["Matricule :", student["matricule"], "Classe :", student.get("classe", "")],
        ["Nom :", student["nom"], "Prénom :", student["prenom"]],
        ["Email :", student.get("email", ""), "Date de naissance :",
         student["date_naissance"].strftime("%d/%m/%Y") if student.get("date_naissance") else ""],
    ]
    info_table = Table(info_data, colWidths=[3.5*cm, 6*cm, 3.5*cm, 4.5*cm])
    info_table.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("ROWBACKGROUNDS", (0, 0), (-1, -1), [colors.HexColor("#F0F4FA"), colors.white]),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.lightgrey),
        ("PADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(info_table)
    story.append(Spacer(1, 0.5*cm))

    story.append(Paragraph("Résultats par matière", section_style))
    story.append(Spacer(1, 0.2*cm))

    grade_header = [["Matière", "Libellé", "Moyenne /20", "Appréciation"]]
    grade_rows = []
    for code, data in stats["notes_par_cours"].items():
        moy = data.get("moyenne")
        if moy is not None:
            if moy >= 16:
                appreciation = "Très Bien"
            elif moy >= 14:
                appreciation = "Bien"
            elif moy >= 12:
                appreciation = "Assez Bien"
            elif moy >= 10:
                appreciation = "Passable"
            else:
                appreciation = "Insuffisant"
            grade_rows.append([code, data["libelle"], f"{moy:.2f}", appreciation])

    if grade_rows:
        table_data = grade_header + grade_rows
        grades_table = Table(table_data, colWidths=[2.5*cm, 8*cm, 3*cm, 4*cm])
        grade_style = TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E3A5F")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.HexColor("#F0F4FA"), colors.white]),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.lightgrey),
            ("ALIGN", (2, 0), (2, -1), "CENTER"),
            ("PADDING", (0, 0), (-1, -1), 5),
        ])
        grades_table.setStyle(grade_style)
        story.append(grades_table)

    story.append(Spacer(1, 0.5*cm))

    summary_data = [
        ["Moyenne Générale", f"{stats['moyenne_generale']:.2f} / 20" if stats["moyenne_generale"] else "N/A"],
        ["Taux d'absentéisme", f"{stats['taux_absenteisme']} %"],
        ["Nombre d'absences", f"{stats['absences']} / {stats['total_sessions']} séances"],
    ]
    summary_table = Table(summary_data, colWidths=[8*cm, 9.5*cm])
    summary_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#E8F0FE")),
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 10),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.lightgrey),
        ("PADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(summary_table)

    story.append(Spacer(1, 1*cm))
    today = date.today().strftime("%d/%m/%Y")
    story.append(Paragraph(f"Document généré le {today}", subtitle_style))

    doc.build(story)
    return output.getvalue()
