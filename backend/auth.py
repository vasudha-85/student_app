from fastapi import APIRouter, HTTPException, Depends, Header, UploadFile, File
from pydantic import BaseModel, field_validator
from typing import Optional, List
from db import get_connection
import bcrypt
from jose import jwt, JWTError
from datetime import datetime, timedelta
import os
from dotenv import load_dotenv
import pandas as pd

load_dotenv()

router = APIRouter()

# =========================
# ENV CONFIG
# =========================
SECRET_KEY = os.getenv("JWT_SECRET")
ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("JWT_EXPIRE_MINUTES", 60))


# =========================
# MODELS
# =========================
class SignupRequest(BaseModel):
    username: str
    email: str
    password: str
    role: str
    mobile_number: Optional[str] = None
    school_id: Optional[int] = None
    student_ids: Optional[List[str]] = None

    @field_validator("role")
    def validate_role(cls, v):
        if v.lower() not in ["parent", "school_admin"]:
            raise ValueError("Invalid role")
        return v.lower()


class LoginRequest(BaseModel):
    username: Optional[str] = None
    email: Optional[str] = None
    password: str


class ResetPasswordRequest(BaseModel):
    username: str
    new_password: str


# =========================
# JWT FUNCTIONS
# =========================
def create_access_token(data: dict):
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)


def get_current_user(authorization: str = Header(...)):
    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Invalid token format")

    token = authorization.split(" ")[1]

    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id = payload.get("user_id")
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid or expired token")

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT id, role, status, school_id
        FROM users WHERE id=%s
    """, (user_id,))
    user = cursor.fetchone()

    cursor.close()
    conn.close()

    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    return {
        "id": user[0],
        "role": user[1],
        "status": user[2],
        "school_id": user[3]
    }


def require_role(role: str):
    def checker(user=Depends(get_current_user)):
        if user["role"] != role:
            raise HTTPException(status_code=403, detail="Access denied")

        if user["status"] != "approved":
            raise HTTPException(status_code=403, detail="User not approved")

        return user
    return checker


# =========================
# AUTH APIs
# =========================
@router.post("/signup")
def signup(data: SignupRequest):

    conn = get_connection()
    cursor = conn.cursor()

    # check exists
    cursor.execute(
        "SELECT id FROM users WHERE username=%s OR email=%s",
        (data.username, data.email)
    )
    if cursor.fetchone():
        raise HTTPException(status_code=400, detail="User exists")

    student_db_ids = []

    if data.role == "school_admin":

        if not data.school_id:
            raise HTTPException(status_code=400, detail="school_id required")

        cursor.execute("SELECT status FROM schools WHERE id=%s", (data.school_id,))
        school = cursor.fetchone()

        if not school:
            raise HTTPException(status_code=404, detail="School not found")

        if school[0] != "approved":
            raise HTTPException(status_code=400, detail="School not approved")

        data.mobile_number = None

    elif data.role == "parent":

        if not data.mobile_number:
            raise HTTPException(status_code=400, detail="mobile_number required")

        if data.student_ids:
            for sid in data.student_ids:
                cursor.execute("""
                    SELECT id FROM students WHERE LOWER(student_id)=LOWER(%s)
                """, (sid.strip(),))
                student = cursor.fetchone()

                if not student:
                    raise HTTPException(404, f"Student not found: {sid}")

                student_db_ids.append(student[0])

    hashed = bcrypt.hashpw(data.password.encode(), bcrypt.gensalt()).decode()

    cursor.execute("""
        INSERT INTO users (username, email, password_hash, role, mobile_number, school_id)
        VALUES (%s,%s,%s,%s,%s,%s)
        RETURNING id
    """, (
        data.username,
        data.email,
        hashed,
        data.role,
        data.mobile_number,
        data.school_id
    ))

    user_id = cursor.fetchone()[0]

    # link children
    for sid in student_db_ids:
        cursor.execute("""
            INSERT INTO parent_child_map (parent_id, student_id)
            VALUES (%s,%s) ON CONFLICT DO NOTHING
        """, (user_id, sid))

    conn.commit()
    cursor.close()
    conn.close()

    return {"message": "User created", "user_id": user_id}

@router.post("/login")
def login(data: LoginRequest):

    conn = get_connection()
    cursor = conn.cursor()

    # ✅ validate input
    if not data.username and not data.email:
        raise HTTPException(status_code=400, detail="username or email required")

    cursor.execute("""
        SELECT id, password_hash, role, status
        FROM users
        WHERE username=%s OR email=%s
    """, (data.username, data.email))

    user = cursor.fetchone()

    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    user_id, password_hash, role, status = user

    if status != "approved":
        raise HTTPException(status_code=403, detail="User not approved")

    if not bcrypt.checkpw(data.password.encode(), password_hash.encode()):
        raise HTTPException(status_code=401, detail="Invalid password")

    # ✅ generate tokens
    access_token = create_access_token({
        "user_id": user_id,
        "role": role
    })

    refresh_token = create_refresh_token({
        "user_id": user_id
    })

    # ✅ store refresh token in DB
    cursor.execute("""
        UPDATE users
        SET refresh_token=%s,
            last_login=NOW()
        WHERE id=%s
    """, (refresh_token, user_id))

    conn.commit()
    cursor.close()
    conn.close()

    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer"
    }
@router.post("/refresh")
def refresh_token_api(refresh_token: str):

    try:
        payload = jwt.decode(refresh_token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id = payload.get("user_id")
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid refresh token")

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT role FROM users
        WHERE id=%s AND refresh_token=%s
    """, (user_id, refresh_token))

    user = cursor.fetchone()

    if not user:
        raise HTTPException(status_code=401, detail="Token mismatch")

    role = user[0]

    new_access_token = create_access_token({
        "user_id": user_id,
        "role": role
    })

    cursor.close()
    conn.close()

    return {"access_token": new_access_token}

# =========================
# PROFILE
# =========================
@router.get("/profile")
def profile(user=Depends(get_current_user)):
    return user


# =========================
# UPLOAD STUDENTS (ADMIN ONLY)
# =========================
@router.post("/upload-students")
async def upload_students(
    school_id: int,
    file: UploadFile = File(...),
    user=Depends(require_role("school_admin"))
):

    if user["school_id"] != school_id:
        raise HTTPException(403, "Invalid school")

    df = pd.read_excel(file.file)

    conn = get_connection()
    cursor = conn.cursor()

    inserted = 0

    for _, row in df.iterrows():
        sid = str(row["student_id"]).strip().upper()

        cursor.execute(
            "SELECT id FROM students WHERE student_id=%s", (sid,)
        )
        if cursor.fetchone():
            continue

        cursor.execute("""
            INSERT INTO students (student_id, name, class, school_id)
            VALUES (%s,%s,%s,%s)
        """, (
            sid,
            row["name"],
            row["class"],
            school_id
        ))
        inserted += 1

    conn.commit()
    cursor.close()
    conn.close()

    return {"inserted": inserted}


# =========================
# GET CHILDREN (PARENT ONLY)
# =========================
@router.get("/my-children")
def my_children(user=Depends(require_role("parent"))):

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT s.student_id, s.name, s.class
        FROM parent_child_map pcm
        JOIN students s ON pcm.student_id = s.id
        WHERE pcm.parent_id=%s
    """, (user["id"],))

    data = cursor.fetchall()

    cursor.close()
    conn.close()

    return {"children": data}
