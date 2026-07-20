import base64
import time
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Request, Form, HTTPException, Depends, File, UploadFile, Response, Cookie
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
from typing import List
import os
from backend.database import (
    get_all_registered_faces, save_vector_to_db, log_attendance, 
    get_recent_attendance, get_all_students, soft_delete_user, delete_log,
    get_attendance_state, get_photo_gallery, get_student_by_id, import_students_from_csv,
    add_single_student, get_paginated_sessions, get_logs_for_session, soft_delete_session,
    ensure_schedule_schema, import_course_offerings_from_csv, import_course_roster_from_csv, import_schedule_from_csv,
    get_laboratories, get_active_schedule_for_lab, get_attendance_window_status, is_student_enrolled,
    get_academic_terms, save_academic_term,
    get_course_offerings, save_course_offering, delete_course_offering,
    get_course_rosters, save_course_roster, delete_course_roster,
    get_class_schedules, save_class_schedule, delete_class_schedule,
    get_dashboard_stats, get_report_rows, export_named_csv, to_csv,
    get_events, save_event, delete_event
)
from backend.face_engine import engine

app = FastAPI()

# IP whitelist disabled – allow any client to connect

ACCOUNTS = {
    "admin": {"password": "usjradmin", "role": "admin"},
    "faculty": {"password": "usjrfaculty", "role": "faculty"},
}
ALLOWED_IPS_FILE = os.path.join(os.path.dirname(__file__), "allowed_ips.txt")

def require_roles(*roles):
    def dependency(user_role: str = Cookie(None)):
        if user_role not in roles:
            raise HTTPException(status_code=403, detail="You do not have permission to perform this action")
        return user_role
    return dependency

def is_ip_allowed(client_ip: str) -> bool:
    return True

@app.middleware("http")
async def ip_filter_middleware(request: Request, call_next):
    # Forward the request without any IP filtering
    response = await call_next(request)
    return response

# Mount static files and templates
app.mount("/static", StaticFiles(directory="frontend/static"), name="static")
templates = Jinja2Templates(directory="frontend/templates")

@app.on_event("startup")
async def startup_schema_check():
    ensure_schedule_schema()

class RegistrationData(BaseModel):
    first_name: str
    last_name: str
    id_number: str
    images: List[str]  # Base64 encoded images

class CourseOfferingData(BaseModel):
    subject_code: str = ""
    offer_code: str
    course_name: str
    instructor: str = ""
    room: str = ""
    is_active: bool = True

class CourseRosterData(BaseModel):
    student_id_number: str
    first_name: str = ""
    last_name: str = ""
    course_code: str
    course_name: str = ""
    section: str = ""

class ClassScheduleData(BaseModel):
    term_id: int
    course_code: str
    course_name: str = ""
    section: str = ""
    laboratory: str
    weekday: int
    start_time: str
    end_time: str

class AcademicTermData(BaseModel):
    semester: str
    school_year: str
    is_current: bool = True

class EventData(BaseModel):
    event_name: str
    venue: str
    event_date: str
    start_time: str
    end_time: str

@app.get("/")
async def root(request: Request):
    return RedirectResponse(url="/authenticate")

# --- HTML Routes ---

@app.get("/admin", response_class=HTMLResponse)
async def admin_login(request: Request):
    return templates.TemplateResponse(request=request, name="admin_login.html")

@app.get("/admin/dashboard", response_class=HTMLResponse)
async def admin_dashboard_get(request: Request, admin_session: str = Cookie(None), user_role: str = Cookie(None)):
    if admin_session != "valid":
        return RedirectResponse(url="/admin")
    if user_role not in ("admin", "faculty"):
        return RedirectResponse(url="/admin")
    return templates.TemplateResponse(request=request, name="admin_dashboard.html", context={"user_role": user_role})

