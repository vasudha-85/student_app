from fastapi import FastAPI

import admins, auth, infrastructure, student, tracking
from db import get_connection


app = FastAPI()
# admin(all admin logic in one file)
app.include_router(admins.router, prefix="/admin", tags=["Admin"])
app.include_router(infrastructure.router, prefix="/infra", tags=["Infrastructure"])
app.include_router(student.router, prefix="/student", tags=["Student"])
app.include_router(tracking.router, prefix="/tracking", tags=["Tracking"])
# auth routes
app.include_router(auth.router, prefix="/auth", tags=["Authentication"])