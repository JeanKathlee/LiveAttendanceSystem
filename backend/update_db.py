import psycopg2

import os

DB_CONFIG = {
    "host": os.getenv("DB_HOST", "localhost"),
    "database": "face_recognition",
    "user": "admin",
    "password": "face_password",
    "port": "5432"
}

def update_database_schema():
    conn = psycopg2.connect(**DB_CONFIG)
    try:
        with conn.cursor() as cur:
            print("Updating database schema...")
            # 1. Drop existing table since we are changing the schema significantly
            # NOTE: This will delete existing data, but it's necessary for the migration
            # to split name into first_name and last_name.
            cur.execute("DROP TABLE IF EXISTS students CASCADE;")
            
            # 2. Create the new students table
            cur.execute("""
                CREATE TABLE students (
                    id SERIAL PRIMARY KEY,
                    first_name TEXT NOT NULL,
                    last_name TEXT NOT NULL,
                    id_number TEXT UNIQUE NOT NULL,
                    face_centroid vector(512),
                    is_active BOOLEAN DEFAULT TRUE,
                    registered_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """)
            
            # 3. Re-create the index
            cur.execute("""
                CREATE INDEX ON students 
                USING hnsw (face_centroid vector_cosine_ops);
            """)
            
            # 4. Create attendance_logs table
            cur.execute("""
                CREATE TABLE IF NOT EXISTS attendance_logs (
                    id SERIAL PRIMARY KEY,
                    student_id_number TEXT REFERENCES students(id_number) ON DELETE CASCADE,
                    log_type TEXT NOT NULL CHECK (log_type IN ('TIME IN', 'TIME OUT')),
                    photo_evidence TEXT,
                    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """)
            
            conn.commit()
            print("Database schema updated successfully!")
    except Exception as e:
        print(f"Error updating database: {e}")
        conn.rollback()
    finally:
        conn.close()

if __name__ == "__main__":
    confirm = input("This will recreate the students table and wipe existing registered faces. Continue? (y/n): ")
    if confirm.lower() == 'y':
        update_database_schema()
    else:
        print("Cancelled.")