@app.post("/admin/dashboard", response_class=HTMLResponse)
async def admin_dashboard_post(request: Request, username: str = Form("admin"), password: str = Form(...)):
    username = username.strip().lower()
    account = ACCOUNTS.get(username)
    if not account or password != account["password"]:
        return templates.TemplateResponse(request=request, name="admin_login.html", context={"error": "Invalid password"})
    
    resp = templates.TemplateResponse(request=request, name="admin_dashboard.html", context={"user_role": account["role"]})
    resp.set_cookie(key="admin_session", value="valid", httponly=True, path="/", max_age=86400)
    resp.set_cookie(key="user_role", value=account["role"], httponly=True, path="/", max_age=86400)
    return resp

@app.get("/admin/logout")
async def admin_logout(request: Request):
    resp = RedirectResponse(url="/admin")
    resp.delete_cookie("admin_session")
    resp.delete_cookie("user_role")
    return resp

@app.get("/register", response_class=HTMLResponse)
async def register_page(request: Request):
    return templates.TemplateResponse(request=request, name="registration.html")

@app.get("/authenticate", response_class=HTMLResponse)
async def authenticate_page(request: Request):
    return templates.TemplateResponse(request=request, name="attendance.html")

# --- API Routes ---

@app.post("/api/register")
async def register_student(data: RegistrationData):
    if len(data.images) == 0:
        raise HTTPException(status_code=400, detail="No images provided")

    # A registration must never report success unless the persistent schema is
    # available. This also makes a database problem visible immediately instead
    # of appearing later as an empty dashboard.
    if not ensure_schedule_schema():
        raise HTTPException(status_code=503, detail="Database is not ready. Registration was not saved.")
        
    print(f"Registering {data.first_name} {data.last_name} with {len(data.images)} images...")
    embeddings = []
    
    for b64_img in data.images:
        try:
            # Decode base64 (strip the 'data:image/jpeg;base64,' prefix if present)
            if "," in b64_img:
                b64_img = b64_img.split(",")[1]
            img_bytes = base64.b64decode(b64_img)
            
            embedding, _ = engine.extract_embedding_from_bytes(img_bytes)
            if embedding is not None:
                embeddings.append(embedding)
        except Exception as e:
            print(f"Error processing an image: {e}")
            
    if not embeddings:
        raise HTTPException(status_code=400, detail="No faces detected in the provided images.")
        
    centroid = engine.compute_centroid(embeddings)
    
    success = save_vector_to_db(data.first_name, data.last_name, data.id_number, centroid)
    if success:
        # Reload known faces in engine (simplification: we'll fetch per request in WS, 
        # or we should trigger a reload if we maintained state, but we fetch on WS connect)
        return {"message": "Registration successful"}
    else:
        raise HTTPException(status_code=500, detail="Database error during registration")

@app.get("/api/attendance")
async def get_attendance(date: str = None, search: str = None, user_role: str = Depends(require_roles("admin"))):
    logs = get_recent_attendance(date_filter=date, search_query=search)
    return {"logs": logs}

@app.get("/api/dashboard/stats")
async def dashboard_stats(user_role: str = Depends(require_roles("admin"))):
    return get_dashboard_stats()

@app.get("/api/reports/attendance")
async def attendance_report(date: str = None, course: str = None, room: str = None, student: str = None, status: str = None, user_role: str = Depends(require_roles("admin"))):
    return {"rows": get_report_rows(date_filter=date, course_code=course, room=room, student=student, status=status)}

@app.get("/api/reports/attendance.csv")
async def attendance_report_csv(date: str = None, course: str = None, room: str = None, student: str = None, status: str = None, user_role: str = Depends(require_roles("admin"))):
    rows = get_report_rows(date_filter=date, course_code=course, room=room, student=student, status=status)
    csv_text = to_csv(rows, ["date", "student_id", "student_name", "course", "course_name", "room", "time_in", "time_out", "status", "session"])
    return Response(content=csv_text, media_type="text/csv", headers={"Content-Disposition": "attachment; filename=attendance_report.csv"})

@app.get("/api/export/{kind}.csv")
async def export_csv(kind: str, user_role: str = Depends(require_roles("admin"))):
    csv_text = export_named_csv(kind)
    if csv_text is None:
        raise HTTPException(status_code=404, detail="Unknown export type")
    return Response(content=csv_text, media_type="text/csv", headers={"Content-Disposition": f"attachment; filename={kind}.csv"})

