from fastapi import APIRouter
from db import get_connection

router = APIRouter()

@router.post("/")
def add_student(name: str, student_class: str, ble_tag: str, school_id: int, school_name: str):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
    INSERT INTO students (name, class, ble_tag_id, school_id,school_name)
    VALUES (%s, %s, %s, %s, %s)
    """, (name, student_class, ble_tag, school_id, school_name))

    conn.commit()

    return {"message": "Student added"}

from fastapi import APIRouter, UploadFile, File, HTTPException
import pandas as pd
from db import get_connection

router = APIRouter()

@router.post("/upload-students")
async def upload_students(
    admin_id: int,
    school_id: int,
    file: UploadFile = File(...)
):
    conn = get_connection()
    cursor = conn.cursor()

    # =========================
    # ✅ VERIFY SCHOOL ADMIN
    # =========================
    cursor.execute("""
        SELECT role, school_id, status
        FROM users
        WHERE id=%s
    """, (admin_id,))

    admin = cursor.fetchone()

    if not admin:
        raise HTTPException(status_code=404, detail="Admin not found")

    role, admin_school_id, status = admin

    if role != "school_admin":
        raise HTTPException(status_code=403, detail="Only school admin allowed")

    if status != "approved":
        raise HTTPException(status_code=403, detail="Admin not approved")

    if admin_school_id != school_id:
        raise HTTPException(
            status_code=403,
            detail="You can upload only for your school"
        )

    # =========================
    # FILE VALIDATION
    # =========================
    if not file.filename.endswith(".xlsx"):
        raise HTTPException(status_code=400, detail="Upload Excel file only")

    try:
        import pandas as pd
        df = pd.read_excel(file.file)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid Excel file")

    # =========================
    # REQUIRED COLUMNS
    # =========================
    required_columns = {"student_id", "name", "class"}

    if not required_columns.issubset(df.columns):
        raise HTTPException(
            status_code=400,
            detail=f"Excel must contain {required_columns}"
        )

    # =========================
    # INSERT DATA
    # =========================
    inserted = 0
    skipped = 0

    for _, row in df.iterrows():

        student_id = str(row["student_id"]).strip().upper()
        name = str(row["name"]).strip()
        class_name = str(row["class"]).strip()

        if not student_id:
            skipped += 1
            continue

        # check duplicate
        cursor.execute(
            "SELECT id FROM students WHERE student_id=%s",
            (student_id,)
        )

        if cursor.fetchone():
            skipped += 1
            continue

        cursor.execute("""
            INSERT INTO students (student_id, name, class, school_id)
            VALUES (%s, %s, %s, %s)
        """, (student_id, name, class_name, school_id))

        inserted += 1

    conn.commit()
    cursor.close()
    conn.close()

    return {
        "message": "Upload completed",
        "inserted": inserted,
        "skipped": skipped
    }

@router.get("/students")
def get_students(school_id: int):

    conn = get_connection()
    cursor = conn.cursor()

    # ✅ validate school
    cursor.execute("SELECT id FROM schools WHERE id=%s", (school_id,))
    if not cursor.fetchone():
        raise HTTPException(status_code=404, detail="School not found")

    cursor.execute("""
        SELECT id, student_id, name, class, created_at
        FROM students
        WHERE school_id=%s
        ORDER BY id DESC
    """, (school_id,))

    rows = cursor.fetchall()

    cursor.close()
    conn.close()

    # ✅ clean response
    students = []
    for r in rows:
        students.append({
            "id": r[0],
            "student_id": r[1],
            "name": r[2],
            "class": r[3],
            "created_at": str(r[4])
        })

    return {
        "total": len(students),
        "students": students
    }
@router.get("/students/search")
def search_students(
    school_id: int,
    class_name: str = None,
    search: str = None,
    limit: int = 10,
    offset: int = 0
):

    conn = get_connection()
    cursor = conn.cursor()

    query = """
        SELECT id, student_id, name, class, created_at
        FROM students
        WHERE school_id=%s
    """
    params = [school_id]

    # ✅ filter by class
    if class_name:
        query += " AND class=%s"
        params.append(class_name)

    # ✅ search by name or student_id
    if search:
        query += " AND (LOWER(name) LIKE %s OR LOWER(student_id) LIKE %s)"
        params.append(f"%{search.lower()}%")
        params.append(f"%{search.lower()}%")

    query += " ORDER BY id DESC LIMIT %s OFFSET %s"
    params.extend([limit, offset])

    cursor.execute(query, tuple(params))
    rows = cursor.fetchall()

    cursor.close()
    conn.close()

    return {
        "count": len(rows),
        "students": [
            {
                "id": r[0],
                "student_id": r[1],
                "name": r[2],
                "class": r[3],
                "created_at": str(r[4])
            }
            for r in rows
        ]
    }
@router.get("/parent/{parent_id}/children")
def get_parent_children(parent_id: int):

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT s.id, s.student_id, s.name, s.class, sc.name
        FROM parent_child_map pcm
        JOIN students s ON pcm.student_id = s.id
        JOIN schools sc ON s.school_id = sc.id
        WHERE pcm.parent_id=%s
    """, (parent_id,))

    rows = cursor.fetchall()

    cursor.close()
    conn.close()

    return {
        "children": [
            {
                "id": r[0],
                "student_id": r[1],
                "name": r[2],
                "class": r[3],
                "school_name": r[4]
            }
            for r in rows
        ]
    }
