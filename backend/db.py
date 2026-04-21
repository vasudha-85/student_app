import psycopg2
import os
from dotenv import load_dotenv
import bcrypt

load_dotenv()

# =========================
# DB CONNECTION
# =========================
conn = psycopg2.connect(
    dbname=os.getenv("DB_NAME"),
    user=os.getenv("DB_USER"),
    password=os.getenv("DB_PASSWORD"),
    host=os.getenv("DB_HOST"),
    port=os.getenv("DB_PORT")
)

cursor = conn.cursor()


# =========================
# CREATE TABLES
# =========================
def create_tables():

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS schools (
        id SERIAL PRIMARY KEY,
        school_name TEXT,
        school_address TEXT
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS students (
        id SERIAL PRIMARY KEY,
        student_id TEXT UNIQUE,
        name TEXT,
        class TEXT,
        school_id INTEGER REFERENCES schools(id)
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS parents (
        id SERIAL PRIMARY KEY,
        parent_name TEXT
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS rooms (
        id SERIAL PRIMARY KEY,
        room_number TEXT,
        school_id INTEGER REFERENCES schools(id)
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id SERIAL PRIMARY KEY,
        username TEXT UNIQUE,
        password_hash TEXT,
        role TEXT,
        linked_id INTEGER,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS student_locations (
        id SERIAL PRIMARY KEY,
        student_id INTEGER,
        classroom TEXT,
        rssi INTEGER,
        danger BOOLEAN,
        timestamp TEXT,
        latency_ms INTEGER,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """)

    conn.commit()
    print("✅ Tables created")


# =========================
# CREATE SYSTEM ADMIN
# =========================
def create_admin():
    username = os.getenv("ADMIN_USERNAME")
    password = os.getenv("ADMIN_PASSWORD")

    cursor.execute("SELECT * FROM users WHERE role = 'SYSTEM_ADMIN'")
    admin = cursor.fetchone()

    if not admin:
        hashed = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()

        cursor.execute("""
        INSERT INTO users (username, password_hash, role)
        VALUES (%s, %s, %s)
        """, (username, hashed, "SYSTEM_ADMIN"))

        conn.commit()
        print("✅ Admin created")
    else:
        print("ℹ️ Admin already exists")