@app.get("/api/sessions")
async def get_sessions(page: int = 1, limit: int = 10, date: str = None, search: str = None, user_role: str = Depends(require_roles("admin"))):
    res = get_paginated_sessions(page=page, limit=limit, date_filter=date, search_query=search)
    return res

@app.get("/api/session/logs")
async def get_session_logs(session_name: str, search: str = None, user_role: str = Depends(require_roles("admin"))):
    logs = get_logs_for_session(session_name=session_name, search_query=search)
    return {"logs": logs}

@app.delete("/api/sessions")
async def remove_session(session_name: str, user_role: str = Depends(require_roles("admin"))):
    success = soft_delete_session(session_name)
    if success:
        return {"message": "Session soft deleted successfully"}
    raise HTTPException(status_code=500, detail="Failed to soft delete session")

@app.get("/api/gallery")
async def get_gallery(date: str = None, search: str = None, offset: int = 0, user_role: str = Depends(require_roles("admin"))):
    photos = get_photo_gallery(date_filter=date, search_query=search, limit=20, offset=offset)
    return {"photos": photos}

@app.get("/api/students")
async def get_students(user_role: str = Depends(require_roles("admin", "faculty"))):
    try:
        students = get_all_students()
        return {"students": students}
    except Exception as exc:
        # Do not turn a database error into a convincing-but-wrong empty roster.
        raise HTTPException(status_code=503, detail="Unable to load students from the database") from exc

@app.delete("/api/users/{id_number}")
async def delete_user(id_number: str, user_role: str = Depends(require_roles("admin"))):
    success = soft_delete_user(id_number)
    if success:
        return {"message": "User deleted successfully"}
    raise HTTPException(status_code=500, detail="Failed to delete user")

@app.delete("/api/logs/{id_number}/{log_date}")
async def remove_log(id_number: str, log_date: str, session_name: str = None, user_role: str = Depends(require_roles("admin"))):
    success = delete_log(id_number, log_date, session_name)
    if success:
        return {"message": "Log deleted successfully"}
    raise HTTPException(status_code=500, detail="Failed to delete log")

@app.get("/api/students/{id_number}")
async def get_student(id_number: str):
    student = get_student_by_id(id_number)
    if student:
        return student
    raise HTTPException(status_code=404, detail="Student not found in master roster")

@app.post("/api/admin/import")
async def import_csv(file: UploadFile = File(...), user_role: str = Depends(require_roles("admin"))):
    if not file.filename.endswith(".csv"):
        raise HTTPException(status_code=400, detail="Invalid file type. Must be a CSV.")
    content = await file.read()
    try:
        csv_text = content.decode("utf-8")
    except UnicodeDecodeError:
        raise HTTPException(status_code=400, detail="Invalid file encoding. Must be UTF-8.")
    
    if not ensure_schedule_schema():
        raise HTTPException(status_code=503, detail="Database is not ready. CSV was not imported.")

    inserted = import_students_from_csv(csv_text)
    if inserted >= 0:
        # Reload known faces in engine if necessary, but websocket fetches on connect
        return {"message": f"Successfully imported/updated {inserted} students"}
    raise HTTPException(status_code=500, detail="Database error during import. Check the backend logs for the exact error.")

@app.post("/api/admin/import-offerings")
async def import_course_offerings_csv(file: UploadFile = File(...), user_role: str = Depends(require_roles("admin"))):
    if not file.filename.endswith(".csv"):
        raise HTTPException(status_code=400, detail="Invalid file type. Must be a CSV.")
    content = await file.read()
    try:
        csv_text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise HTTPException(status_code=400, detail="Invalid file encoding. Must be UTF-8.")
    result = import_course_offerings_from_csv(csv_text)
    if result["inserted"] >= 0:
        return {"message": result["message"], "inserted": result["inserted"]}
    raise HTTPException(status_code=400, detail=result["message"])

