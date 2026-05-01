from fastapi import APIRouter, HTTPException
from db import get_connection

router = APIRouter()

# =========================
# SUPER ADMIN APIs
# =========================

@router.post("/add-school")
def add_school(name: str, address: str):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
    INSERT INTO schools (name, address)
    VALUES (%s, %s)
    """, (name, address))

    conn.commit()
    return {"message": "School added"}


@router.get("/schools")
def get_schools():
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT id, name, address, status FROM schools
    """)
    data = cursor.fetchall()

    return {"schools": data}

@router.put("/approve-school/{school_id}")
def approve_school(school_id: int):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT id FROM schools WHERE id=%s", (school_id,))
    if not cursor.fetchone():
        raise HTTPException(status_code=404, detail="School not found")

    cursor.execute("""
        UPDATE schools SET status='approved' WHERE id=%s
    """, (school_id,))

    conn.commit()
    return {"message": "School approved"}



@router.put("/reject-school/{school_id}")
def reject_school(school_id: int):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
    UPDATE schools SET status='rejected' WHERE id=%s
    """, (school_id,))

    conn.commit()
    return {"message": "School rejected"}


# =========================
# SCHOOL ADMIN APIs
# =========================

@router.put("/update-school/{school_id}")
def update_school(school_id: int, name: str, address: str):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
    UPDATE schools SET name=%s, address=%s WHERE id=%s
    """, (name, address, school_id))

    conn.commit()
    return {"message": "School updated"}

@router.put("/approve-admin/{admin_id}")
def approve_admin(admin_id: int):

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        UPDATE users
        SET status='approved'
        WHERE id=%s AND role='school_admin'
    """, (admin_id,))

    conn.commit()
    return {"message": "School admin approved"}


# =========================
# APPROVE PARENT
# =========================

@router.put("/approve-parent/{parent_id}")
def approve_parent(parent_id: int):

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        UPDATE users
        SET status='approved'
        WHERE id=%s AND role='parent'
    """, (parent_id,))

    conn.commit()
    return {"message": "Parent approved"}

@router.post("/link-children")
def link_children(parent_id: int, student_ids: list[str]):

    conn = get_connection()
    cursor = conn.cursor()

    # ✅ check parent exists
    cursor.execute("""
        SELECT id FROM users 
        WHERE id=%s AND role='parent'
    """, (parent_id,))
    
    if not cursor.fetchone():
        raise HTTPException(status_code=404, detail="Parent not found")

    for sid in student_ids:

        # ✅ normalize input
        sid_clean = sid.strip().upper()

        # ✅ check student + school
        cursor.execute("""
            SELECT s.id, s.school_id, sc.status
            FROM students s
            JOIN schools sc ON s.school_id = sc.id
            WHERE UPPER(TRIM(s.student_id)) = %s
        """, (sid_clean,))

        student = cursor.fetchone()

        if not student:
            raise HTTPException(
                status_code=404,
                detail=f"Student not found: {sid}"
            )

        student_db_id = student[0]
        school_status = student[2]

        # ✅ validate school approved
        if school_status != "approved":
            raise HTTPException(
                status_code=400,
                detail=f"School not approved for student: {sid}"
            )

        # ✅ insert mapping
        cursor.execute("""
            INSERT INTO parent_child_map (parent_id, student_id)
            VALUES (%s, %s)
            ON CONFLICT DO NOTHING
        """, (parent_id, student_db_id))

    conn.commit()
    cursor.close()
    conn.close()

    return {"message": "Children linked successfully"}

