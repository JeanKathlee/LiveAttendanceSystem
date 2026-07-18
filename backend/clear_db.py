import psycopg2
import os

DB_CONFIG = {
    "host": os.getenv("DB_HOST", "localhost"),
    "database": "face_recognition",
    "user": "admin",
    "password": "face_password",
    "port": "5432"
}

def clear_database():
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        with conn.cursor() as cur:
            # 1. Fetch current counts for safety preview
            cur.execute("SELECT COUNT(*) FROM students;")
            student_count = cur.fetchone()[0]

            cur.execute("SELECT COUNT(*) FROM attendance_logs;")
            log_count = cur.fetchone()[0]

            print("=" * 60)
            print("                DATABASE CLEANER UTILITY")
            print("=" * 60)
            print(f"Current Records Found:")
            print(f"  - Registered Students: {student_count}")
            print(f"  - Attendance Logs:     {log_count}")
            print("=" * 60)

            if student_count == 0 and log_count == 0:
                print("The database is already completely empty!")
                return

            # 2. Confirmation prompt
            confirm = input("⚠️  WARNING: This will permanently delete all registered students and attendance logs! \nAre you absolutely sure you want to proceed? (Type 'yes' to confirm): ")
            if confirm.strip().lower() != 'yes':
                print("\n❌ Operation cancelled. No records were deleted.")
                return

            print("\nClearing tables...")
            # Truncate tables and reset auto-incrementing serial IDs back to 1
            cur.execute("TRUNCATE TABLE students, attendance_logs RESTART IDENTITY CASCADE;")
            conn.commit()
            
            print("🎉 Success! The database has been completely cleared and reset.")
            
    except Exception as e:
        print(f"\n❌ Error connecting or clearing database: {e}")
        if 'conn' in locals() and conn:
            conn.rollback()
    finally:
        if 'conn' in locals() and conn:
            conn.close()

if __name__ == "__main__":
    clear_database()
