from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional
from db import conn, cursor
import bcrypt

router = APIRouter()

# =========================
# REQUEST MODELS (Swagger)
# =========================

class SignupRequest(BaseModel):
    username: str
    password: str
    role: str
    student_id: Optional[str] = None


class LoginRequest(BaseModel):
    username: str
    password: str


class ResetPasswordRequest(BaseModel):
    username: str
    new_password: str


# =========================
# SIGNUP (ROLE BASED)
# =========================
@router.post("/signup")
def signup(data: SignupRequest):

    username = data.username
    password = data.password
    role = data.role.upper()
    student_id = data.student_id

    # Check if user already exists
    cursor.execute("SELECT id FROM users WHERE username=%s", (username,))
    if cursor.fetchone():
        raise HTTPException(status_code=400, detail="User already exists")

    linked_id = None

    # =========================
    # ROLE LOGIC
    # =========================

    if role == "STUDENT":
        if not student_id:
            raise HTTPException(status_code=400, detail="student_id required")

        cursor.execute("SELECT id FROM students WHERE student_id=%s", (student_id,))
        student = cursor.fetchone()

        if not student:
            raise HTTPException(status_code=404, detail="Student not found")

        linked_id = student[0]

    elif role == "PARENT":
        if not student_id:
            raise HTTPException(status_code=400, detail="student_id required")

        cursor.execute("SELECT id FROM students WHERE student_id=%s", (student_id,))
        student = cursor.fetchone()

        if not student:
            raise HTTPException(status_code=404, detail="Student not found")

        linked_id = student[0]

    elif role == "SCHOOL_ADMIN":
        # Optional: later link with school_id
        linked_id = None

    elif role == "SYSTEM_ADMIN":
        linked_id = None

    else:
        raise HTTPException(status_code=400, detail="Invalid role")

    # =========================
    # PASSWORD HASHING
    # =========================
    hashed_password = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()

    # =========================
    # INSERT USER
    # =========================
    cursor.execute("""
        INSERT INTO users (username, password_hash, role, linked_id)
        VALUES (%s, %s, %s, %s)
        RETURNING id
    """, (username, hashed_password, role, linked_id))

    user_id = cursor.fetchone()[0]
    conn.commit()

    return {
        "message": "User created successfully",
        "user_id": user_id,
        "username": username,
        "role": role,
        "linked_id": linked_id
    }


# =========================
# LOGIN
# =========================
@router.post("/login")
def login(data: LoginRequest):

    cursor.execute("""
        SELECT id, password_hash, role, linked_id
        FROM users
        WHERE username=%s
    """, (data.username,))

    user = cursor.fetchone()

    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    user_id, hashed_password, role, linked_id = user

    # Verify password
    if not bcrypt.checkpw(data.password.encode(), hashed_password.encode()):
        raise HTTPException(status_code=401, detail="Invalid password")

    return {
        "message": "Login successful",
        "user_id": user_id,
        "username": data.username,
        "role": role,
        "linked_id": linked_id
    }


# =========================
# RESET PASSWORD
# =========================
@router.post("/reset-password")
def reset_password(data: ResetPasswordRequest):

    # Check user exists
    cursor.execute("SELECT id FROM users WHERE username=%s", (data.username,))
    user = cursor.fetchone()

    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    # Hash new password
    hashed_password = bcrypt.hashpw(data.new_password.encode(), bcrypt.gensalt()).decode()

    cursor.execute("""
        UPDATE users
        SET password_hash=%s
        WHERE username=%s
    """, (hashed_password, data.username))

    conn.commit()

    return {
        "message": "Password reset successful"
    }
