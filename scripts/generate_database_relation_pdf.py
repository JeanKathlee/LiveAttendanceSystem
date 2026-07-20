from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    PageBreak,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)


OUT = "output/pdf/database_file_relationship_guide.pdf"
PAGE_W, PAGE_H = landscape(A4)
MARGIN = 0.42 * inch


def styles():
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "title",
            parent=base["Title"],
            fontName="Helvetica-Bold",
            fontSize=25,
            leading=30,
            textColor=colors.HexColor("#17324D"),
            alignment=TA_CENTER,
            spaceAfter=12,
        ),
        "subtitle": ParagraphStyle(
            "subtitle",
            parent=base["BodyText"],
            fontSize=11,
            leading=15,
            textColor=colors.HexColor("#425466"),
            alignment=TA_CENTER,
            spaceAfter=14,
        ),
        "h1": ParagraphStyle(
            "h1",
            parent=base["Heading1"],
            fontName="Helvetica-Bold",
            fontSize=16,
            leading=20,
            textColor=colors.HexColor("#17324D"),
            spaceBefore=8,
            spaceAfter=8,
        ),
        "h2": ParagraphStyle(
            "h2",
            parent=base["Heading2"],
            fontName="Helvetica-Bold",
            fontSize=12,
            leading=15,
            textColor=colors.HexColor("#7A1F2B"),
            spaceBefore=8,
            spaceAfter=5,
        ),
        "body": ParagraphStyle(
            "body",
            parent=base["BodyText"],
            fontSize=9.2,
            leading=12.2,
            textColor=colors.HexColor("#22303C"),
            spaceAfter=5,
        ),
        "small": ParagraphStyle(
            "small",
            parent=base["BodyText"],
            fontSize=8,
            leading=10.5,
            textColor=colors.HexColor("#334155"),
        ),
        "header": ParagraphStyle(
            "header",
            parent=base["BodyText"],
            fontName="Helvetica-Bold",
            fontSize=8,
            leading=10.5,
            textColor=colors.white,
        ),
        "code": ParagraphStyle(
            "code",
            parent=base["Code"],
            fontName="Courier",
            fontSize=7.4,
            leading=9.2,
            textColor=colors.HexColor("#111827"),
        ),
        "box": ParagraphStyle(
            "box",
            parent=base["BodyText"],
            fontSize=8.6,
            leading=11.2,
            textColor=colors.HexColor("#152238"),
            alignment=TA_CENTER,
        ),
    }


S = styles()


def p(text, style="body"):
    return Paragraph(text, S[style])


def table(rows, widths, header=True, font_size=7.6):
    data = []
    for row_index, row in enumerate(rows):
        row_style = "header" if header and row_index == 0 else "small"
        data.append([p(str(cell), row_style) for cell in row])
    t = Table(data, colWidths=widths, repeatRows=1 if header else 0)
    cmd = [
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#CBD5E1")),
        ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), font_size),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
    ]
    if header:
        cmd += [
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#17324D")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ]
    t.setStyle(TableStyle(cmd))
    return t


def footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 7.5)
    canvas.setFillColor(colors.HexColor("#64748B"))
    canvas.drawString(MARGIN, 0.25 * inch, "LiveAttendanceSystem - database.py relationship guide")
    canvas.drawRightString(PAGE_W - MARGIN, 0.25 * inch, f"Page {doc.page}")
    canvas.restoreState()


def page_template():
    frame = Frame(
        MARGIN,
        0.42 * inch,
        PAGE_W - 2 * MARGIN,
        PAGE_H - 0.84 * inch,
        leftPadding=0,
        rightPadding=0,
        topPadding=0,
        bottomPadding=0,
    )
    return PageTemplate(id="main", frames=[frame], onPage=footer)


