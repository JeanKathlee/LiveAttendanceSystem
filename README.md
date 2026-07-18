# Live Face Recognition Attendance & Registration System: Complete User Guide

This guide provides step-by-step instructions on how to set up, operate, and manage the Face Recognition Attendance Kiosk.

---

## 1. Network & Connection Setup

The system is designed to run completely offline using its own built-in Wi-Fi Hotspot (ideal for a Raspberry Pi or Linux laptop acting as the kiosk). 

### Turning on the Hotspot
1. On the main terminal/machine, run the following command to enable the hotspot:
   ```bash
   ./toggle_hotspot.sh
   ```
2. The terminal will broadcast its own Wi-Fi network.
   * **Wi-Fi Name (SSID):** `USJR_Attendance_Kiosk`
   * **Wi-Fi Password:** `usjr1234`

### Connecting Client Devices (Phones / Laptops)
1. On your phone, laptop, or tablet, connect to the `USJR_Attendance_Kiosk` Wi-Fi using the password above.
2. Open a web browser on that device and go to the Dashboard Link:
   * **URL:** `http://10.42.0.1:8001`
*(Note: If you are not using the hotspot and just running it locally on the same computer, you can use `http://localhost:8001` instead).*

---

## 2. Starting the Server Engine

Before you can access any of the web pages, the AI engine and web server must be running.
1. Open a terminal in the project folder.
2. Run the launch script:
   ```bash
   ./launch.sh
   ```
This will start the engine on port `8001`. Keep this terminal window open in the background.

---

## 3. Admin Configuration & CSV Import

Before the system can recognize faces, you must tell it who is allowed to register by importing a Student Roster CSV.

1. Open your browser and go to the Admin portal:
   * **URL:** `http://10.42.0.1:8001/admin` (or `http://localhost:8001/admin`)
2. Enter the Admin Password:
   * **Password:** `usjradmin`
3. In the Admin Dashboard, look for the **Import CSV** section.

### Valid CSV Format
Your `.csv` file must have exactly three columns with the headers: `ID`, `First Name`, and `Last Name`. Do not include extra spaces in the headers.

**Example format:**
```csv
ID,First Name,Last Name
DEMO0001,Alex,Sample
DEMO0002,Bianca,Demo
DEMO0003,Carlos,Example
```
4. Click "Upload" to insert these students into the database. They are now eligible to register their faces.

---

## 4. Registering Student Faces

Once a student is in the database (via the CSV import), they need to scan their face into the system.

1. Go to the Registration Portal:
   * **URL:** `http://10.42.0.1:8001/register`
2. The student types in their exact **ID Number** (e.g., `DEMO0001`).
3. Click "Start Camera".
4. The system will automatically take 15 snapshots of the student's face. The student should look straight at the camera and ensure the room is well-lit.
5. A success message will appear once the mathematical face vector is saved. The student only needs to do this **once**.

---

## 5. Live Attendance & Creating a Session

For daily use, set up a tablet or screen pointing at the entrance to scan students as they walk in.

1. Open the Live Attendance portal:
   * **URL:** `http://10.42.0.1:8001/authenticate`
2. **Setting up a Session:** 
   * When you open the attendance page, it will prompt you to enter a **Session Name** (e.g., `Midterm_Exam_Room_A` or `Monday_Math_Class`). 
   * This session name groups all the `TIME IN` and `TIME OUT` logs together for that specific event.
3. Students simply walk up and look at the camera.
4. The system will detect their face, match it, and automatically determine their state:
   * **First scan:** Logs them as **TIME IN** (Flashes Green).
   * **Second scan:** Logs them as **TIME OUT** (Flashes Green).
   * **Third scan:** Flashes Orange indicating they have **ALREADY COMPLETED** attendance for this session.

---

## 6. Viewing Logs & Managing Data

As the admin, you can monitor the event live.
1. Go back to the Admin Dashboard (`http://10.42.0.1:8001/admin/dashboard`).
2. **Attendance Logs:** See a real-time list of who has timed in and timed out, along with the timestamp.
3. **Sessions:** View and manage different active sessions.
4. **Gallery:** View the actual photo evidence captured by the camera at the exact moment the student timed in or timed out. This prevents "buddy punching" or fake scans. 
5. **Manage Students:** You can manually delete users or add single students if they missed the CSV import.