@app.post("/api/admin/import-roster")
async def import_course_roster_csv(file: UploadFile = File(...), user_role: str = Depends(require_roles("admin"))):
    if not file.filename.endswith(".csv"):
        raise HTTPException(status_code=400, detail="Invalid file type. Must be a CSV.")
    content = await file.read()
    try:
        csv_text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise HTTPException(status_code=400, detail="Invalid file encoding. Must be UTF-8.")
    result = import_course_roster_from_csv(csv_text)
    if result["inserted"] >= 0:
        return {"message": result["message"], "inserted": result["inserted"]}
    raise HTTPException(status_code=400, detail=result["message"])

@app.post("/api/admin/import-schedule")
async def import_schedule_csv(term_id: int = Form(...), file: UploadFile = File(...), user_role: str = Depends(require_roles("admin"))):
    if not file.filename.endswith(".csv"):
        raise HTTPException(status_code=400, detail="Invalid file type. Must be a CSV.")
    content = await file.read()
    try:
        csv_text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise HTTPException(status_code=400, detail="Invalid file encoding. Must be UTF-8.")
    result = import_schedule_from_csv(csv_text, term_id)
    if result["inserted"] >= 0:
        return {"message": result["message"], "inserted": result["inserted"]}
    raise HTTPException(status_code=400, detail=result["message"])

@app.get("/api/admin/academic-terms")
async def list_academic_terms(user_role: str = Depends(require_roles("admin"))):
    return {"terms": get_academic_terms()}

@app.post("/api/admin/academic-terms")
async def create_academic_term(data: AcademicTermData, user_role: str = Depends(require_roles("admin"))):
    result = save_academic_term(data.semester, data.school_year, data.is_current)
    if result["success"]:
        return {"message": result["message"], "id": result["id"]}
    raise HTTPException(status_code=400, detail=result["message"])

@app.get("/api/admin/course-offerings")
async def list_course_offerings(user_role: str = Depends(require_roles("admin"))):
    return {"offerings": get_course_offerings()}

@app.post("/api/admin/course-offerings")
async def create_course_offering(data: CourseOfferingData, user_role: str = Depends(require_roles("admin"))):
    result = save_course_offering(data.offer_code, data.course_name, data.subject_code, data.is_active, instructor=data.instructor, room=data.room)
    if result["success"]:
        return {"message": result["message"]}
    raise HTTPException(status_code=400, detail=result["message"])

@app.put("/api/admin/course-offerings/{record_id}")
async def update_course_offering(record_id: int, data: CourseOfferingData, user_role: str = Depends(require_roles("admin"))):
    result = save_course_offering(data.offer_code, data.course_name, data.subject_code, data.is_active, record_id, data.instructor, data.room)
    if result["success"]:
        return {"message": result["message"]}
    raise HTTPException(status_code=400, detail=result["message"])

@app.delete("/api/admin/course-offerings/{record_id}")
async def remove_course_offering(record_id: int, user_role: str = Depends(require_roles("admin"))):
    if delete_course_offering(record_id):
        return {"message": "Course offering deleted"}
    raise HTTPException(status_code=500, detail="Failed to delete course offering")

@app.get("/api/admin/course-rosters")
async def list_course_rosters(user_role: str = Depends(require_roles("admin"))):
    return {"rosters": get_course_rosters()}

@app.post("/api/admin/course-rosters")
async def create_course_roster(data: CourseRosterData, user_role: str = Depends(require_roles("admin"))):
    result = save_course_roster(data.student_id_number, data.course_code, data.course_name, data.section, data.first_name, data.last_name)
    if result["success"]:
        return {"message": result["message"]}
    raise HTTPException(status_code=400, detail=result["message"])

@app.put("/api/admin/course-rosters/{record_id}")
async def update_course_roster(record_id: int, data: CourseRosterData, user_role: str = Depends(require_roles("admin"))):
    result = save_course_roster(data.student_id_number, data.course_code, data.course_name, data.section, data.first_name, data.last_name, record_id)
    if result["success"]:
        return {"message": result["message"]}
    raise HTTPException(status_code=400, detail=result["message"])