def file_relation_page(story):
    story.append(p("Database.py File Relationship Guide", "title"))
    story.append(
        p(
            "How the backend, frontend templates, CSV files, database tables, and face engine work together.",
            "subtitle",
        )
    )
    story.append(p("The Short Version", "h1"))
    story.append(
        p(
            "<b>backend/database.py</b> is the data layer. It knows PostgreSQL, table names, CSV formats, SQL queries, attendance logs, reports, schedules, and student records. Other files call it instead of writing SQL themselves."
        )
    )
    rows = [
        ["File", "Main responsibility", "Relationship to database.py"],
        ["backend/main.py", "FastAPI routes, pages, APIs, WebSocket", "Imports many functions from database.py and calls them when users upload CSVs, register faces, scan attendance, view dashboard data, or export reports."],
        ["backend/face_engine.py", "Face detection and embedding extraction", "Produces face vectors. database.py saves those vectors in students.face_centroid and loads them for matching."],
        ["frontend/templates/admin_dashboard.html", "Admin UI, CSV upload buttons, reports, users, schedules", "Uses fetch() to call main.py API routes. Those routes then call database.py."],
        ["frontend/templates/registration.html", "Student face registration camera page", "Sends captured images to /api/register. main.py extracts embeddings and database.py saves the vector."],
        ["frontend/templates/attendance.html", "Live attendance scanner", "Uses WebSocket /ws/authenticate. main.py checks schedules/enrollment and logs attendance through database.py."],
        ["frontend/static/style.css", "Visual styling", "No direct database relationship; it only styles templates that trigger database-backed actions."],
        ["*.csv sample files", "Example import data", "Uploaded CSV data is parsed by database.py and inserted into PostgreSQL tables."],
        ["requirements.txt", "Python dependencies", "Includes psycopg2-binary and pgvector, which database.py needs to talk to PostgreSQL and store face vectors."],
        ["launch_windows.ps1", "Starts the server", "Runs backend.main:app. On startup, main.py calls database.py schema setup."],
    ]
    story.append(table(rows, [1.75 * inch, 2.15 * inch, 5.4 * inch]))


def architecture_page(story):
    story.append(PageBreak())
    story.append(p("Architecture Flow", "h1"))
    story.append(p("Most actions follow the same pattern: browser page -> FastAPI route -> database.py -> PostgreSQL.", "body"))
    rows = [
        ["User action", "Frontend file", "Route in main.py", "database.py function(s)", "Database table(s)"],
        ["Upload students CSV", "admin_dashboard.html", "POST /api/admin/import", "import_students_from_csv()", "students"],
        ["Upload course offerings", "admin_dashboard.html", "POST /api/admin/import-offerings", "import_course_offerings_from_csv()", "course_offerings"],
        ["Upload course roster", "admin_dashboard.html", "POST /api/admin/import-roster", "import_course_roster_from_csv()", "course_rosters, students"],
        ["Upload lab schedule", "admin_dashboard.html", "POST /api/admin/import-schedule", "import_schedule_from_csv()", "class_schedules"],
        ["Register face", "registration.html", "POST /api/register", "save_vector_to_db()", "students.face_centroid"],
        ["Scan attendance", "attendance.html", "WebSocket /ws/authenticate", "get_active_schedule_for_lab(), is_student_enrolled(), get_attendance_state(), log_attendance()", "class_schedules, course_rosters, students, attendance_logs"],
        ["View dashboard", "admin_dashboard.html", "GET /api/dashboard/stats", "get_dashboard_stats()", "students, course_offerings, class_schedules, attendance_logs"],
        ["Export reports", "admin_dashboard.html", "GET /api/export/{kind}.csv", "export_named_csv(), to_csv()", "students, course_offerings, class_schedules, course_rosters"],
    ]
    story.append(table(rows, [1.35 * inch, 1.35 * inch, 1.65 * inch, 3.25 * inch, 1.7 * inch]))
    story.append(Spacer(1, 8))
    story.append(p("Runtime Chain", "h2"))
    chain = [
        ["launch_windows.ps1", "starts", "uvicorn backend.main:app"],
        ["backend/main.py", "mounts", "frontend templates and static CSS"],
        ["backend/main.py", "imports", "database.py functions"],
        ["database.py", "connects to", "PostgreSQL face_recognition database"],
        ["database.py", "stores/retrieves", "students, vectors, rosters, schedules, logs, reports"],
    ]
    story.append(table(chain, [2.2 * inch, 1.1 * inch, 5.8 * inch], header=False))


