from fastapi import FastAPI
from db import conn, cursor, create_tables, create_admin
from auth import router as auth_router

app = FastAPI()

# =========================
# STARTUP
# =========================
@app.on_event("startup")
def startup():
    create_tables()
    create_admin()

# Include auth routes
app.include_router(auth_router, prefix="/auth")


# =========================
# ADD SCHOOL
# =========================
@app.post("/schools")
def add_school(data: dict):

    cursor.execute("""
    INSERT INTO schools (school_name, school_address)
    VALUES (%s, %s)
    RETURNING id, school_name, school_address
    """, (data["school_name"], data["school_address"]))

    result = cursor.fetchone()
    conn.commit()

    return {
        "id": result[0],
        "school_name": result[1],
        "school_address": result[2]
    }

# =========================
# ADD STUDENT
# =========================
@app.post("/students")
def add_student(data: dict):

    cursor.execute("""
    INSERT INTO students (student_id, name, class, school_id)
    VALUES (%s, %s, %s, %s)
    RETURNING id, student_id, name, class, school_id
    """, (
        data["student_id"],
        data["name"],
        data["class"],
        data["school_id"]
    ))

    result = cursor.fetchone()
    conn.commit()

    return {
        "id": result[0],
        "student_id": result[1],
        "name": result[2],
        "class": result[3],
        "school_id": result[4]
    }

# =========================
# SAVE LOCATION (FROM LISTENER)
# =========================
@app.post("/location")
def save_location(data: dict):

    cursor.execute("""
    INSERT INTO student_locations
    (student_id, classroom, rssi, danger, timestamp, latency_ms)
    VALUES (%s, %s, %s, %s, %s, %s)
    """, (
        data['server_id'],
        data['classroom'],
        data['rssi'],
        bool(data['danger']),
        data['timestamp'],
        data['latency_ms']
    ))

    conn.commit()

    return {"status": "saved"}


# =========================
# GET STUDENT CURRENT LOCATION
# =========================
@app.get("/student/{student_id}/location")
def get_location(student_id: int):

    cursor.execute("""
    SELECT classroom, rssi, danger, timestamp
    FROM student_locations
    WHERE student_id = %s
    ORDER BY created_at DESC
    LIMIT 1
    """, (student_id,))

    result = cursor.fetchone()

    if not result:
        return {"message": "No data"}

    return {
        "classroom": result[0],
        "rssi": result[1],
        "danger": result[2],
        "timestamp": result[3]
    }


# =========================
# GET ALL STUDENTS
# =========================
@app.get("/students")
def get_students(student_id: int = None):

    # =========================
    # IF SPECIFIC STUDENT
    # =========================
    if student_id:

        cursor.execute("""
        SELECT s.id, s.student_id, s.name, s.class,
               l.classroom, l.rssi, l.danger, l.timestamp, l.latency_ms, l.created_at
        FROM students s
        LEFT JOIN student_locations l
        ON s.id = l.student_id
        WHERE s.student_id = %s
        ORDER BY l.created_at DESC
        LIMIT 1
        """, (student_id,))

        result = cursor.fetchone()

        if not result:
            return {"message": "Student not found"}

        return {
            "id": result[0],
            "student_id": result[1],
            "name": result[2],
            "class": result[3],
            "location": {
                "classroom": result[4],
                "rssi": result[5],
                "danger": result[6],
                "timestamp": result[7],
                "latency": result[8],
                "created_at": result[9]
            }
        }

    # =========================
    # ALL STUDENTS
    # =========================
    else:
        cursor.execute("SELECT id, student_id, name, class FROM students")
        students = cursor.fetchall()

        return {
            "students": [
                {
                    "id": s[0],
                    "student_id": s[1],
                    "name": s[2],
                    "class": s[3]
                } for s in students
            ]
        }
