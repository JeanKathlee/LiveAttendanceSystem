import psycopg2
from pgvector.psycopg2 import register_vector
import numpy as np
from datetime import datetime, time, timedelta
import csv
import io
from collections import Counter

import os

DB_CONFIG = {
    "host": os.getenv("DB_HOST", "localhost"),
    "database": "face_recognition",
    "user": "admin",
    "password": "face_password",
    "port": "5432"
}

WEEKDAY_MAP = {
    "monday": 0, "mon": 0,
    "tuesday": 1, "tue": 1, "tues": 1,
    "wednesday": 2, "wed": 2,
    "thursday": 3, "thu": 3, "thur": 3, "thurs": 3,
    "friday": 4, "fri": 4,
    "saturday": 5, "sat": 5,
    "sunday": 6, "sun": 6,
}

def get_db_connection():
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        try:
            register_vector(conn)
        except Exception as e:
            print(f"[DB] pgvector adapter unavailable; using native arrays: {e}")
        return conn
    except Exception as e:
        print(f"\n[CRITICAL DB ERROR] Could not connect to PostgreSQL: {e}")
        raise e

def normalize_header(name: str) -> str:
    return name.strip().lower().replace(" ", "_").replace("-", "_")

def get_csv_value(row: dict, *keys: str) -> str:
    normalized = {normalize_header(k): (v or "").strip() for k, v in row.items()}
    for key in keys:
        value = normalized.get(normalize_header(key))
        if value:
            return value
    return ""

def parse_weekday(value: str) -> int:
    key = value.strip().lower()
    if key.isdigit() and 0 <= int(key) <= 6:
        return int(key)
    if key not in WEEKDAY_MAP:
        raise ValueError(f"Invalid day '{value}'")
    return WEEKDAY_MAP[key]

def parse_time_value(value: str) -> time:
    clean = value.strip()
    for fmt in ("%H:%M", "%H:%M:%S", "%I:%M %p", "%I:%M%p"):
        try:
            return datetime.strptime(clean, fmt).time()
        except ValueError:
            pass
    raise ValueError(f"Invalid time '{value}'")

def schedule_session_name(schedule: dict) -> str:
    course_label = schedule.get("course_name") or schedule["course_code"]
    return f"{schedule['course_code']} - {course_label} - {schedule['laboratory']} - {schedule['start_time']}-{schedule['end_time']}"