def csv_page(story):
    story.append(PageBreak())
    story.append(p("CSV Files And Database Tables", "h1"))
    story.append(p("The CSV files are setup data. After upload, the data lives in PostgreSQL. The app does not keep reading the CSV every time.", "body"))
    rows = [
        ["CSV type", "Accepted headers", "Parsed by", "Saved into", "Purpose"],
        ["Student roster", "ID, StudentID, Student ID, id_number; First Name; Last Name; optional Course/Program, Year Level, Student Photo", "import_students_from_csv()", "students", "Creates master student records. Students can exist before their faces are registered."],
        ["Course offerings", "Offering ID or Subject Code; Offer Code; Course Name; optional Instructor, Room, Is Active", "import_course_offerings_from_csv()", "course_offerings", "Creates official course/subject records."],
        ["Course roster", "ID or Student ID; First Name; Last Name; Offer Code or Course Code; optional Course Name, Section", "import_course_roster_from_csv()", "course_rosters and sometimes students", "Connects students to courses. Used to decide whether a scan is authorized."],
        ["Class schedule", "Offer Code or Course Code; Laboratory; Day; Start Time; End Time; optional Course Name, Section", "import_schedule_from_csv()", "class_schedules", "Defines when a course is active in a lab."],
    ]
    story.append(table(rows, [1.25 * inch, 3.05 * inch, 1.85 * inch, 1.5 * inch, 1.75 * inch]))
    story.append(Spacer(1, 8))
    story.append(p("Important CSV Note", "h2"))
    story.append(
        p(
            "The sample file student_sample.csv uses a header named student_number, but import_students_from_csv() does not currently accept student_number. Use ID or Student ID for student roster imports unless the code is updated."
        )
    )


def database_function_page(story):
    story.append(PageBreak())
    story.append(p("database.py Function Groups", "h1"))
    rows = [
        ["Group", "Functions", "What they do"],
        ["Connection and parsing", "get_db_connection(), normalize_header(), get_csv_value(), parse_weekday(), parse_time_value()", "Connects to PostgreSQL and normalizes incoming CSV/time/day data."],
        ["Schema setup", "ensure_schedule_schema()", "Creates/updates extra tables and columns required by schedules, events, reports, and student metadata."],
        ["Terms", "get_academic_terms(), save_academic_term()", "Stores semester and school year records."],
        ["Students and face data", "get_all_registered_faces(), save_vector_to_db(), get_all_students(), get_student_by_id(), import_students_from_csv(), add_single_student(), soft_delete_user()", "Creates students, saves face embeddings, loads registered faces, and hides deleted users."],
        ["Offerings and rosters", "import_course_offerings_from_csv(), get_course_offerings(), save_course_offering(), import_course_roster_from_csv(), get_course_rosters(), save_course_roster()", "Creates courses and enrolls students in those courses."],
        ["Schedules", "import_schedule_from_csv(), get_class_schedules(), save_class_schedule(), get_laboratories(), get_active_schedule_for_lab()", "Controls what class is active in each lab right now."],
        ["Attendance", "is_student_enrolled(), get_attendance_state(), log_attendance(), get_recent_attendance(), get_logs_for_session(), delete_log(), soft_delete_session()", "Authorizes scans, decides TIME IN/TIME OUT, and manages attendance history."],
        ["Reports and exports", "get_dashboard_stats(), get_report_rows(), attendance_status(), to_csv(), export_named_csv()", "Builds dashboard numbers, reports, and CSV downloads."],
        ["Events", "get_events(), save_event(), delete_event()", "Manages non-class attendance sessions."],
    ]
    story.append(table(rows, [1.45 * inch, 3.85 * inch, 4.05 * inch]))


def table_relation_page(story):
    story.append(PageBreak())
    story.append(p("Database Table Relationships", "h1"))
    story.append(p("These are the practical relationships you need to understand when debugging imports or attendance.", "body"))
    rows = [
        ["Table", "Key fields", "Connects to", "Used for"],
        ["students", "id_number, first_name, last_name, face_centroid, is_active", "course_rosters.student_id_number, attendance_logs.student_id_number", "Master list and registered face vectors."],
        ["course_offerings", "offer_code, course_name, instructor, room, is_active", "course_rosters.course_code, class_schedules.course_code", "Course names and codes used by rosters and schedules."],
        ["course_rosters", "student_id_number, course_code, section", "students and course_offerings", "Authorization: is this student enrolled in this course?"],
        ["class_schedules", "course_code, laboratory, weekday, start_time, end_time, term_id", "course_offerings, academic_terms, attendance_logs schedule metadata", "Finds the active class for the selected lab and current time."],
        ["attendance_logs", "student_id_number, log_type, timestamp, session_name, course_code, laboratory", "students and schedules", "Actual TIME IN/TIME OUT history."],
        ["academic_terms", "semester, school_year, is_current", "class_schedules.term_id", "Keeps schedules organized by semester."],
        ["events", "event_name, venue, event_date, start_time, end_time", "attendance sessions through event session name", "Non-class attendance sessions."],
    ]
    story.append(table(rows, [1.35 * inch, 2.5 * inch, 2.6 * inch, 2.9 * inch]))
    story.append(Spacer(1, 8))
    story.append(p("Mental Model", "h2"))
    story.append(
        p(
            "students are people. course_offerings are subjects. course_rosters say which people belong to which subjects. class_schedules say when and where those subjects happen. attendance_logs are the actual scans."
        )
    )