@app.delete("/api/admin/course-rosters/{record_id}")
async def remove_course_roster(record_id: int, user_role: str = Depends(require_roles("admin"))):
    if delete_course_roster(record_id):
        return {"message": "Course roster entry deleted"}
    raise HTTPException(status_code=500, detail="Failed to delete course roster entry")

@app.get("/api/admin/class-schedules")
async def list_class_schedules(user_role: str = Depends(require_roles("admin"))):
    return {"schedules": get_class_schedules()}

@app.post("/api/admin/class-schedules")
async def create_class_schedule(data: ClassScheduleData, user_role: str = Depends(require_roles("admin"))):
    result = save_class_schedule(data.course_code, data.laboratory, data.weekday, data.start_time, data.end_time, data.course_name, data.section, data.term_id)
    if result["success"]:
        return {"message": result["message"]}
    raise HTTPException(status_code=400, detail=result["message"])

@app.put("/api/admin/class-schedules/{record_id}")
async def update_class_schedule(record_id: int, data: ClassScheduleData, user_role: str = Depends(require_roles("admin"))):
    result = save_class_schedule(data.course_code, data.laboratory, data.weekday, data.start_time, data.end_time, data.course_name, data.section, data.term_id, record_id)
    if result["success"]:
        return {"message": result["message"]}
    raise HTTPException(status_code=400, detail=result["message"])

@app.delete("/api/admin/class-schedules/{record_id}")
async def remove_class_schedule(record_id: int, user_role: str = Depends(require_roles("admin"))):
    if delete_class_schedule(record_id):
        return {"message": "Class schedule deleted"}
    raise HTTPException(status_code=500, detail="Failed to delete class schedule")

@app.get("/api/laboratories")
async def list_laboratories():
    return {"laboratories": get_laboratories()}

@app.get("/api/events")
async def public_events():
    return {"events": get_events()}

@app.get("/api/admin/events")
async def list_events(user_role: str = Depends(require_roles("admin"))):
    return {"events": get_events()}

@app.post("/api/admin/events")
async def create_event(data: EventData, user_role: str = Depends(require_roles("admin"))):
    result = save_event(data.event_name, data.venue, data.event_date, data.start_time, data.end_time)
    if result["success"]:
        return {"message": result["message"]}
    raise HTTPException(status_code=400, detail=result["message"])

@app.put("/api/admin/events/{record_id}")
async def update_event(record_id: int, data: EventData, user_role: str = Depends(require_roles("admin"))):
    result = save_event(data.event_name, data.venue, data.event_date, data.start_time, data.end_time, record_id)
    if result["success"]:
        return {"message": result["message"]}
    raise HTTPException(status_code=400, detail=result["message"])

@app.delete("/api/admin/events/{record_id}")
async def remove_event(record_id: int, user_role: str = Depends(require_roles("admin"))):
    if delete_event(record_id):
        return {"message": "Event deleted"}
    raise HTTPException(status_code=500, detail="Failed to delete event")

@app.get("/api/active-schedule")
async def active_schedule(laboratory: str):
    if not laboratory or not laboratory.strip():
        raise HTTPException(status_code=400, detail="Laboratory is required")
    schedule = get_active_schedule_for_lab(laboratory.strip())
    if not schedule:
        raise HTTPException(status_code=404, detail="No active schedule for this laboratory right now")
    return {"schedule": schedule}

class StudentData(BaseModel):
    first_name: str
    last_name: str
    id_number: str
    course_program: str = ""
    year_level: str = ""
    student_photo: str = ""

@app.post("/api/admin/student")
async def add_student(data: StudentData, user_role: str = Depends(require_roles("admin", "faculty"))):
    success = add_single_student(data.first_name, data.last_name, data.id_number, data.course_program, data.year_level, data.student_photo)
    if success:
        return {"message": "Student added successfully"}
    raise HTTPException(status_code=500, detail="Failed to add student to database")

# --- WebSocket Route for Live Recognition ---

