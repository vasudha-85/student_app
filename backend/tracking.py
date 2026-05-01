from fastapi import APIRouter
from db import get_connection

router = APIRouter()

@router.post("/")
def add_tracking(student_id: int, location: str, ble_tag: str):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
    INSERT INTO tracking (student_id, location, ble_tag_id)
    VALUES (%s, %s, %s)
    """, (student_id, location, ble_tag))

    conn.commit()
    return {"message": "Tracking saved"}
# location.py OR inside tracking.py


@router.post("/location")
def save_location(data: dict):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO infra_tracking (
            school_id,
            student_id,
            ble_tag_id,
            location,
            rssi,
            danger,
            timestamp
        )
        VALUES (%s,%s,%s,%s,%s,%s,NOW())
    """, (
        data.get("school_id"),
        data.get("server_id"),
        data.get("ble_tag_id"),
        data.get("classroom"),
        data.get("rssi"),
        data.get("danger")
    ))

    conn.commit()
    return {"status": "saved"}
