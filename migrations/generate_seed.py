"""
Génère le fichier Excel initial avec des données fictives
dans un contexte sénégalais (UCAD / ESP).
"""

import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
import random
from datetime import date, timedelta
import os


PRENOMS_MASCULINS = [
    "Moussa", "Ibrahima", "Cheikh", "Mamadou", "Abdoulaye",
    "Ousmane", "Modou", "Serigne", "Pape", "El Hadji",
    "Lamine", "Babacar", "Boubacar", "Saliou", "Alioune",
    "Thierno", "Ismaïla", "Malick", "Daouda", "Ousseynou"
]

PRENOMS_FEMININS = [
    "Fatou", "Aminata", "Khady", "Rokhaya", "Ndéye",
    "Mariama", "Aïssatou", "Coumba", "Sokhna", "Mame",
    "Rama", "Awa", "Bineta", "Adja", "Yacine",
    "Astou", "Seynabou", "Marème", "Nabou", "Dieynaba"
]

NOMS_DE_FAMILLE = [
    "Diallo", "Diop", "Ndiaye", "Fall", "Sow",
    "Ba", "Sarr", "Mbaye", "Cissé", "Guèye",
    "Sy", "Kane", "Diouf", "Faye", "Touré",
    "Sané", "Traoré", "Camara", "Kouyaté", "Badji"
]

COURS_ING = [
    ("MATH101", "Analyse et Calcul Différentiel", 45, "Dr. Ibrahima Seck", 4.0, "S1"),
    ("ALGO201", "Algorithmique et Structures de Données", 60, "M. Cheikh Tidiane Ndiaye", 4.0, "S1"),
    ("PROG301", "Programmation Orientée Objet", 45, "Mme Fatou Dieng", 3.0, "S1"),
    ("BD401", "Bases de Données Relationnelles", 45, "Dr. Mamadou Lamine Ba", 3.0, "S2"),
    ("RESEAU501", "Réseaux Informatiques", 40, "M. Aliou Mbodj", 3.0, "S2"),
    ("SYS601", "Systèmes d'Exploitation", 40, "Dr. Ousmane Thiam", 3.0, "S2"),
    ("WEB701", "Développement Web Avancé", 35, "Mme Khady Sall", 2.0, "S3"),
    ("IA801", "Introduction à l'Intelligence Artificielle", 30, "Dr. Abdou Karim Gaye", 2.0, "S3"),
]


def random_date(start_year=2002, end_year=2005):
    start = date(start_year, 1, 1)
    end = date(end_year, 12, 31)
    return start + timedelta(days=random.randint(0, (end - start).days))


def generate_matricule(index, year=2023):
    return f"ESP{year}{str(index).zfill(4)}"


def generate_email(prenom, nom, index):
    prenom_clean = prenom.lower().replace(" ", "").replace("'", "").replace("é", "e").replace("è", "e").replace("ï", "i")
    nom_clean = nom.lower().replace(" ", "").replace("'", "")
    return f"{prenom_clean}.{nom_clean}{index}@esp.sn"


def apply_header_style(cell, bg_color="1E3A5F"):
    cell.font = Font(bold=True, color="FFFFFF", size=11)
    cell.fill = PatternFill(start_color=bg_color, end_color=bg_color, fill_type="solid")
    cell.alignment = Alignment(horizontal="center", vertical="center")
    thin = Side(style="thin", color="CCCCCC")
    cell.border = Border(left=thin, right=thin, top=thin, bottom=thin)


def apply_row_style(cell, even=True):
    color = "F0F4FA" if even else "FFFFFF"
    cell.fill = PatternFill(start_color=color, end_color=color, fill_type="solid")
    cell.alignment = Alignment(horizontal="left", vertical="center")
    thin = Side(style="thin", color="DDDDDD")
    cell.border = Border(left=thin, right=thin, top=thin, bottom=thin)