def ensure_schedule_schema():
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            try:
                cur.execute("CREATE EXTENSION IF NOT EXISTS vector;")
            except Exception as ext_error:
                print(f"[DB] pgvector extension unavailable: {ext_error}")
                conn.rollback()

            vector_type = "vector(512)"
            try:
                cur.execute("SELECT 1 FROM pg_type WHERE typname = 'vector'")
                if not cur.fetchone():
                    raise Exception("vector type is not available")
            except Exception:
                vector_type = "TEXT"
                print("[DB] Falling back to TEXT storage for face vectors; face matching may be limited.")

            cur.execute(f"""
                CREATE TABLE IF NOT EXISTS students (
                    id SERIAL PRIMARY KEY,
                    first_name TEXT NOT NULL,
                    last_name TEXT NOT NULL,
                    id_number TEXT UNIQUE NOT NULL,
                    face_centroid {vector_type},
                    is_active BOOLEAN DEFAULT TRUE,
                    registered_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    course_program TEXT,
                    year_level TEXT,
                    student_photo TEXT
                );
            """)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS attendance_logs (
                    id SERIAL PRIMARY KEY,
                    student_id_number TEXT REFERENCES students(id_number) ON DELETE CASCADE,
                    log_type TEXT NOT NULL CHECK (log_type IN ('TIME IN', 'TIME OUT')),
                    photo_evidence TEXT,
                    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    session_name TEXT,
                    is_active BOOLEAN DEFAULT TRUE,
                    schedule_id INTEGER,
                    course_code TEXT,
                    course_name TEXT,
                    section TEXT,
                    laboratory TEXT,
                    event_id INTEGER
                );
            """)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS academic_terms (
                    id SERIAL PRIMARY KEY,
                    semester TEXT NOT NULL CHECK (semester IN ('1ST SEMESTER', '2ND SEMESTER', 'SUMMER')),
                    school_year TEXT NOT NULL,
                    is_current BOOLEAN DEFAULT FALSE,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(semester, school_year)
                );
            """)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS course_offerings (
                    id SERIAL PRIMARY KEY,
                    offering_id TEXT UNIQUE,
                    offer_code TEXT UNIQUE NOT NULL,
                    course_name TEXT NOT NULL,
                    is_active BOOLEAN DEFAULT TRUE,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    instructor TEXT,
                    room TEXT
                );
            """)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS course_rosters (
                    id SERIAL PRIMARY KEY,
                    student_id_number TEXT NOT NULL REFERENCES students(id_number) ON DELETE CASCADE,
                    course_code TEXT NOT NULL,
                    course_name TEXT,
                    section TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(student_id_number, course_code, section)
                );
            """)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS class_schedules (
                    id SERIAL PRIMARY KEY,
                    course_code TEXT NOT NULL,
                    course_name TEXT,
                    section TEXT NOT NULL,
                    laboratory TEXT NOT NULL,
                    weekday INTEGER NOT NULL CHECK (weekday BETWEEN 0 AND 6),
                    start_time TIME NOT NULL,
                    end_time TIME NOT NULL,
                    is_active BOOLEAN DEFAULT TRUE,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    term_id INTEGER REFERENCES academic_terms(id)
                );
            """)
            cur.execute("ALTER TABLE course_rosters ADD COLUMN IF NOT EXISTS course_name TEXT;")
            cur.execute("ALTER TABLE class_schedules ADD COLUMN IF NOT EXISTS course_name TEXT;")
            cur.execute("ALTER TABLE attendance_logs ADD COLUMN IF NOT EXISTS schedule_id INTEGER;")
            cur.execute("ALTER TABLE attendance_logs ADD COLUMN IF NOT EXISTS course_code TEXT;")
            cur.execute("ALTER TABLE attendance_logs ADD COLUMN IF NOT EXISTS course_name TEXT;")
            cur.execute("ALTER TABLE attendance_logs ADD COLUMN IF NOT EXISTS section TEXT;")
            cur.execute("ALTER TABLE attendance_logs ADD COLUMN IF NOT EXISTS laboratory TEXT;")
            cur.execute("ALTER TABLE attendance_logs ADD COLUMN IF NOT EXISTS is_active BOOLEAN DEFAULT TRUE;")
            cur.execute("ALTER TABLE attendance_logs ADD COLUMN IF NOT EXISTS session_name TEXT;")
            cur.execute("ALTER TABLE attendance_logs ADD COLUMN IF NOT EXISTS event_id INTEGER;")
            cur.execute("UPDATE attendance_logs SET is_active = TRUE WHERE is_active IS NULL;")
            cur.execute("ALTER TABLE students ADD COLUMN IF NOT EXISTS course_program TEXT;")
            cur.execute("ALTER TABLE students ADD COLUMN IF NOT EXISTS year_level TEXT;")
            cur.execute("ALTER TABLE students ADD COLUMN IF NOT EXISTS student_photo TEXT;")
            cur.execute("""
                CREATE TABLE IF NOT EXISTS events (
                    id SERIAL PRIMARY KEY,
                    event_name TEXT NOT NULL,
                    venue TEXT NOT NULL,
                    event_date DATE NOT NULL,
                    start_time TIME NOT NULL,
                    end_time TIME NOT NULL,
                    is_active BOOLEAN DEFAULT TRUE,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """)
        conn.commit()
        return True
    except Exception as e:
        print(f"[DB] Schedule schema error: {e}")
        return False
    finally:
        if 'conn' in locals() and conn:
            conn.close()

def get_course_name_by_offer(cur, offer_code: str) -> str:
    cur.execute("""
        SELECT course_name FROM course_offerings
        WHERE UPPER(offer_code) = UPPER(%s) AND is_active = TRUE
        LIMIT 1
    """, (offer_code,))
    row = cur.fetchone()
    return row[0] if row else ""

def normalize_semester(value: str) -> str:
    clean = value.strip().upper().replace("FIRST", "1ST").replace("SECOND", "2ND")
    if clean in ("1ST", "1ST SEM", "1ST SEMESTER"):
        return "1ST SEMESTER"
    if clean in ("2ND", "2ND SEM", "2ND SEMESTER"):
        return "2ND SEMESTER"
    if clean == "SUMMER":
        return "SUMMER"
    raise ValueError("Semester must be 1ST SEMESTER, 2ND SEMESTER, or SUMMER")

def get_academic_terms():
    try:
        ensure_schedule_schema()
        conn = get_db_connection()
        with conn.cursor() as cur:
            cur.execute("""
                SELECT id, semester, school_year, is_current, created_at
                FROM academic_terms
                ORDER BY is_current DESC, school_year DESC, semester
            """)
            return [{
                "id": r[0],
                "semester": r[1],
                "school_year": r[2],
                "is_current": r[3],
                "created_at": r[4].isoformat() if r[4] else None,
                "label": f"{r[1]} - {r[2]}",
            } for r in cur.fetchall()]
    except Exception as e:
        print(f"[DB] Academic terms list error: {e}")
        return []
    finally:
        if 'conn' in locals() and conn:
            conn.close()

def save_academic_term(semester: str, school_year: str, is_current: bool = True):
    try:
        ensure_schedule_schema()
        semester = normalize_semester(semester)
        school_year = school_year.strip()
        if not school_year:
            return {"success": False, "message": "School year is required"}

        conn = get_db_connection()
        with conn.cursor() as cur:
            if is_current:
                cur.execute("UPDATE academic_terms SET is_current = FALSE")
            cur.execute("""
                INSERT INTO academic_terms (semester, school_year, is_current)
                VALUES (%s, %s, %s)
                ON CONFLICT (semester, school_year)
                DO UPDATE SET is_current = EXCLUDED.is_current
                RETURNING id
            """, (semester, school_year, is_current))
            term_id = cur.fetchone()[0]
        conn.commit()
        return {"success": True, "message": "Academic term saved", "id": term_id}
    except Exception as e:
        print(f"[DB] Academic term save error: {e}")
        return {"success": False, "message": str(e)}
    finally:
        if 'conn' in locals() and conn:
            conn.close()

def import_course_offerings_from_csv(csv_text: str):
    """Imports course offerings. Expected headers: Subject Code, Course Name, Offer Code."""
    try:
        ensure_schedule_schema()
        reader = csv.DictReader(io.StringIO(csv_text))
        rows = list(reader)
        if not rows:
            return {"inserted": 0, "message": "No course offering rows found"}

        parsed = []
        for idx, row in enumerate(rows, start=2):
            subject_code = get_csv_value(row, "Subject Code", "subject_code", "Offering ID", "offering_id")
            offer_code = get_csv_value(row, "Offer Code", "offer_code", "Course Code", "course_code").upper()
            course_name = get_csv_value(row, "Course Name", "course_name", "Subject Name", "subject_name")
            instructor = get_csv_value(row, "Instructor", "Faculty", "Teacher")
            room = get_csv_value(row, "Room", "Laboratory", "Lab")
            is_active_raw = get_csv_value(row, "Is Active", "is_active", "Active") or "true"
            is_active = is_active_raw.strip().lower() not in ("false", "0", "no", "inactive")
            if not all([offer_code, course_name]):
                raise ValueError(f"Missing required course offering value on row {idx}")
            parsed.append((subject_code or None, offer_code, course_name, is_active, instructor, room))

        conn = get_db_connection()
        with conn.cursor() as cur:
            inserted = 0
            for subject_code, offer_code, course_name, is_active, instructor, room in parsed:
                cur.execute("""
                    INSERT INTO course_offerings (offering_id, offer_code, course_name, is_active, instructor, room)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    ON CONFLICT (offer_code)
                    DO UPDATE SET
                        offering_id = COALESCE(EXCLUDED.offering_id, course_offerings.offering_id),
                        course_name = EXCLUDED.course_name,
                        is_active = EXCLUDED.is_active,
                        instructor = EXCLUDED.instructor,
                        room = EXCLUDED.room;
                """, (subject_code, offer_code, course_name, is_active, instructor, room))
                inserted += 1
        conn.commit()
        return {"inserted": inserted, "message": f"Imported {inserted} course offerings"}
    except Exception as e:
        print(f"[DB] Course offering import error: {e}")
        return {"inserted": -1, "message": str(e)}
    finally:
        if 'conn' in locals() and conn:
            conn.close()

def get_all_registered_faces():
    """Returns a tuple of (names, id_numbers, vectors) for all registered students."""
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            cur.execute("SELECT first_name, last_name, id_number, face_centroid FROM students WHERE is_active = TRUE AND face_centroid IS NOT NULL")
            rows = cur.fetchall()
            names, ids, vectors = [], [], []
            for first_name, last_name, id_number, stored_vector in rows:
                # PostgreSQL installations without pgvector use the TEXT
                # fallback. psycopg then returns values like
                # "{0.12,-0.04,...}", which must be parsed before NumPy can
                # compare it with a live embedding.
                if isinstance(stored_vector, str):
                    vector = np.fromstring(stored_vector.strip().strip("{}[]"), sep=",", dtype=np.float32)
                else:
                    vector = np.asarray(stored_vector, dtype=np.float32).reshape(-1)

                if vector.size != 512:
                    print(f"[DB] Ignoring invalid face vector for {id_number}: expected 512 values, got {vector.size}")
                    continue

                names.append(f"{first_name} {last_name}")
                ids.append(id_number)
                vectors.append(vector)

        return names, ids, np.vstack(vectors) if vectors else np.empty((0, 512), dtype=np.float32)
    except Exception as e:
        print(f"[DB] Error loading known faces: {e}")
        return [], [], np.array([])
    finally:
        if 'conn' in locals() and conn:
            conn.close()

def save_vector_to_db(first_name: str, last_name: str, id_number: str, vector: np.ndarray):
    """Upserts a student's face vector into the database."""
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO students (first_name, last_name, id_number, face_centroid)
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (id_number) 
                DO UPDATE SET 
                    first_name = EXCLUDED.first_name,
                    last_name = EXCLUDED.last_name,
                    face_centroid = EXCLUDED.face_centroid,
                    is_active = TRUE;
            """, (first_name, last_name, id_number, vector.tolist() if isinstance(vector, np.ndarray) else vector))
        conn.commit()
        return True
    except Exception as e:
        print(f"\n[DATABASE INSERT ERROR] {e}")
        print(f"Details: User={first_name} {last_name}, ID={id_number}")
        return False
    finally:
        if 'conn' in locals() and conn:
            conn.close()

def log_attendance(student_id_number: str, log_type: str, photo_evidence: str = None, session_name: str = None, schedule: dict = None):
    """Logs an attendance event with optional photo evidence and session name."""
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO attendance_logs (
                    student_id_number, log_type, photo_evidence, session_name,
                    schedule_id, course_code, course_name, section, laboratory
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            """, (
                student_id_number,
                log_type,
                photo_evidence,
                session_name,
                schedule.get("id") if schedule else None,
                schedule.get("course_code") if schedule else None,
                schedule.get("course_name") if schedule else None,
                schedule.get("section") if schedule else None,
                schedule.get("laboratory") if schedule else None,
            ))
        conn.commit()
        return True
    except Exception as e:
        print(f"[DB] Error logging attendance: {e}")
        return False
    finally:
        if 'conn' in locals() and conn:
            conn.close()

