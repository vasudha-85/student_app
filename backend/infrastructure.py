from fastapi import APIRouter
from db import get_connection

router = APIRouter()

@router.post("/infra")
def create_infra(
    school_id: int,
    floor_number: int,
    classroom_number: int,
    device_location: str,
    device_status: str
):
    conn = get_connection()
    cursor = conn.cursor()

    # 1. Insert floor
    cursor.execute("""
    INSERT INTO floors (school_id, floor_number)
    VALUES (%s, %s)
    RETURNING id
    """, (school_id, floor_number))

    floor_id = cursor.fetchone()[0]

    # 2. Insert classroom
    cursor.execute("""
    INSERT INTO classrooms (floor_id, classroom_number)
    VALUES (%s, %s)
    """, (floor_id, classroom_number))

    # 3. Insert device
    cursor.execute("""
    INSERT INTO devices (school_id, location, status)
    VALUES (%s, %s, %s)
    """, (school_id, device_location, device_status))

    conn.commit()

    cursor.close()
    conn.close()

    return {
        "message": "Infrastructure created",
        "floor_id": floor_id
    }
