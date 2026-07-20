from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    Image,
    KeepTogether,
    ListFlowable,
    ListItem,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output" / "pdf" / "Live_Attendance_System_Complete_Documentation.pdf"

GREEN = colors.HexColor("#0E6655")
GOLD = colors.HexColor("#D4AF37")
TEXT = colors.HexColor("#2C3E50")
MUTED = colors.HexColor("#6D7A7C")
LIGHT = colors.HexColor("#F3F6F5")
BORDER = colors.HexColor("#DDE4E2")


def styles():
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "Title",
            parent=base["Title"],
            fontName="Helvetica-Bold",
            fontSize=25,
            leading=31,
            textColor=GREEN,
            alignment=TA_CENTER,
            spaceAfter=18,
        ),
        "subtitle": ParagraphStyle(
            "Subtitle",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=12,
            leading=18,
            textColor=TEXT,
            alignment=TA_CENTER,
            spaceAfter=10,
        ),
        "h1": ParagraphStyle(
            "H1",
            parent=base["Heading1"],
            fontName="Helvetica-Bold",
            fontSize=17,
            leading=22,
            textColor=GREEN,
            spaceBefore=10,
            spaceAfter=8,
        ),
        "h2": ParagraphStyle(
            "H2",
            parent=base["Heading2"],
            fontName="Helvetica-Bold",
            fontSize=12.5,
            leading=16,
            textColor=TEXT,
            spaceBefore=8,
            spaceAfter=5,
        ),
        "body": ParagraphStyle(
            "Body",
            parent=base["BodyText"],
            fontName="Helvetica",
            fontSize=9.2,
            leading=13,
            textColor=TEXT,
            alignment=TA_LEFT,
            spaceAfter=6,
        ),
        "small": ParagraphStyle(
            "Small",
            parent=base["BodyText"],
            fontName="Helvetica",
            fontSize=8,
            leading=10.5,
            textColor=MUTED,
            spaceAfter=4,
        ),
        "code": ParagraphStyle(
            "Code",
            parent=base["Code"],
            fontName="Courier",
            fontSize=8,
            leading=10,
            textColor=TEXT,
            backColor=colors.HexColor("#F8FAF9"),
            borderColor=BORDER,
            borderWidth=0.5,
            borderPadding=5,
            spaceAfter=8,
        ),
        "toc": ParagraphStyle(
            "TOC",
            parent=base["BodyText"],
            fontName="Helvetica",
            fontSize=9.2,
            leading=13,
            textColor=TEXT,
            leftIndent=10,
        ),
    }


S = styles()


def p(text, style="body"):
    return Paragraph(text, S[style])


def bullets(items):
    return ListFlowable(
        [ListItem(p(item), bulletColor=GREEN) for item in items],
        bulletType="bullet",
        leftIndent=16,
        bulletFontName="Helvetica",
        bulletFontSize=8,
    )


def table(data, widths=None, header=True):
    t = Table(data, colWidths=widths, hAlign="LEFT", repeatRows=1 if header else 0)
    style = [
        ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), 7.8),
        ("LEADING", (0, 0), (-1, -1), 9.5),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]
    if header:
        style += [
            ("BACKGROUND", (0, 0), (-1, 0), GREEN),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ]
    for row in range(1, len(data), 2):
        style.append(("BACKGROUND", (0, row), (-1, row), colors.HexColor("#FBFCFC")))
    t.setStyle(TableStyle(style))
    return t


def section(title):
    return [p(title, "h1")]


def page_footer(canvas, doc):
    canvas.saveState()
    width, height = A4
    canvas.setStrokeColor(BORDER)
    canvas.line(doc.leftMargin, 0.55 * inch, width - doc.rightMargin, 0.55 * inch)
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(MUTED)
    canvas.drawString(doc.leftMargin, 0.35 * inch, "Live Face Recognition Attendance & Registration System")
    canvas.drawRightString(width - doc.rightMargin, 0.35 * inch, f"Page {doc.page}")
    canvas.restoreState()


def add_architecture_image(story):
    img_path = ROOT / "flat_full_architecture_1779632466688.png"
    if img_path.exists():
        story.append(Spacer(1, 6))
        story.append(Image(str(img_path), width=6.6 * inch, height=3.6 * inch, kind="proportional"))
        story.append(p("Figure 1. High-level project architecture included with the repository.", "small"))


