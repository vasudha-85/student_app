import psycopg2
import os
from dotenv import load_dotenv
import bcrypt

load_dotenv()

def get_connection():
    return psycopg2.connect(
        dbname=os.getenv("DB_NAME"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        host=os.getenv("DB_HOST"),
        port=os.getenv("DB_PORT")
    )

conn = get_connection()
cursor = conn.cursor()

def create_tables():

    # =========================
    # SCHOOLS
    # =========================
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS schools (
        id SERIAL PRIMARY KEY,
        name TEXT UNIQUE,
        address TEXT,
        status TEXT CHECK (status IN ('pending','approved','rejected')) DEFAULT 'pending',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """)

    # =========================
    # USERS
    # =========================
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id SERIAL PRIMARY KEY,

        username TEXT UNIQUE NOT NULL,
        email TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,

        role TEXT CHECK (role IN ('parent','school_admin','super_admin')) NOT NULL,

        mobile_number TEXT,

        school_id INTEGER REFERENCES schools(id) ON DELETE SET NULL,

        status TEXT CHECK (status IN ('pending','approved','rejected')) DEFAULT 'pending',

        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """)

    # ✅ ADD NEW COLUMNS (SAFE WAY)
    cursor.execute("""
        ALTER TABLE users 
        ADD COLUMN IF NOT EXISTS refresh_token TEXT;
    """)

    cursor.execute("""
        ALTER TABLE users 
        ADD COLUMN IF NOT EXISTS last_login TIMESTAMP;
    """)
    # =========================
    # STUDENTS
    # =========================
  
    # Removed parent_id from here to move to junction table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS students (
        id SERIAL PRIMARY KEY,
        student_id TEXT UNIQUE NOT NULL,
        name TEXT,
        class TEXT,
        ble_tag_id TEXT UNIQUE,
        school_id INTEGER REFERENCES schools(id) ON DELETE CASCADE,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """)

    # =========================
    # PARENT_CHILD_MAP (New Junction Table)
    # =========================
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS parent_child_map (
        id SERIAL PRIMARY KEY,
        parent_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
        student_id INTEGER REFERENCES students(id) ON DELETE CASCADE,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(parent_id, student_id) -- Prevents duplicate links
    );
    """)
    # =========================
    # INFRA TRACKING
    # =========================
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS infra_tracking (
        id SERIAL PRIMARY KEY,

        school_id INTEGER REFERENCES schools(id) ON DELETE CASCADE,

        floor_number INTEGER,
        classroom_number INTEGER,

        device_id TEXT,
        device_status TEXT,

        student_id INTEGER REFERENCES students(id) ON DELETE CASCADE,

        ble_tag_id TEXT,
        location TEXT,
        rssi INTEGER,
        danger BOOLEAN,

        timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """)

    # =========================
    # INDEXES (performance)
    # =========================
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_users_school ON users(school_id);")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_students_school ON students(school_id);")

    conn.commit()
    print("✅ Tables created with FK + constraints + indexes")




    
# =========================
# CREATE SUPER ADMIN
# =========================
def create_admin():
    username = os.getenv("ADMIN_USERNAME")
    email = os.getenv("ADMIN_MAIL_ID")
    password = os.getenv("ADMIN_PASSWORD")

    if not email:
        raise Exception("❌ ADMIN_MAIL_ID missing")

    if not password:
        raise Exception("❌ ADMIN_PASSWORD missing")

    cursor.execute("SELECT * FROM users WHERE email=%s", (email,))
    admin = cursor.fetchone()

    if not admin:
        hashed = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()

        cursor.execute("""
        INSERT INTO users (username, email, password_hash, role)
        VALUES (%s, %s, %s, %s)
        """, (username, email, hashed, "super_admin"))

        conn.commit()
        print("✅ Super Admin created")
    else:
        print("ℹ️ Admin already exists")

# =========================
# RUN
# =========================
if __name__ == "__main__":
    print("🚀 Running DB setup...")
    create_tables()
    create_admin()
    print("✅ Setup completed")