def get_recent_attendance(limit: int = 50, date_filter: str = None, search_query: str = None):
    """Fetches attendance logs with optional date and name filtering."""
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            query = """
                SELECT 
                    s.first_name, 
                    s.last_name, 
                    s.id_number,
                    DATE(a.timestamp) as log_date,
                    MIN(CASE WHEN a.log_type = 'TIME IN' THEN a.timestamp END) as time_in,
                    MAX(CASE WHEN a.log_type = 'TIME OUT' THEN a.timestamp END) as time_out,
                    MAX(CASE WHEN a.log_type = 'TIME IN' THEN a.photo_evidence END) as photo_in,
                    MAX(CASE WHEN a.log_type = 'TIME OUT' THEN a.photo_evidence END) as photo_out,
                    a.session_name
                FROM attendance_logs a
                JOIN students s ON a.student_id_number = s.id_number
                WHERE s.is_active = TRUE AND a.is_active = TRUE
            """
            params = []
            
            if date_filter and date_filter.strip():
                query += " AND DATE(a.timestamp) = %s"
                params.append(date_filter)
            
            if search_query and search_query.strip():
                query += " AND (s.first_name ILIKE %s OR s.last_name ILIKE %s OR s.id_number ILIKE %s)"
                q = f"%{search_query}%"
                params.extend([q, q, q])

            query += """
                GROUP BY s.first_name, s.last_name, s.id_number, DATE(a.timestamp), a.session_name
                ORDER BY log_date DESC, a.session_name DESC, s.last_name ASC
                LIMIT %s
            """
            params.append(limit)
            
            cur.execute(query, tuple(params))
            rows = cur.fetchall()
            
            results = []
            for r in rows:
                time_in = r[4].isoformat() if r[4] else None
                time_out = r[5].isoformat() if r[5] else None
                
                rendered_time = None
                if r[4] and r[5]:
                    delta = r[5] - r[4]
                    total_seconds = int(delta.total_seconds())
                    hours, remainder = divmod(total_seconds, 3600)
                    minutes, seconds = divmod(remainder, 60)
                    rendered_time = f"{hours}h {minutes}m {seconds}s"
                    
                results.append({
                    "first_name": r[0],
                    "last_name": r[1],
                    "id_number": r[2],
                    "date": r[3].isoformat() if r[3] else None,
                    "time_in": time_in,
                    "time_out": time_out,
                    "photo_in": r[6],
                    "photo_out": r[7],
                    "rendered_time": rendered_time,
                    "session_name": r[8]
                })
            return results
    except Exception as e:
        print(f"[DB] Error loading logs: {e}")
        return []
    finally:
        if 'conn' in locals() and conn:
            conn.close()

def get_photo_gallery(date_filter: str = None, search_query: str = None, limit: int = 20, offset: int = 0):
    """Fetches all individual photo evidence entries with filtering and pagination."""
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            query = """
                SELECT 
                    s.first_name, 
                    s.last_name, 
                    s.id_number, 
                    a.log_type, 
                    a.timestamp, 
                    a.photo_evidence
                FROM attendance_logs a
                JOIN students s ON a.student_id_number = s.id_number
                WHERE s.is_active = TRUE AND a.is_active = TRUE AND a.photo_evidence IS NOT NULL
            """
            params = []
            
            if date_filter and date_filter.strip():
                query += " AND DATE(a.timestamp) = %s"
                params.append(date_filter)
                
            if search_query and search_query.strip():
                query += " AND (s.first_name ILIKE %s OR s.last_name ILIKE %s)"
                q = f"%{search_query}%"
                params.extend([q, q])
                
            query += " ORDER BY a.timestamp DESC LIMIT %s OFFSET %s"
            params.extend([limit, offset])
            
            cur.execute(query, tuple(params))
            rows = cur.fetchall()
            
            return [{
                "name": f"{r[0]} {r[1]}",
                "id_number": r[2],
                "type": r[3],
                "timestamp": r[4].isoformat(),
                "photo": r[5]
            } for r in rows]
    except Exception as e:
        print(f"[DB] Gallery error: {e}")
        return []
    finally:
        if 'conn' in locals() and conn:
            conn.close()

def get_all_students():
    """Fetches all registered students for the admin dashboard."""
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            cur.execute("""
                SELECT first_name, last_name, id_number, registered_at, face_centroid IS NOT NULL as has_face,
                       course_program, year_level, student_photo
                FROM students
                WHERE is_active = TRUE
                ORDER BY registered_at DESC
            """)
            rows = cur.fetchall()
            return [{
                "first_name": r[0],
                "last_name": r[1],
                "id_number": r[2],
                "registered_at": r[3].isoformat(),
                "has_face": r[4],
                "course_program": r[5] or "",
                "year_level": r[6] or "",
                "student_photo": r[7] or "",
            } for r in rows]
    except Exception as e:
        print(f"[DB] Error fetching students: {e}")
        # Callers need to distinguish an actually empty roster from an
        # unavailable database; returning [] here made saved records look lost.
        raise
    finally:
        if 'conn' in locals() and conn:
            conn.close()

def get_student_by_id(id_number: str):
    """Fetches a student's basic info by ID number."""
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            cur.execute("SELECT first_name, last_name, face_centroid IS NOT NULL as has_face FROM students WHERE id_number = %s AND is_active = TRUE", (id_number,))
            row = cur.fetchone()
            if row:
                return {"first_name": row[0], "last_name": row[1], "has_face": row[2]}
            return None
    except Exception as e:
        print(f"[DB] Error fetching student by id: {e}")
        return None
    finally:
        if 'conn' in locals() and conn:
            conn.close()

def import_students_from_csv(csv_text: str):
    """Imports a roster from CSV. Required: ID, First Name, Last Name. Optional: Course/Program, Year Level, Student Photo."""
    try:
        ensure_schedule_schema()
        conn = get_db_connection()
        reader = csv.DictReader(io.StringIO(csv_text))
        rows = list(reader)
        
        inserted = 0
        with conn.cursor() as cur:
            for row in rows:
                id_number = get_csv_value(row, "ID", "StudentID", "Student ID", "id_number")
                first_name = get_csv_value(row, "First Name", "FirstName", "first_name")
                last_name = get_csv_value(row, "Last Name", "LastName", "last_name")
                course_program = get_csv_value(row, "Course/Program", "Course Program", "Program", "Course")
                year_level = get_csv_value(row, "Year Level", "YearLevel", "Year")
                student_photo = get_csv_value(row, "Student Photo", "Photo", "Photo URL")
                
                if not id_number or not first_name or not last_name:
                    continue
                    
                cur.execute("""
                    INSERT INTO students (first_name, last_name, id_number, course_program, year_level, student_photo)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    ON CONFLICT (id_number) 
                    DO UPDATE SET 
                        first_name = EXCLUDED.first_name,
                        last_name = EXCLUDED.last_name,
                        course_program = COALESCE(NULLIF(EXCLUDED.course_program, ''), students.course_program),
                        year_level = COALESCE(NULLIF(EXCLUDED.year_level, ''), students.year_level),
                        student_photo = COALESCE(NULLIF(EXCLUDED.student_photo, ''), students.student_photo),
                        is_active = TRUE;
                """, (first_name, last_name, id_number, course_program, year_level, student_photo))
                inserted += 1
        conn.commit()
        return inserted
    except Exception as e:
        print(f"[DB] CSV Import Error: {e}")
        return -1
    finally:
        if 'conn' in locals() and conn:
            conn.close()