@app.websocket("/ws/authenticate")
async def websocket_endpoint(websocket: WebSocket):
    client_ip = websocket.client.host
    if not is_ip_allowed(client_ip):
        print(f"[SECURITY] Blocked unauthorized WebSocket connection attempt from IP: {client_ip}")
        await websocket.close(code=4003)
        return
        
    await websocket.accept()
    
    # Load all faces into RAM when a client connects for live auth
    known_names, known_ids, known_vectors = get_all_registered_faces()
    
    try:
        while True:
            # Receive text data (JSON)
            data = await websocket.receive_json()
            b64_img = data.get("image")
            laboratory = (data.get("laboratory") or "").strip()
            schedule = get_active_schedule_for_lab(laboratory) if laboratory else None
            event_session_name = (data.get("event_session_name") or "").strip()
            session_name = schedule["session_name"] if schedule else (event_session_name or data.get("session_name"))
            
            if not b64_img:
                continue

            if not schedule and not event_session_name:
                await websocket.send_json({
                    "status": "error",
                    "message": "No active schedule for this laboratory",
                    "color": "red"
                })
                continue
                
            if "," in b64_img:
                b64_img = b64_img.split(",")[1]
                
            img_bytes = base64.b64decode(b64_img)
            embedding, bbox = engine.extract_embedding_from_bytes(img_bytes)
            
            response = {"status": "processing"}
            
            if embedding is None:
                response["message"] = "Searching for face..."
                response["color"] = "white"
            else:
                match = engine.match_face(embedding, known_vectors, known_ids, known_names)
                
                if match:
                    matched_id = match["id_number"]
                    
                    response["message"] = f"Identifying: {match['name']}"
                    response["color"] = "yellow"
                    response["bbox"] = bbox.tolist()

                    if schedule and not is_student_enrolled(matched_id, schedule["course_code"]):
                        response["status"] = "unauthorized"
                        response["message"] = f"NOT IN ROSTER: {match['name']}"
                        response["color"] = "red"
                        response["user"] = match["name"]
                        await websocket.send_json(response)
                        continue
                    
                    # Determine automated state
                    state = get_attendance_state(matched_id, session_name)
                    
                    if state == "COMPLETED":
                        response["status"] = "completed"
                        response["message"] = f"ALREADY DONE: {match['name']}"
                        response["color"] = "orange"
                        response["action"] = "completed"
                        response["user"] = match['name']
                        response["type"] = "COMPLETED"
                    elif state == "ERROR":
                        response["status"] = "error"
                        response["message"] = "Database error"
                        response["color"] = "red"
                    else:
                        if schedule:
                            window_status = get_attendance_window_status(schedule, state)
                            if not window_status["allowed"]:
                                response["status"] = "closed"
                                response["message"] = window_status["message"]
                                response["color"] = "orange"
                                response["action"] = "closed"
                                response["type"] = state
                                response["user"] = match["name"]
                                await websocket.send_json(response)
                                continue

                        # Log as TIME IN or TIME OUT with photo evidence
                        photo_data = data.get("photo")
                        if log_attendance(matched_id, state, photo_data, session_name, schedule=schedule):
                            response["status"] = "success"
                            response["message"] = f"SUCCESS: {match['name']} ({state})"
                            response["color"] = "green"
                            response["action"] = "logged"
                            response["type"] = state
                            response["user"] = match['name']
                        else:
                            response["status"] = "error"
                            response["message"] = "Attendance could not be saved to the database"
                            response["color"] = "red"
                else:
                    response["message"] = "UNAUTHENTICATED"
                    response["color"] = "red"
                    response["bbox"] = bbox.tolist()
                    
            await websocket.send_json(response)
            
    except WebSocketDisconnect:
        print("Client disconnected")
    except Exception as exc:
        # Keep an unexpected matching/storage issue visible in the server log
        # instead of silently leaving the kiosk on "Scanning in progress".
        print(f"[WS] Attendance processing error: {exc}")
        try:
            await websocket.send_json({
                "status": "error",
                "message": "Attendance processing failed. Please restart scanning.",
                "color": "red"
            })
        except Exception:
            pass