def build_story():
    story = []

    story += [
        Spacer(1, 1.1 * inch),
        p("Live Face Recognition Attendance & Registration System", "title"),
        p("Complete Project Documentation", "subtitle"),
        p("A school-ready attendance kiosk and admin platform using FastAPI, PostgreSQL, InsightFace, WebSockets, CSV management, reports, and event attendance.", "subtitle"),
        Spacer(1, 0.35 * inch),
        table(
            [
                ["Project", "LiveAttendanceSystem"],
                ["Repository", "JeanKathlee/LiveAttendanceSystem"],
                ["Primary Users", "Admin, faculty, students, kiosk operator"],
                ["Prepared For", "Class presentation and system defense"],
                ["Generated File", OUT.name],
            ],
            widths=[1.55 * inch, 4.85 * inch],
            header=False,
        ),
        Spacer(1, 0.4 * inch),
        p("Document Status", "h2"),
        p("This document describes the current implemented system. It intentionally separates completed features from future enhancements so the project can be presented clearly and honestly.", "body"),
        PageBreak(),
    ]

    story += section("Table of Contents")
    toc_items = [
        "1. Executive Summary",
        "2. Project Objectives",
        "3. Implemented Functionalities",
        "4. System Architecture",
        "5. Technology Stack",
        "6. Database and Data Model",
        "7. Authentication and Roles",
        "8. Admin Dashboard",
        "9. Setup Workflow and CSV Import",
        "10. Student, Course, Schedule, and Enrollment Management",
        "11. Face Registration",
        "12. Attendance Kiosk and Validation",
        "13. Event Attendance",
        "14. Attendance Logs, Reports, and Exports",
        "15. Installation and Deployment",
        "16. Security, Privacy, and Limitations",
        "17. Demo Script and Defense Notes",
        "18. Future Enhancements",
    ]
    story += [p(item, "toc") for item in toc_items]
    story.append(PageBreak())

    story += section("1. Executive Summary")
    story.append(p("The Live Face Recognition Attendance & Registration System is a local web-based attendance platform designed for school use. It combines a browser-based attendance kiosk, an admin dashboard, student face registration, schedule validation, course enrollment validation, attendance logs, photo evidence, CSV import/export, reports, and event attendance management."))
    story.append(p("The system is built as a working prototype suitable for classroom presentation and capstone-style demonstration. Its central mechanism is real-time face recognition: the kiosk captures webcam frames, sends them to the backend through WebSockets, extracts face embeddings using InsightFace, compares them with registered student face vectors, validates the student's class or event context, and records attendance."))
    story.append(p("The daily use case is intentionally simple: once admin data is prepared, students do not log in. They walk to the kiosk, face the camera, and the system records attendance automatically if all validation checks pass."))

    story += section("2. Project Objectives")
    story.append(bullets([
        "Reduce manual attendance checking and prevent common proxy attendance scenarios.",
        "Provide a live kiosk interface that can record attendance using face recognition.",
        "Allow school administrators to import and manage official student, course, schedule, and enrollment records.",
        "Validate attendance against face match, course enrollment, active schedule, room, and duplicate log rules.",
        "Provide attendance evidence through captured images and exportable reports.",
        "Support class attendance and separate school event attendance workflows.",
        "Run locally on school-controlled hardware and operate without requiring cloud recognition services.",
    ]))

    story += section("3. Implemented Functionalities")
    story.append(p("The following matrix summarizes the current implementation status. Features listed as implemented are present in the codebase and exposed through backend routes, templates, or kiosk behavior."))
    story.append(table(
        [
            ["Area", "Implemented Capability", "Notes"],
            ["Authentication", "Admin and faculty password login", "Hardcoded demo credentials are used for prototype presentation."],
            ["Student attendance", "No student login required", "Students use the kiosk camera only."],
            ["Face registration", "Student lookup, camera capture, multiple images, vector save", "Captures 15 snapshots and stores a centroid vector."],
            ["Dashboard", "Stats widgets, active classes, attendance rate, recent logs, daily chart", "Designed for admin overview."],
            ["Student management", "Add, edit/update, delete, search, import CSV, export CSV", "Supports ID, names, program, year level, photo URL, face status."],
            ["Course management", "Add, edit, delete, search, import CSV, export CSV", "Supports subject code, offer code, course name, instructor, room."],
            ["Schedule management", "Add, edit, delete, import CSV, conflict checks", "Schedules use one weekday per row; grouped MWF/TTH strings are future work."],
            ["Enrollment", "Assign students to course offerings manually or by CSV", "Used for attendance validation."],
            ["Attendance kiosk", "Live camera, schedule mode, event mode, active logs", "Uses WebSocket face recognition."],
            ["Validation", "Face match, schedule, room/lab, enrollment, duplicate state", "Returns success, unauthorized, already done, or error states."],
            ["Logs", "Session logs, photo evidence, filtering, soft deletion", "Admin can inspect captured evidence."],
            ["Reports", "Filtered attendance report and CSV download", "Supports date, course, room, student, status filters."],
            ["Event attendance", "Event CRUD and event kiosk mode", "Event attendance uses face recognition without course enrollment requirement."],
            ["CSV export", "Students, courses, schedules, enrollments, attendance", "Available from CSV Export and report pages."],
        ],
        widths=[1.35 * inch, 2.35 * inch, 2.7 * inch],
    ))

    story += section("4. System Architecture")
    story.append(p("The application follows a straightforward local full-stack architecture. The browser handles the user interface and webcam capture, the FastAPI backend handles business logic and recognition, and PostgreSQL stores official records, face vectors, schedules, rosters, attendance logs, and events."))
    story.append(bullets([
        "Frontend templates: admin_login.html, admin_dashboard.html, registration.html, attendance.html.",
        "Static styling: frontend/static/style.css plus page-level responsive styles.",
        "Backend application: backend/main.py exposes HTML routes, REST APIs, and the live WebSocket route.",
        "Database layer: backend/database.py contains PostgreSQL schema setup, imports, CRUD helpers, reports, and exports.",
        "Face engine: backend/face_engine.py wraps InsightFace Buffalo_SC using CPU execution.",
    ]))
    add_architecture_image(story)

    story += section("5. Technology Stack")
    story.append(table(
        [
            ["Layer", "Technology", "Purpose"],
            ["Frontend", "HTML5, CSS3, Vanilla JavaScript", "Admin UI, registration flow, camera control, kiosk screen."],
            ["Realtime transport", "WebSocket", "Streams captured frames and receives recognition responses."],
            ["Backend", "FastAPI", "Routes, APIs, WebSocket endpoint, role checks."],
            ["Validation models", "Pydantic", "Request data validation for admin entities."],
            ["Database", "PostgreSQL", "Stores students, courses, schedules, rosters, events, and logs."],
            ["Vector storage", "pgvector", "Stores 512-dimensional face embeddings when extension is enabled."],
            ["Face recognition", "InsightFace Buffalo_SC", "Face detection and embedding extraction."],
            ["Inference", "ONNX Runtime CPU", "Runs models locally without a GPU."],
            ["Deployment scripts", "PowerShell and Bash", "Windows launch and Raspberry Pi/Linux deployment support."],
        ],
        widths=[1.35 * inch, 1.9 * inch, 3.15 * inch],
    ))

    story += section("6. Database and Data Model")
    story.append(p("The current data model uses PostgreSQL tables for both academic data and attendance evidence. Schema migration is handled defensively with CREATE TABLE IF NOT EXISTS and ALTER TABLE ADD COLUMN IF NOT EXISTS for newer fields."))
    story.append(table(
        [
            ["Table", "Main Fields", "Purpose"],
            ["students", "id, first_name, last_name, id_number, face_centroid, course_program, year_level, student_photo, is_active, registered_at", "Master student records and registered face profile state."],
            ["attendance_logs", "student_id_number, log_type, timestamp, photo_evidence, session_name, schedule_id, course_code, course_name, section, laboratory, event_id, is_active", "Stores TIME IN/TIME OUT logs and evidence."],
            ["academic_terms", "semester, school_year, is_current", "Controls which schedules are treated as current."],
            ["course_offerings", "offering_id, offer_code, course_name, instructor, room, is_active", "Official course offerings."],
            ["course_rosters", "student_id_number, course_code, course_name, section", "Enrollment list used to validate class attendance."],
            ["class_schedules", "course_code, course_name, section, laboratory, weekday, start_time, end_time, term_id, is_active", "Lab schedule used by the kiosk."],
            ["events", "event_name, venue, event_date, start_time, end_time, is_active", "School event attendance sessions."],
        ],
        widths=[1.35 * inch, 3.25 * inch, 1.8 * inch],
    ))

    story += section("7. Authentication and Roles")
    story.append(p("The system includes a simple role-based admin login. Accounts are configured in backend/main.py for prototype use. Admin users can access the complete dashboard, while faculty users are limited to student management behavior."))
    story.append(table(
        [
            ["Role", "Access"],
            ["Admin", "Dashboard, attendance logs, photo gallery, schedules and rosters, registered users, reports, exports, events, face registration link."],
            ["Faculty", "Student management view for adding/updating student records."],
            ["Student", "No login required for attendance. A student may register a face profile only after their ID exists in the roster."],
        ],
        widths=[1.4 * inch, 5.0 * inch],
    ))
    story.append(p("Prototype limitation: password recovery, OAuth, hashed account storage, and admin face recognition login are not implemented. These should be treated as future production hardening tasks.", "small"))

    story += section("8. Admin Dashboard")
    story.append(p("The admin dashboard is the central control panel for managing school data and reviewing attendance. The landing Dashboard tab provides a presentation-friendly overview instead of forcing faculty to inspect raw logs immediately."))
    story.append(bullets([
        "Total Students - count of active students.",
        "Total Courses - count of active course offerings.",
        "Total Schedules - count of active class schedules.",
        "Today's Attendance - distinct students logged today.",
        "Active Classes - currently valid classes based on weekday/time and active term.",
        "Attendance Rate - today's attendance divided by total active students.",
        "Daily Attendance chart - recent attendance volume by day.",
        "Recent Attendance Logs - latest attendance activity with course and room details.",
    ]))

    story += section("9. Setup Workflow and CSV Import")
    story.append(p("The admin setup area is presented as a guided Class Setup Flow. This makes the data preparation process easier to defend during presentation because the upload order follows the real school data dependency chain."))
    story.append(table(
        [
            ["Step", "Action", "Reason"],
            ["1", "Set active semester and school year", "Schedules are tied to the active academic term."],
            ["2", "Upload course offerings", "Defines official course names and offer codes."],
            ["3", "Upload class roster", "Assigns students to course offerings."],
            ["4", "Upload lab schedule", "Connects course offerings to room/lab, day, and time."],
            ["5", "Register student faces", "Stores biometric vectors after student identity is verified from roster."],
        ],
        widths=[0.55 * inch, 2.1 * inch, 3.75 * inch],
    ))

    story += section("10. Student, Course, Schedule, and Enrollment Management")
    story.append(p("Student Management supports adding and updating student profiles, importing a master roster, filtering by name/ID, and checking face registration status. Student records now include Student ID, first name, last name, program, year level, photo URL, registration date, and face profile status."))
    story.append(p("Course Management uses Course Offerings. Each offering includes subject code, offer code, course name, instructor, room, and active status. The offering code is used as the link between schedule rows and roster rows."))
    story.append(p("Schedule Management creates active lab schedules. Each schedule includes academic term, course code, course name, section, laboratory/room, weekday, start time, and end time. The system prevents overlapping schedules in the same room/lab for the same term and weekday."))
    story.append(p("Enrollment Management is implemented through Course Rosters. Each roster row connects a student ID to a course offering and optional section. During class attendance, the kiosk checks whether the recognized student is enrolled in the active course before logging attendance."))

    story += section("11. Face Registration")
    story.append(p("Face registration is a controlled process. Students cannot register a face profile unless their student ID already exists in the master roster. This prevents unauthorized people from adding themselves to the face database."))
    story.append(table(
        [
            ["Step", "System Behavior"],
            ["Search Student", "Student enters ID number. Backend checks the master student table."],
            ["Open Camera", "Browser requests camera permission and starts preview."],
            ["Capture Multiple Images", "The frontend captures 15 images using an HTML5 canvas."],
            ["Extract Embeddings", "Backend decodes each image and extracts face embeddings through InsightFace."],
            ["Save Face Data", "The system averages valid embeddings into a normalized centroid and stores it in PostgreSQL."],
            ["Confirm Status", "Student appears as Registered when face_centroid is present."],
        ],
        widths=[1.55 * inch, 4.85 * inch],
    ))

    story += section("12. Attendance Kiosk and Validation")
    story.append(p("The attendance kiosk is the screen intended to be displayed outside or inside a classroom. It supports two modes: Scheduled Class and School Event. Scheduled Class mode validates against room/lab schedule and enrollment. School Event mode records event attendance using face recognition without checking course enrollment."))
    story.append(table(
        [
            ["Validation Check", "Scheduled Class Mode", "Event Mode"],
            ["Face matches student", "Required", "Required"],
            ["Student exists and has face profile", "Required", "Required"],
            ["Student enrolled in course", "Required", "Not required"],
            ["Current time within schedule", "Required", "Event session selection used"],
            ["Correct room/laboratory", "Required", "Venue is event metadata"],
            ["No duplicate attendance", "TIME IN -> TIME OUT -> COMPLETED", "TIME IN -> TIME OUT -> COMPLETED"],
        ],
        widths=[2.0 * inch, 2.2 * inch, 2.2 * inch],
    ))
    story.append(p("The WebSocket response controls the visual feedback: green for successful log, red for unauthenticated or unauthorized, orange for already completed, and white/yellow while searching or identifying."))

    story += section("13. Event Attendance")
    story.append(p("Event Attendance is a separate admin module for activities such as symposiums, seminars, intramurals, and school programs. Admins can create events with a name, venue, date, start time, and end time. The kiosk can then switch to School Event mode and select the event session."))
    story.append(p("Event attendance reuses the same face recognition mechanism, student lookup, duplicate prevention, and attendance log storage. This keeps the project modular while avoiding a second recognition pipeline."))

    story += section("14. Attendance Logs, Reports, and Exports")
    story.append(p("Attendance Logs are grouped by session. A session may represent an active class schedule or an event session. Admins can expand sessions, inspect individual student TIME IN/TIME OUT records, view photo evidence, delete records softly, and export session attendance as CSV."))
    story.append(p("Reports provide a filtered view of attendance with Date, Student ID, Student Name, Course, Room, Time In, Time Out, Status, and Session. Status values include Present, Late, and Incomplete."))
    story.append(table(
        [
            ["Export Type", "Contents"],
            ["Students", "Student ID, last name, first name, program, year level, face status, registration date, photo URL."],
            ["Courses", "Subject code, offer code, course name, instructor, room, active status."],
            ["Schedules", "Term, course code, course name, section, laboratory, weekday, start time, end time."],
            ["Enrollments", "Student ID, last name, first name, course code, course name, section."],
            ["Attendance", "Filtered attendance report with status and session metadata."],
        ],
        widths=[1.4 * inch, 5.0 * inch],
    ))

    story += section("15. CSV Formats")
    story.append(p("The system accepts CSV files because school records are commonly maintained as spreadsheets. The importer is flexible with common header variants but the following formats are recommended."))
    csv_sections = [
        ("Student CSV", "ID,First Name,Last Name,Course/Program,Year Level,Student Photo\nDEMO0001,Alex,Sample,BSIT,1,"),
        ("Course Offering CSV", "Subject Code,Course Name,Offer Code,Instructor,Room\nIT,Web Development,11012,Instructor Name,IC1001"),
        ("Course Roster CSV", "ID,First Name,Last Name,Offer Code\nDEMO0001,Alex,Sample,11012"),
        ("Class Schedule CSV", "Offer Code,Course Name,Laboratory,Day,Start Time,End Time\n11012,Web Development,IC1001,Monday,9:00 AM,10:00 AM"),
    ]
    for title, code in csv_sections:
        story.append(p(title, "h2"))
        story.append(p(code.replace("\n", "<br/>"), "code"))

    story += section("16. Installation and Deployment")
    story.append(p("Windows local startup:"))
    story.append(p('cd "C:\\Users\\MY PC\\Downloads\\AttendanceSystem-Live-main\\AttendanceSystem-Live-main"<br/>.\\launch_windows.ps1', "code"))
    story.append(p("Manual FastAPI startup:"))
    story.append(p(".\\.venv\\Scripts\\python.exe -m uvicorn backend.main:app --host 0.0.0.0 --port 8001", "code"))
    story.append(p("Linux/Raspberry Pi startup:"))
    story.append(p("chmod +x launch.sh<br/>./launch.sh", "code"))
    story.append(p("Raspberry Pi deployment is supported by pi_deploy.sh. The script installs system packages, creates the PostgreSQL database, initializes tables, configures optional standalone kiosk launch behavior, and creates desktop shortcuts."))
    story.append(p("Important database note: PostgreSQL must be running, the face_recognition database must exist, and pgvector should be enabled for native vector storage. If pgvector is unavailable, the application may print an adapter warning and fall back to native array handling where possible."))

    story += section("17. Security, Privacy, and Limitations")
    story.append(p("This is a working school prototype, not a hardened production identity system. It should be presented as functional and extensible, with security hardening planned for a final institutional deployment."))
    story.append(bullets([
        "Hardcoded demo credentials should be replaced with hashed database-backed accounts.",
        "HTTPS should be enabled before mobile or remote camera use outside localhost.",
        "Role permissions should be expanded for real faculty/admin account management.",
        "Face anti-spoofing and liveness detection are not implemented.",
        "Forgot password and admin face-recognition login are not implemented.",
        "Grouped schedule strings such as MWF/TTH are not implemented; schedules use one weekday per row.",
        "Admin Settings UI is not implemented; some values remain configured in code.",
        "Biometric data must be protected according to school policy and applicable privacy rules.",
    ]))

    story += section("18. Demo Script and Defense Notes")
    story.append(p("Recommended presentation flow:"))
    story.append(bullets([
        "Open Admin Dashboard and show the summary widgets.",
        "Explain the Class Setup Flow: term, offerings, rosters, schedules.",
        "Show Student Management and point out registered vs pending face status.",
        "Register a demo student face using the registration page.",
        "Open the Attendance Kiosk in Scheduled Class mode and select a lab.",
        "Scan the registered student and show TIME IN / TIME OUT behavior.",
        "Return to Admin Dashboard, open Attendance Logs, and show photo evidence.",
        "Generate a report and export CSV.",
        "Show Event Attendance and explain how school programs use the same face recognition pipeline.",
    ]))
    story.append(p("Suggested defense wording:"))
    story.append(p("The implemented prototype strongly focuses on the main objective: reliable face-recognition attendance with schedule, room, enrollment, duplicate, and evidence validation. Administrative analytics, CSV exports, reports, and event attendance have been added to make the system presentable as a realistic school workflow. Production-grade account recovery, full settings management, and grouped schedule notation remain future enhancements.", "body"))

    story += section("19. Future Enhancements")
    story.append(table(
        [
            ["Enhancement", "Reason"],
            ["Admin face recognition login", "Adds biometric authentication for administrators."],
            ["Forgot password and account recovery", "Needed for production usability."],
            ["Admin Settings UI", "Allows non-developers to tune room, camera, time window, threshold, and school information."],
            ["Grouped schedule input MWF/TTH", "Improves schedule entry convenience."],
            ["Late/absent automation by roster", "Generates absent students even when they never scan."],
            ["Audit logs", "Tracks admin changes such as import, edit, delete, and export."],
            ["HTTPS setup", "Improves camera compatibility and transport security."],
            ["Liveness detection", "Reduces risk of spoofing with printed photos or screens."],
        ],
        widths=[2.1 * inch, 4.3 * inch],
    ))

    story.append(PageBreak())
    story += section("Appendix A. Important Routes")
    story.append(table(
        [
            ["Route", "Purpose"],
            ["/admin", "Admin/faculty login page."],
            ["/admin/dashboard", "Main admin dashboard."],
            ["/register", "Face registration page."],
            ["/authenticate", "Attendance kiosk page."],
            ["/ws/authenticate", "Live WebSocket recognition endpoint."],
            ["/api/dashboard/stats", "Dashboard statistics."],
            ["/api/admin/import", "Student CSV import."],
            ["/api/admin/import-offerings", "Course offering CSV import."],
            ["/api/admin/import-roster", "Course roster CSV import."],
            ["/api/admin/import-schedule", "Schedule CSV import."],
            ["/api/reports/attendance", "Filtered attendance report JSON."],
            ["/api/reports/attendance.csv", "Filtered attendance report CSV."],
            ["/api/export/{kind}.csv", "CSV export for students, courses, schedules, enrollments."],
            ["/api/admin/events", "Event CRUD for admin."],
            ["/api/events", "Public event listing for kiosk selection."],
        ],
        widths=[2.15 * inch, 4.25 * inch],
    ))

    story += section("Appendix B. Core Validation Flow")
    story.append(p("1. Kiosk captures camera frame.<br/>2. Browser sends frame through WebSocket.<br/>3. Backend detects face and extracts embedding.<br/>4. Embedding is matched against registered face centroids.<br/>5. If no match, system returns Face Not Recognized.<br/>6. If matched in class mode, system checks active lab schedule.<br/>7. System checks if student is enrolled in the active course.<br/>8. System checks attendance state for the session.<br/>9. System records TIME IN, TIME OUT, or returns COMPLETED.<br/>10. Admin can inspect logs, evidence, and reports.", "body"))

    return story


def main():
    OUT.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(
        str(OUT),
        pagesize=A4,
        rightMargin=0.55 * inch,
        leftMargin=0.55 * inch,
        topMargin=0.65 * inch,
        bottomMargin=0.7 * inch,
        title="Live Attendance System Complete Documentation",
        author="LiveAttendanceSystem",
    )
    doc.build(build_story(), onFirstPage=page_footer, onLaterPages=page_footer)
    print(OUT)


if __name__ == "__main__":
    main()