def generate_excel(output_path):
    wb = openpyxl.Workbook()
    wb.remove(wb.active)

    # Feuille Étudiants
    ws_students = wb.create_sheet("Étudiants")
    student_headers = ["Matricule", "Nom", "Prénom", "Email", "Date de naissance", "Téléphone", "Classe"]
    for col, header in enumerate(student_headers, 1):
        cell = ws_students.cell(row=1, column=col, value=header)
        apply_header_style(cell)

    students_data = []
    index = 1
    for _ in range(40):
        is_female = random.random() > 0.45
        prenom = random.choice(PRENOMS_FEMININS if is_female else PRENOMS_MASCULINS)
        nom = random.choice(NOMS_DE_FAMILLE)
        matricule = generate_matricule(index)
        email = generate_email(prenom, nom, index)
        dob = random_date()
        phone = f"+221 7{random.randint(0,9)} {random.randint(100,999)} {random.randint(10,99)} {random.randint(10,99)}"
        classe = random.choice(["L1-Info", "L2-Info", "L3-Info"])
        row = [matricule, nom, prenom, email, dob.strftime("%d/%m/%Y"), phone, classe]
        students_data.append(row)
        for col, val in enumerate(row, 1):
            cell = ws_students.cell(row=index + 1, column=col, value=val)
            apply_row_style(cell, even=(index % 2 == 0))
        index += 1

    col_widths_students = [15, 15, 15, 30, 15, 20, 12]
    for i, w in enumerate(col_widths_students, 1):
        ws_students.column_dimensions[get_column_letter(i)].width = w
    ws_students.row_dimensions[1].height = 22

    # Feuille Cours
    ws_courses = wb.create_sheet("Cours")
    course_headers = ["Code", "Libellé", "Volume horaire (h)", "Enseignant", "Coefficient", "Semestre"]
    for col, header in enumerate(course_headers, 1):
        cell = ws_courses.cell(row=1, column=col, value=header)
        apply_header_style(cell, bg_color="2D6A4F")

    for row_i, (code, libelle, vh, ens, coef, sem) in enumerate(COURS_ING, 2):
        data = [code, libelle, vh, ens, coef, sem]
        for col, val in enumerate(data, 1):
            cell = ws_courses.cell(row=row_i, column=col, value=val)
            apply_row_style(cell, even=(row_i % 2 == 0))

    col_widths_courses = [12, 40, 18, 30, 12, 10]
    for i, w in enumerate(col_widths_courses, 1):
        ws_courses.column_dimensions[get_column_letter(i)].width = w
    ws_courses.row_dimensions[1].height = 22

    # Feuille Notes (échantillon)
    ws_grades = wb.create_sheet("Notes")
    grade_headers = ["Matricule", "Nom", "Prénom", "Code cours", "Note /20", "Coefficient", "Type", "Date"]
    for col, header in enumerate(grade_headers, 1):
        cell = ws_grades.cell(row=1, column=col, value=header)
        apply_header_style(cell, bg_color="7B2D8B")

    row_i = 2
    for student_row in students_data[:20]:
        for course in random.sample(COURS_ING, 4):
            note = round(random.uniform(5.0, 19.0), 2)
            eval_date = date(2024, random.randint(1, 6), random.randint(1, 28))
            data = [
                student_row[0], student_row[1], student_row[2],
                course[0], note, course[4],
                random.choice(["devoir", "examen"]),
                eval_date.strftime("%d/%m/%Y")
            ]
            for col, val in enumerate(data, 1):
                cell = ws_grades.cell(row=row_i, column=col, value=val)
                apply_row_style(cell, even=(row_i % 2 == 0))
            row_i += 1

    col_widths_grades = [15, 15, 15, 12, 10, 12, 12, 15]
    for i, w in enumerate(col_widths_grades, 1):
        ws_grades.column_dimensions[get_column_letter(i)].width = w
    ws_grades.row_dimensions[1].height = 22

    wb.save(output_path)
    print(f"Fichier Excel généré : {output_path}")
    return output_path


if __name__ == "__main__":
    out = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "donnees_initiales.xlsx")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    generate_excel(out)