def import_course_roster_from_csv(csv_text: str):
    """Imports course roster enrollment. Expected headers: ID, First Name, Last Name, Offer Code, Course Name."""
    try:
        ensure_schedule_schema()
        reader = csv.DictReader(io.StringIO(csv_text))
        rows = list(reader)
        if not rows:
            return {"inserted": 0, "message": "No roster rows found"}

        parsed = []
        course_codes = set()
        for idx, row in enumerate(rows, start=2):
            id_number = get_csv_value(row, "ID", "Student ID", "id_number", "student_id")
            first_name = get_csv_value(row, "First Name", "first_name", "firstname")
            last_name = get_csv_value(row, "Last Name", "last_name", "lastname")
            course_code = get_csv_value(row, "Offer Code", "offer_code", "Course Code", "course_code", "course")
            course_name = get_csv_value(row, "Course Name", "course_name", "Subject Name", "subject_name")
            if not all([id_number, first_name, last_name, course_code]):
                raise ValueError(f"Missing required roster value on row {idx}")
            course_code = course_code.upper()
            section = ""
            parsed.append((id_number, first_name, last_name, course_code, course_name, section))
            course_codes.add(course_code)

        conn = get_db_connection()
        with conn.cursor() as cur:
            for course_code in course_codes:
                cur.execute("DELETE FROM course_rosters WHERE course_code = %s", (course_code,))

            inserted = 0
            for id_number, first_name, last_name, course_code, course_name, section in parsed:
                course_name = course_name or get_course_name_by_offer(cur, course_code)
                cur.execute("""
                    INSERT INTO students (first_name, last_name, id_number)
                    VALUES (%s, %s, %s)
                    ON CONFLICT (id_number)
                    DO UPDATE SET first_name = EXCLUDED.first_name, last_name = EXCLUDED.last_name, is_active = TRUE;
                """, (first_name, last_name, id_number))
                cur.execute("""
                    INSERT INTO course_rosters (student_id_number, course_code, course_name, section)
                    VALUES (%s, %s, %s, %s)
                    ON CONFLICT (student_id_number, course_code, section)
                    DO UPDATE SET course_name = EXCLUDED.course_name;
                """, (id_number, course_code, course_name, section))
                inserted += 1
        conn.commit()
        return {"inserted": inserted, "message": f"Imported {inserted} course roster rows"}
    except Exception as e:
        print(f"[DB] Course roster import error: {e}")
        return {"inserted": -1, "message": str(e)}
    finally:
        if 'conn' in locals() and conn:
            conn.close()

def import_schedule_from_csv(csv_text: str, term_id: int):
    """Imports lab schedules. Expected headers: Offer Code, Course Name, Laboratory, Day, Start Time, End Time."""
    try:
        ensure_schedule_schema()
        if not term_id:
            return {"inserted": -1, "message": "Create or select a semester and school year before uploading schedules"}
        reader = csv.DictReader(io.StringIO(csv_text))
        rows = list(reader)
        if not rows:
            return {"inserted": 0, "message": "No schedule rows found"}

        parsed = []
        by_lab_day = {}
        for idx, row in enumerate(rows, start=2):
            course_code = get_csv_value(row, "Offer Code", "offer_code", "Course Code", "course_code", "course").upper()
            course_name = get_csv_value(row, "Course Name", "course_name", "Subject Name", "subject_name")
            section = ""
            laboratory = get_csv_value(row, "Laboratory", "Lab", "Room")
            day = get_csv_value(row, "Day", "Weekday")
            start_raw = get_csv_value(row, "Start Time", "start_time", "Start")
            end_raw = get_csv_value(row, "End Time", "end_time", "End")
            if not all([course_code, laboratory, day, start_raw, end_raw]):
                raise ValueError(f"Missing required schedule value on row {idx}")

            weekday = parse_weekday(day)
            start_time = parse_time_value(start_raw)
            end_time = parse_time_value(end_raw)
            if end_time <= start_time:
                raise ValueError(f"End time must be after start time on row {idx}")

            key = (laboratory.strip().lower(), weekday)
            start_minutes = start_time.hour * 60 + start_time.minute
            end_minutes = end_time.hour * 60 + end_time.minute
            for existing in by_lab_day.get(key, []):
                if start_minutes < existing["end_minutes"] and end_minutes > existing["start_minutes"]:
                    raise ValueError(f"Schedule overlap in {laboratory} on {day}: row {idx} conflicts with {existing['label']}")
            by_lab_day.setdefault(key, []).append({
                "start_minutes": start_minutes,
                "end_minutes": end_minutes,
                "label": f"{existing_label(course_code, course_name, start_raw, end_raw)}"
            })
            parsed.append((course_code, course_name, section, laboratory.strip(), weekday, start_time, end_time))

        conn = get_db_connection()
        with conn.cursor() as cur:
            cur.execute("SELECT 1 FROM academic_terms WHERE id = %s", (term_id,))
            if not cur.fetchone():
                raise ValueError("Selected academic term was not found")
            cur.execute("DELETE FROM class_schedules WHERE term_id = %s;", (term_id,))
            for course_code, course_name, section, laboratory, weekday, start_time, end_time in parsed:
                course_name = course_name or get_course_name_by_offer(cur, course_code)
                cur.execute("""
                    INSERT INTO class_schedules (course_code, course_name, section, laboratory, weekday, start_time, end_time, term_id)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s);
                """, (course_code, course_name, section, laboratory, weekday, start_time, end_time, term_id))
        conn.commit()
        return {"inserted": len(parsed), "message": f"Imported {len(parsed)} schedule rows"}
    except Exception as e:
        print(f"[DB] Schedule import error: {e}")
        return {"inserted": -1, "message": str(e)}
    finally:
        if 'conn' in locals() and conn:
            conn.close()

def get_course_offerings():
    try:
        ensure_schedule_schema()
        conn = get_db_connection()
        with conn.cursor() as cur:
            cur.execute("""
                SELECT id, offering_id, offer_code, course_name, is_active, created_at, instructor, room
                FROM course_offerings
                WHERE is_active = TRUE
                ORDER BY offer_code
            """)
            return [{
                "id": r[0],
                "subject_code": r[1],
                "offer_code": r[2],
                "course_name": r[3],
                "is_active": r[4],
                "created_at": r[5].isoformat() if r[5] else None,
                "instructor": r[6] or "",
                "room": r[7] or "",
            } for r in cur.fetchall()]
    except Exception as e:
        print(f"[DB] Course offerings list error: {e}")
        return []
    finally:
        if 'conn' in locals() and conn:
            conn.close()

def save_course_offering(offer_code: str, course_name: str, subject_code: str = "", is_active: bool = True, record_id: int = None, instructor: str = "", room: str = ""):
    try:
        ensure_schedule_schema()
        offer_code = offer_code.strip().upper()
        course_name = course_name.strip()
        subject_code = subject_code.strip().upper() or None
        instructor = instructor.strip()
        room = room.strip()
        if not offer_code or not course_name:
            return {"success": False, "message": "Offer Code and Course Name are required"}

        conn = get_db_connection()
        with conn.cursor() as cur:
            if record_id:
                cur.execute("""
                    UPDATE course_offerings
                    SET offering_id = %s, offer_code = %s, course_name = %s, is_active = %s, instructor = %s, room = %s
                    WHERE id = %s
                """, (subject_code, offer_code, course_name, is_active, instructor, room, record_id))
            else:
                cur.execute("""
                    INSERT INTO course_offerings (offering_id, offer_code, course_name, is_active, instructor, room)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    ON CONFLICT (offer_code)
                    DO UPDATE SET
                        offering_id = COALESCE(EXCLUDED.offering_id, course_offerings.offering_id),
                        course_name = EXCLUDED.course_name,
                        is_active = EXCLUDED.is_active,
                        instructor = EXCLUDED.instructor,
                        room = EXCLUDED.room
                """, (subject_code, offer_code, course_name, is_active, instructor, room))
        conn.commit()
        return {"success": True, "message": "Course offering saved"}
    except Exception as e:
        print(f"[DB] Course offering save error: {e}")
        return {"success": False, "message": str(e)}
    finally:
        if 'conn' in locals() and conn:
            conn.close()

def delete_course_offering(record_id: int):
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            cur.execute("UPDATE course_offerings SET is_active = FALSE WHERE id = %s", (record_id,))
        conn.commit()
        return True
    except Exception as e:
        print(f"[DB] Course offering delete error: {e}")
        return False
    finally:
        if 'conn' in locals() and conn:
            conn.close()