def attendance_flow_page(story):
    story.append(PageBreak())
    story.append(p("Live Attendance Flow", "h1"))
    rows = [
        ["Step", "File/function", "What happens"],
        ["1", "attendance.html", "Browser opens the camera and sends frames through WebSocket /ws/authenticate."],
        ["2", "backend/main.py websocket_endpoint()", "Receives each frame and asks database.py for schedule and known student data."],
        ["3", "database.py get_active_schedule_for_lab()", "Finds the active schedule for the selected lab based on current day/time."],
        ["4", "face_engine.py extract_embedding_from_bytes()", "Turns the camera image into a face embedding."],
        ["5", "face_engine.py match_face()", "Compares the embedding against known vectors loaded from database.py."],
        ["6", "database.py is_student_enrolled()", "Checks whether the matched student belongs to the active course/section."],
        ["7", "database.py get_attendance_state()", "Decides TIME IN, TIME OUT, COMPLETED, or ERROR."],
        ["8", "database.py log_attendance()", "Saves the attendance record and optional photo evidence into attendance_logs."],
        ["9", "attendance.html", "Shows success, unauthorized, already done, or searching status."],
    ]
    story.append(table(rows, [0.55 * inch, 3.0 * inch, 5.75 * inch]))
    story.append(Spacer(1, 8))
    story.append(p("Why database.py matters here", "h2"))
    story.append(
        p(
            "The face engine can recognize a face, but database.py decides what that recognition means for attendance: who the student is, whether the class is active, whether the student is enrolled, and whether the scan should be TIME IN or TIME OUT."
        )
    )


def troubleshooting_page(story):
    story.append(PageBreak())
    story.append(p("Where To Look When Something Breaks", "h1"))
    rows = [
        ["Problem", "Check this file first", "Then check"],
        ["Server will not start", "launch_windows.ps1", "requirements.txt, backend/main.py, PostgreSQL status"],
        ["Database connection error", "backend/database.py DB_CONFIG", "PostgreSQL user/database/password, DB_HOST env var"],
        ["CSV upload fails", "backend/database.py import_*_from_csv()", "frontend/templates/admin_dashboard.html upload function and CSV headers"],
        ["Student not found", "backend/database.py import_students_from_csv(), get_student_by_id()", "students table and uploaded roster CSV"],
        ["Face registration fails", "backend/main.py /api/register", "backend/face_engine.py and database.py save_vector_to_db()"],
        ["Attendance says unauthorized", "database.py is_student_enrolled()", "course_rosters table, schedule section/course code"],
        ["No active schedule", "database.py get_active_schedule_for_lab()", "class_schedules table, selected lab, day, start/end time"],
        ["Dashboard numbers wrong", "database.py get_dashboard_stats()", "attendance_logs, students, course_offerings, class_schedules"],
        ["Export wrong data", "database.py export_named_csv(), get_report_rows()", "admin_dashboard.html export buttons"],
    ]
    story.append(table(rows, [2.0 * inch, 3.0 * inch, 4.3 * inch]))
    story.append(Spacer(1, 8))
    story.append(p("Best Study Order", "h2"))
    story.append(
        table(
            [
                ["1", "backend/main.py", "See the routes and understand what pages/API endpoints exist."],
                ["2", "backend/database.py", "Follow each route into the database function it calls."],
                ["3", "frontend/templates/admin_dashboard.html", "See which buttons call which API endpoints."],
                ["4", "frontend/templates/registration.html and attendance.html", "Understand camera upload and live WebSocket scanning."],
                ["5", "backend/face_engine.py", "Understand how face embeddings are created and matched."],
            ],
            [0.55 * inch, 3.0 * inch, 5.75 * inch],
        )
    )


def build():
    doc = BaseDocTemplate(
        OUT,
        pagesize=landscape(A4),
        leftMargin=MARGIN,
        rightMargin=MARGIN,
        topMargin=MARGIN,
        bottomMargin=MARGIN,
    )
    doc.addPageTemplates([page_template()])
    story = []
    file_relation_page(story)
    architecture_page(story)
    csv_page(story)
    database_function_page(story)
    table_relation_page(story)
    attendance_flow_page(story)
    troubleshooting_page(story)
    doc.build(story)


if __name__ == "__main__":
    build()