def get_course_rosters():
    try:
        ensure_schedule_schema()
        conn = get_db_connection()
        with conn.cursor() as cur:
            cur.execute("""
                SELECT cr.id, cr.student_id_number, s.first_name, s.last_name,
                       cr.course_code, cr.course_name, cr.section, cr.created_at
                FROM course_rosters cr
                JOIN students s ON cr.student_id_number = s.id_number
                WHERE s.is_active = TRUE
                ORDER BY cr.course_code, s.last_name, s.first_name
            """)
            return [{
                "id": r[0],
                "student_id_number": r[1],
                "first_name": r[2],
                "last_name": r[3],
                "course_code": r[4],
                "course_name": r[5],
                "section": r[6],
                "created_at": r[7].isoformat() if r[7] else None,
            } for r in cur.fetchall()]
    except Exception as e:
        print(f"[DB] Course roster list error: {e}")
        return []
    finally:
        if 'conn' in locals() and conn:
            conn.close()

def save_course_roster(student_id_number: str, course_code: str, course_name: str = "", section: str = "", first_name: str = "", last_name: str = "", record_id: int = None):
    try:
        ensure_schedule_schema()
        student_id_number = student_id_number.strip()
        course_code = course_code.strip().upper()
        section = section.strip()
        first_name = first_name.strip()
        last_name = last_name.strip()
        if not student_id_number or not course_code:
            return {"success": False, "message": "Student ID and Offer Code are required"}

        conn = get_db_connection()
        with conn.cursor() as cur:
            if first_name and last_name:
                cur.execute("""
                    INSERT INTO students (first_name, last_name, id_number)
                    VALUES (%s, %s, %s)
                    ON CONFLICT (id_number)
                    DO UPDATE SET first_name = EXCLUDED.first_name, last_name = EXCLUDED.last_name, is_active = TRUE
                """, (first_name, last_name, student_id_number))
            else:
                cur.execute("SELECT 1 FROM students WHERE id_number = %s AND is_active = TRUE", (student_id_number,))
                if not cur.fetchone():
                    return {"success": False, "message": "Student ID must exist, or provide first and last name"}

            course_name = (course_name.strip() or get_course_name_by_offer(cur, course_code))
            if record_id:
                cur.execute("""
                    UPDATE course_rosters
                    SET student_id_number = %s, course_code = %s, course_name = %s, section = %s
                    WHERE id = %s
                """, (student_id_number, course_code, course_name, section, record_id))
            else:
                cur.execute("""
                    INSERT INTO course_rosters (student_id_number, course_code, course_name, section)
                    VALUES (%s, %s, %s, %s)
                    ON CONFLICT (student_id_number, course_code, section)
                    DO UPDATE SET course_name = EXCLUDED.course_name
                """, (student_id_number, course_code, course_name, section))
        conn.commit()
        return {"success": True, "message": "Course roster entry saved"}
    except Exception as e:
        print(f"[DB] Course roster save error: {e}")
        return {"success": False, "message": str(e)}
    finally:
        if 'conn' in locals() and conn:
            conn.close()

def delete_course_roster(record_id: int):
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            cur.execute("DELETE FROM course_rosters WHERE id = %s", (record_id,))
        conn.commit()
        return True
    except Exception as e:
        print(f"[DB] Course roster delete error: {e}")
        return False
    finally:
        if 'conn' in locals() and conn:
            conn.close()

def get_class_schedules():
    try:
        ensure_schedule_schema()
        conn = get_db_connection()
        with conn.cursor() as cur:
            cur.execute("""
                SELECT cs.id, cs.course_code, cs.course_name, cs.section, cs.laboratory, cs.weekday,
                       to_char(cs.start_time, 'HH24:MI'), to_char(cs.end_time, 'HH24:MI'), cs.is_active,
                       cs.term_id, at.semester, at.school_year, at.is_current
                FROM class_schedules cs
                LEFT JOIN academic_terms at ON cs.term_id = at.id
                WHERE cs.is_active = TRUE
                ORDER BY at.is_current DESC NULLS LAST, at.school_year DESC NULLS LAST, cs.laboratory, cs.weekday, cs.start_time
            """)
            return [{
                "id": r[0],
                "course_code": r[1],
                "course_name": r[2],
                "section": r[3],
                "laboratory": r[4],
                "weekday": r[5],
                "start_time": r[6],
                "end_time": r[7],
                "is_active": r[8],
                "term_id": r[9],
                "semester": r[10],
                "school_year": r[11],
                "is_current_term": r[12],
                "term_label": f"{r[10]} - {r[11]}" if r[10] and r[11] else "No Term",
            } for r in cur.fetchall()]
    except Exception as e:
        print(f"[DB] Class schedule list error: {e}")
        return []
    finally:
        if 'conn' in locals() and conn:
            conn.close()

def save_class_schedule(course_code: str, laboratory: str, weekday, start_time_value: str, end_time_value: str, course_name: str = "", section: str = "", term_id: int = None, record_id: int = None):
    try:
        ensure_schedule_schema()
        course_code = course_code.strip().upper()
        laboratory = laboratory.strip()
        section = section.strip()
        if not all([course_code, laboratory, str(weekday), start_time_value, end_time_value, term_id]):
            return {"success": False, "message": "Semester/Year, Offer Code, Laboratory, Day, Start Time, and End Time are required"}

        parsed_weekday = parse_weekday(str(weekday))
        parsed_start = parse_time_value(start_time_value)
        parsed_end = parse_time_value(end_time_value)
        if parsed_end <= parsed_start:
            return {"success": False, "message": "End Time must be after Start Time"}

        conn = get_db_connection()
        with conn.cursor() as cur:
            cur.execute("SELECT 1 FROM academic_terms WHERE id = %s", (term_id,))
            if not cur.fetchone():
                return {"success": False, "message": "Selected academic term was not found"}
            start_minutes = parsed_start.hour * 60 + parsed_start.minute
            end_minutes = parsed_end.hour * 60 + parsed_end.minute
            overlap_query = """
                SELECT id, course_code, to_char(start_time, 'HH24:MI'), to_char(end_time, 'HH24:MI')
                FROM class_schedules
                WHERE is_active = TRUE AND LOWER(laboratory) = LOWER(%s) AND weekday = %s AND term_id = %s
            """
            params = [laboratory, parsed_weekday, term_id]
            if record_id:
                overlap_query += " AND id <> %s"
                params.append(record_id)
            cur.execute(overlap_query, tuple(params))
            for existing_id, existing_code, existing_start, existing_end in cur.fetchall():
                ex_start = parse_time_value(existing_start)
                ex_end = parse_time_value(existing_end)
                ex_start_minutes = ex_start.hour * 60 + ex_start.minute
                ex_end_minutes = ex_end.hour * 60 + ex_end.minute
                if start_minutes < ex_end_minutes and end_minutes > ex_start_minutes:
                    return {"success": False, "message": f"Schedule overlaps with {existing_code} ({existing_start}-{existing_end})"}

            course_name = (course_name.strip() or get_course_name_by_offer(cur, course_code))
            if record_id:
                cur.execute("""
                    UPDATE class_schedules
                    SET course_code = %s, course_name = %s, section = %s, laboratory = %s,
                        weekday = %s, start_time = %s, end_time = %s, term_id = %s, is_active = TRUE
                    WHERE id = %s
                """, (course_code, course_name, section, laboratory, parsed_weekday, parsed_start, parsed_end, term_id, record_id))
            else:
                cur.execute("""
                    INSERT INTO class_schedules (course_code, course_name, section, laboratory, weekday, start_time, end_time, term_id)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """, (course_code, course_name, section, laboratory, parsed_weekday, parsed_start, parsed_end, term_id))
        conn.commit()
        return {"success": True, "message": "Class schedule saved"}
    except Exception as e:
        print(f"[DB] Class schedule save error: {e}")
        return {"success": False, "message": str(e)}
    finally:
        if 'conn' in locals() and conn:
            conn.close()

def delete_class_schedule(record_id: int):
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            cur.execute("UPDATE class_schedules SET is_active = FALSE WHERE id = %s", (record_id,))
        conn.commit()
        return True
    except Exception as e:
        print(f"[DB] Class schedule delete error: {e}")
        return False
    finally:
        if 'conn' in locals() and conn:
            conn.close()

def existing_label(course_code: str, course_name: str, start_time: str, end_time: str) -> str:
    course_label = course_name or course_code
    return f"{course_code} {course_label} {start_time}-{end_time}"

def get_laboratories():
    try:
        ensure_schedule_schema()
        conn = get_db_connection()
        with conn.cursor() as cur:
            cur.execute("""
                SELECT DISTINCT cs.laboratory
                FROM class_schedules cs
                LEFT JOIN academic_terms at ON cs.term_id = at.id
                WHERE cs.is_active = TRUE
                  AND (at.is_current = TRUE OR cs.term_id IS NULL)
                ORDER BY cs.laboratory
            """)
            return [r[0] for r in cur.fetchall()]
    except Exception as e:
        print(f"[DB] Lab list error: {e}")
        return []
    finally:
        if 'conn' in locals() and conn:
            conn.close()

def get_active_schedule_for_lab(laboratory: str, now: datetime = None):
    try:
        ensure_schedule_schema()
        now = now or datetime.now()
        current_minutes = now.hour * 60 + now.minute
        weekday = now.weekday()
        conn = get_db_connection()
        with conn.cursor() as cur:
            cur.execute("""
                SELECT cs.id, cs.course_code, cs.section, cs.laboratory, cs.course_name,
                       cs.weekday,
                       to_char(cs.start_time, 'HH24:MI') AS start_time_raw,
                       to_char(cs.end_time, 'HH24:MI') AS end_time_raw,
                       to_char(cs.start_time, 'FMHH12:MI AM') AS start_time_display,
                       to_char(cs.end_time, 'FMHH12:MI AM') AS end_time_display
                FROM class_schedules cs
                LEFT JOIN academic_terms at ON cs.term_id = at.id
                WHERE cs.is_active = TRUE
                  AND LOWER(cs.laboratory) = LOWER(%s)
                  AND cs.weekday = %s
                  AND (at.is_current = TRUE OR cs.term_id IS NULL)
                ORDER BY cs.start_time
            """, (laboratory, weekday))
            for row in cur.fetchall():
                start_h, start_m = [int(x) for x in row[6].split(":")]
                end_h, end_m = [int(x) for x in row[7].split(":")]
                start_minutes = start_h * 60 + start_m
                end_minutes = end_h * 60 + end_m
                if start_minutes <= current_minutes <= end_minutes:
                    schedule = {
                        "id": row[0],
                        "course_code": row[1],
                        "section": row[2],
                        "laboratory": row[3],
                        "course_name": row[4],
                        "weekday": row[5],
                        "start_time_raw": row[6],
                        "end_time_raw": row[7],
                        "start_time": row[8],
                        "end_time": row[9],
                    }
                    schedule["session_name"] = schedule_session_name(schedule)
                    return schedule
        return None
    except Exception as e:
        print(f"[DB] Active schedule error: {e}")
        return None
    finally:
        if 'conn' in locals() and conn:
            conn.close()

def get_attendance_window_status(schedule: dict, log_type: str, now: datetime = None) -> dict:
    """
    Allows TIME IN only during the first 15 minutes of class and TIME OUT
    only during the last 15 minutes of class.
    """
    now = now or datetime.now()
    try:
        start_h, start_m = [int(x) for x in schedule["start_time_raw"].split(":")]
        end_h, end_m = [int(x) for x in schedule["end_time_raw"].split(":")]
    except Exception:
        return {"allowed": False, "message": "Invalid class schedule time"}

    current_minutes = now.hour * 60 + now.minute
    start_minutes = start_h * 60 + start_m
    end_minutes = end_h * 60 + end_m

    time_in_start = start_minutes
    time_in_end = start_minutes + 15
    time_out_start = end_minutes - 15
    time_out_end = end_minutes

    if log_type == "TIME IN":
        if time_in_start <= current_minutes <= time_in_end:
            return {"allowed": True, "message": ""}
        return {
            "allowed": False,
            "message": f"TIME IN is only allowed from {schedule['start_time']} to 15 minutes after start.",
        }

    if log_type == "TIME OUT":
        if time_out_start <= current_minutes <= time_out_end:
            return {"allowed": True, "message": ""}
        return {
            "allowed": False,
            "message": f"TIME OUT is only allowed during the last 15 minutes before {schedule['end_time']}.",
        }

    return {"allowed": False, "message": "Invalid attendance action"}

def is_student_enrolled(student_id_number: str, course_code: str, section: str = ""):
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            cur.execute("""
                SELECT 1 FROM course_rosters
                WHERE student_id_number = %s AND course_code = %s
                LIMIT 1
            """, (student_id_number, course_code))
            return cur.fetchone() is not None
    except Exception as e:
        print(f"[DB] Enrollment check error: {e}")
        return False
    finally:
        if 'conn' in locals() and conn:
            conn.close()

def add_single_student(first_name: str, last_name: str, id_number: str, course_program: str = "", year_level: str = "", student_photo: str = ""):
    """Adds a single student to the roster without face vectors."""
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO students (first_name, last_name, id_number, course_program, year_level, student_photo)
                VALUES (%s, %s, %s, %s, %s, %s)
                ON CONFLICT (id_number) 
                DO UPDATE SET 
                    first_name = EXCLUDED.first_name,
                    last_name = EXCLUDED.last_name,
                    course_program = EXCLUDED.course_program,
                    year_level = EXCLUDED.year_level,
                    student_photo = EXCLUDED.student_photo,
                    is_active = TRUE;
            """, (first_name.strip(), last_name.strip(), id_number.strip(), course_program.strip(), year_level.strip(), student_photo.strip()))
        conn.commit()
        return True
    except Exception as e:
        print(f"[DB] Error adding single student: {e}")
        return False
    finally:
        if 'conn' in locals() and conn:
            conn.close()

def soft_delete_user(id_number: str):
    """Marks a user as inactive so they are ignored by the recognition engine."""
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            cur.execute("UPDATE students SET is_active = FALSE WHERE id_number = %s", (id_number,))
        conn.commit()
        return True
    except Exception as e:
        print(f"[DB] Error soft deleting user: {e}")
        return False
    finally:
        if 'conn' in locals() and conn:
            conn.close()

def delete_log(id_number: str, log_date: str, session_name: str = None):
    """Soft deletes attendance logs for a specific student on a specific date or session by marking is_active = FALSE."""
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            if session_name:
                cur.execute("""
                    UPDATE attendance_logs 
                    SET is_active = FALSE 
                    WHERE student_id_number = %s 
                      AND COALESCE(session_name, 'Ad-hoc / Unspecified Session') = %s
                """, (id_number, session_name))
            else:
                cur.execute("""
                    UPDATE attendance_logs 
                    SET is_active = FALSE 
                    WHERE student_id_number = %s 
                      AND DATE(timestamp) = %s
                """, (id_number, log_date))
        conn.commit()
        return True
    except Exception as e:
        print(f"[DB] Error soft deleting log: {e}")
        return False
    finally:
        if 'conn' in locals() and conn:
            conn.close()

def get_attendance_state(student_id_number: str, session_name: str = None):
    """
    Determines the next attendance action for a student today, scoped to the session.
    Rule 1: No record for this session -> TIME IN
    Rule 2: TIME IN exists, but no TIME OUT for this session -> TIME OUT
    Rule 3: Both exist -> COMPLETED
    """
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            if session_name:
                cur.execute("""
                    SELECT 
                        COUNT(CASE WHEN log_type = 'TIME IN' THEN 1 END) as in_count,
                        COUNT(CASE WHEN log_type = 'TIME OUT' THEN 1 END) as out_count
                    FROM attendance_logs 
                    WHERE student_id_number = %s AND session_name = %s
                """, (student_id_number, session_name))
            else:
                cur.execute("""
                    SELECT 
                        COUNT(CASE WHEN log_type = 'TIME IN' THEN 1 END) as in_count,
                        COUNT(CASE WHEN log_type = 'TIME OUT' THEN 1 END) as out_count
                    FROM attendance_logs 
                    WHERE student_id_number = %s AND DATE(timestamp) = CURRENT_DATE
                """, (student_id_number,))
                
            row = cur.fetchone()
            in_count, out_count = row if row else (0, 0)
            
            if in_count == 0:
                return "TIME IN"
            elif in_count > 0 and out_count == 0:
                return "TIME OUT"
            else:
                return "COMPLETED"
    except Exception as e:
        print(f"[DB] Error checking attendance state: {e}")
        return "ERROR"
    finally:
        if 'conn' in locals() and conn:
            conn.close()

def get_paginated_sessions(page: int = 1, limit: int = 10, date_filter: str = None, search_query: str = None):
    try:
        conn = get_db_connection()
        offset = (page - 1) * limit
        with conn.cursor() as cur:
            # 1. Get total count for pagination
            count_query = """
                SELECT COUNT(DISTINCT COALESCE(a.session_name, 'Ad-hoc / Unspecified Session'))
                FROM attendance_logs a
                JOIN students s ON a.student_id_number = s.id_number
                WHERE s.is_active = TRUE AND a.is_active = TRUE
            """
            params = []
            
            if date_filter and date_filter.strip():
                count_query += " AND DATE(a.timestamp) = %s"
                params.append(date_filter)
                
            if search_query and search_query.strip():
                count_query += " AND (s.first_name ILIKE %s OR s.last_name ILIKE %s OR s.id_number ILIKE %s)"
                q = f"%{search_query}%"
                params.extend([q, q, q])
                
            cur.execute(count_query, tuple(params))
            total_sessions = cur.fetchone()[0]
            
            # 2. Get paginated sessions list
            query = """
                SELECT 
                    COALESCE(a.session_name, 'Ad-hoc / Unspecified Session') as session_name,
                    DATE(MIN(a.timestamp)) as session_date,
                    COUNT(DISTINCT a.student_id_number) as student_count,
                    MAX(a.timestamp) as max_timestamp
                FROM attendance_logs a
                JOIN students s ON a.student_id_number = s.id_number
                WHERE s.is_active = TRUE AND a.is_active = TRUE
            """
            # Reuse parameters
            query_params = list(params)
            
            if date_filter and date_filter.strip():
                query += " AND DATE(a.timestamp) = %s"
                
            if search_query and search_query.strip():
                query += " AND (s.first_name ILIKE %s OR s.last_name ILIKE %s OR s.id_number ILIKE %s)"
                
            query += """
                GROUP BY COALESCE(a.session_name, 'Ad-hoc / Unspecified Session')
                ORDER BY max_timestamp DESC
                LIMIT %s OFFSET %s
            """
            query_params.extend([limit, offset])
            
            cur.execute(query, tuple(query_params))
            rows = cur.fetchall()
            
            sessions = []
            for r in rows:
                sessions.append({
                    "session_name": r[0],
                    "date": r[1].isoformat() if r[1] else None,
                    "student_count": r[2]
                })
                
            return {
                "sessions": sessions,
                "total": total_sessions,
                "page": page,
                "pages": (total_sessions + limit - 1) // limit if total_sessions > 0 else 1
            }
    except Exception as e:
        print(f"[DB] Error fetching paginated sessions: {e}")
        return {"sessions": [], "total": 0, "page": page, "pages": 1}
    finally:
        if 'conn' in locals() and conn:
            conn.close()

def get_logs_for_session(session_name: str, search_query: str = None):
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            query = """
                SELECT 
                    s.first_name, 
                    s.last_name, 
                    s.id_number,
                    DATE(MIN(a.timestamp)) as log_date,
                    MIN(CASE WHEN a.log_type = 'TIME IN' THEN a.timestamp END) as time_in,
                    MAX(CASE WHEN a.log_type = 'TIME OUT' THEN a.timestamp END) as time_out,
                    MAX(CASE WHEN a.log_type = 'TIME IN' THEN a.photo_evidence END) as photo_in,
                    MAX(CASE WHEN a.log_type = 'TIME OUT' THEN a.photo_evidence END) as photo_out
                FROM attendance_logs a
                JOIN students s ON a.student_id_number = s.id_number
                WHERE s.is_active = TRUE AND a.is_active = TRUE AND COALESCE(a.session_name, 'Ad-hoc / Unspecified Session') = %s
            """
            params = [session_name]
            
            if search_query and search_query.strip():
                query += " AND (s.first_name ILIKE %s OR s.last_name ILIKE %s OR s.id_number ILIKE %s)"
                q = f"%{search_query}%"
                params.extend([q, q, q])
                
            query += """
                GROUP BY s.first_name, s.last_name, s.id_number
                ORDER BY s.last_name ASC
            """
            
            cur.execute(query, tuple(params))
            rows = cur.fetchall()
            
            results = []
            for r in rows:
                time_in = r[4].isoformat() if r[4] else None
                time_out = r[5].isoformat() if r[5] else None
                
                rendered_time = None
                if r[4] and r[5]:
                    delta = r[5] - r[4]
                    total_seconds = int(delta.total_seconds())
                    hours, remainder = divmod(total_seconds, 3600)
                    minutes, seconds = divmod(remainder, 60)
                    rendered_time = f"{hours}h {minutes}m {seconds}s"
                    
                results.append({
                    "first_name": r[0],
                    "last_name": r[1],
                    "id_number": r[2],
                    "date": r[3].isoformat() if r[3] else None,
                    "time_in": time_in,
                    "time_out": time_out,
                    "photo_in": r[6],
                    "photo_out": r[7],
                    "rendered_time": rendered_time
                })
            return results
    except Exception as e:
        print(f"[DB] Error loading session logs: {e}")
        return []
    finally:
        if 'conn' in locals() and conn:
            conn.close()

def attendance_status(time_in, time_out=None, session_name: str = "") -> str:
    if not time_in:
        return "Absent"
    if not time_out:
        return "Incomplete"
    if not session_name:
        return "Present"
    try:
        schedule_part = session_name.split(" - ")[-1]
        start_part = schedule_part.split("-")[0].strip()
        parsed = datetime.strptime(start_part, "%I:%M %p").time()
        start_dt = datetime.combine(time_in.date(), parsed)
        return "Late" if time_in > start_dt + timedelta(minutes=15) else "Present"
    except Exception:
        return "Present"

def get_dashboard_stats():
    try:
        ensure_schedule_schema()
        conn = get_db_connection()
        today = datetime.now().date()
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM students WHERE is_active = TRUE")
            total_students = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM course_offerings WHERE is_active = TRUE")
            total_courses = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM class_schedules WHERE is_active = TRUE")
            total_schedules = cur.fetchone()[0]
            cur.execute("SELECT COUNT(DISTINCT student_id_number) FROM attendance_logs WHERE is_active = TRUE AND DATE(timestamp) = %s", (today,))
            todays_attendance = cur.fetchone()[0]
            cur.execute("""
                SELECT COUNT(*) FROM class_schedules cs
                LEFT JOIN academic_terms at ON cs.term_id = at.id
                WHERE cs.is_active = TRUE
                  AND cs.weekday = %s
                  AND (at.is_current = TRUE OR cs.term_id IS NULL)
                  AND (CURRENT_TIME BETWEEN cs.start_time - interval '15 minutes' AND cs.end_time + interval '15 minutes')
            """, (datetime.now().weekday(),))
            active_classes = cur.fetchone()[0]
            cur.execute("""
                SELECT s.first_name, s.last_name, s.id_number, a.log_type, a.timestamp, a.course_code, a.laboratory
                FROM attendance_logs a
                JOIN students s ON a.student_id_number = s.id_number
                WHERE a.is_active = TRUE AND s.is_active = TRUE
                ORDER BY a.timestamp DESC
                LIMIT 8
            """)
            recent_logs = [{
                "student_name": f"{r[0]} {r[1]}",
                "student_id": r[2],
                "log_type": r[3],
                "timestamp": r[4].isoformat(),
                "course_code": r[5] or "",
                "room": r[6] or "",
            } for r in cur.fetchall()]
            cur.execute("""
                SELECT DATE(timestamp), COUNT(DISTINCT student_id_number)
                FROM attendance_logs
                WHERE is_active = TRUE AND timestamp >= CURRENT_DATE - interval '6 days'
                GROUP BY DATE(timestamp)
                ORDER BY DATE(timestamp)
            """)
            daily = [{"date": r[0].isoformat(), "count": r[1]} for r in cur.fetchall()]

        rate = round((todays_attendance / total_students) * 100, 1) if total_students else 0
        return {
            "total_students": total_students,
            "total_courses": total_courses,
            "total_schedules": total_schedules,
            "todays_attendance": todays_attendance,
            "active_classes": active_classes,
            "attendance_rate": rate,
            "recent_logs": recent_logs,
            "daily_attendance": daily,
        }
    except Exception as e:
        print(f"[DB] Dashboard stats error: {e}")
        return {}
    finally:
        if 'conn' in locals() and conn:
            conn.close()

def get_report_rows(date_filter: str = None, course_code: str = None, room: str = None, student: str = None, status: str = None):
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            query = """
                SELECT s.id_number, s.first_name, s.last_name, DATE(a.timestamp) as log_date,
                       MIN(CASE WHEN a.log_type = 'TIME IN' THEN a.timestamp END) as time_in,
                       MAX(CASE WHEN a.log_type = 'TIME OUT' THEN a.timestamp END) as time_out,
                       a.course_code, a.course_name, a.laboratory, a.session_name
                FROM attendance_logs a
                JOIN students s ON a.student_id_number = s.id_number
                WHERE a.is_active = TRUE AND s.is_active = TRUE
            """
            params = []
            if date_filter:
                query += " AND DATE(a.timestamp) = %s"
                params.append(date_filter)
            if course_code:
                query += " AND a.course_code ILIKE %s"
                params.append(f"%{course_code}%")
            if room:
                query += " AND a.laboratory ILIKE %s"
                params.append(f"%{room}%")
            if student:
                query += " AND (s.id_number ILIKE %s OR s.first_name ILIKE %s OR s.last_name ILIKE %s)"
                params.extend([f"%{student}%", f"%{student}%", f"%{student}%"])
            query += """
                GROUP BY s.id_number, s.first_name, s.last_name, DATE(a.timestamp), a.course_code, a.course_name, a.laboratory, a.session_name
                ORDER BY log_date DESC, a.course_code NULLS LAST, s.last_name
                LIMIT 500
            """
            cur.execute(query, tuple(params))
            rows = []
            for r in cur.fetchall():
                row_status = attendance_status(r[4], r[5], r[9])
                if status and row_status.lower() != status.lower():
                    continue
                rows.append({
                    "student_id": r[0],
                    "student_name": f"{r[1]} {r[2]}",
                    "date": r[3].isoformat() if r[3] else "",
                    "time_in": r[4].isoformat() if r[4] else "",
                    "time_out": r[5].isoformat() if r[5] else "",
                    "course": r[6] or "",
                    "course_name": r[7] or "",
                    "room": r[8] or "",
                    "session": r[9] or "",
                    "status": row_status,
                })
            return rows
    except Exception as e:
        print(f"[DB] Report rows error: {e}")
        return []
    finally:
        if 'conn' in locals() and conn:
            conn.close()

def to_csv(rows, headers):
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=headers, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue()

def export_named_csv(kind: str):
    if kind == "students":
        return to_csv(get_all_students(), ["id_number", "last_name", "first_name", "course_program", "year_level", "has_face", "registered_at", "student_photo"])
    if kind == "courses":
        return to_csv(get_course_offerings(), ["subject_code", "offer_code", "course_name", "instructor", "room", "is_active"])
    if kind == "schedules":
        return to_csv(get_class_schedules(), ["term_label", "course_code", "course_name", "section", "laboratory", "weekday", "start_time", "end_time"])
    if kind == "enrollments":
        return to_csv(get_course_rosters(), ["student_id_number", "last_name", "first_name", "course_code", "course_name", "section"])
    return None

def get_events():
    try:
        ensure_schedule_schema()
        conn = get_db_connection()
        with conn.cursor() as cur:
            cur.execute("""
                SELECT id, event_name, venue, event_date, start_time, end_time, is_active
                FROM events
                WHERE is_active = TRUE
                ORDER BY event_date DESC, start_time DESC
            """)
            return [{
                "id": r[0],
                "event_name": r[1],
                "venue": r[2],
                "event_date": r[3].isoformat(),
                "start_time": r[4].strftime("%H:%M"),
                "end_time": r[5].strftime("%H:%M"),
                "is_active": r[6],
                "session_name": f"Event: {r[1]} - {r[2]} - {r[3].isoformat()} {r[4].strftime('%H:%M')}-{r[5].strftime('%H:%M')}",
            } for r in cur.fetchall()]
    except Exception as e:
        print(f"[DB] Events list error: {e}")
        return []
    finally:
        if 'conn' in locals() and conn:
            conn.close()

def save_event(event_name: str, venue: str, event_date: str, start_time_value: str, end_time_value: str, record_id: int = None):
    try:
        ensure_schedule_schema()
        event_name = event_name.strip()
        venue = venue.strip()
        if not all([event_name, venue, event_date, start_time_value, end_time_value]):
            return {"success": False, "message": "Event name, venue, date, start time, and end time are required"}
        parsed_start = parse_time_value(start_time_value)
        parsed_end = parse_time_value(end_time_value)
        if parsed_end <= parsed_start:
            return {"success": False, "message": "End Time must be after Start Time"}
        conn = get_db_connection()
        with conn.cursor() as cur:
            if record_id:
                cur.execute("""
                    UPDATE events
                    SET event_name = %s, venue = %s, event_date = %s, start_time = %s, end_time = %s
                    WHERE id = %s
                """, (event_name, venue, event_date, parsed_start, parsed_end, record_id))
            else:
                cur.execute("""
                    INSERT INTO events (event_name, venue, event_date, start_time, end_time)
                    VALUES (%s, %s, %s, %s, %s)
                """, (event_name, venue, event_date, parsed_start, parsed_end))
        conn.commit()
        return {"success": True, "message": "Event saved"}
    except Exception as e:
        print(f"[DB] Event save error: {e}")
        return {"success": False, "message": str(e)}
    finally:
        if 'conn' in locals() and conn:
            conn.close()

def delete_event(record_id: int):
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            cur.execute("UPDATE events SET is_active = FALSE WHERE id = %s", (record_id,))
        conn.commit()
        return True
    except Exception as e:
        print(f"[DB] Event delete error: {e}")
        return False
    finally:
        if 'conn' in locals() and conn:
            conn.close()

def soft_delete_session(session_name: str):
    """Soft deletes an entire session by marking all its logs as is_active = FALSE."""
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            cur.execute("UPDATE attendance_logs SET is_active = FALSE WHERE COALESCE(session_name, 'Ad-hoc / Unspecified Session') = %s", (session_name,))
        conn.commit()
        return True
    except Exception as e:
        print(f"[DB] Error soft deleting session: {e}")
        return False
    finally:
        if 'conn' in locals() and conn:
            conn.close()
