from fastapi import FastAPI, Depends, HTTPException
from fastapi import status
from pydantic import BaseModel
from typing import List, Optional
from sqlalchemy.orm import Session
from .traccar_service import TraccarService
from .db import SessionLocal, Device
from .auth import fastapi_users, auth_backend, current_active_user, current_superuser
from .models import User, UserCreate, UserRead, UserUpdate

# --- FastAPI app and routers ---
app = FastAPI()
traccar = TraccarService()

# --- FastAPI Users routes ---
app.include_router(
    fastapi_users.get_auth_router(auth_backend),
    prefix="/auth/jwt",
    tags=["auth"],
)
app.include_router(
    fastapi_users.get_register_router(UserRead, UserCreate),
    prefix="/auth",
    tags=["auth"],
)
app.include_router(
    fastapi_users.get_users_router(UserRead, UserUpdate),
    prefix="/users",
    tags=["users"],
)

# Geofence CRUD endpoints (Traccar integration)
class GeofenceCreate(BaseModel):
    name: str
    area: str  # WKT string
    description: Optional[str] = None

class GeofenceUpdate(BaseModel):
    name: Optional[str] = None
    area: Optional[str] = None
    description: Optional[str] = None

# Create geofence (owner only)
@app.post("/geofences", tags=["geofence"])
async def create_geofence(geofence: GeofenceCreate, user: User = Depends(current_active_user)):
    # Pass user.id as owner reference if needed
    return traccar.create_geofence(geofence.dict(), user_id=str(user.id))

# List geofences (owned or all if admin)
@app.get("/geofences/my", tags=["geofence"])
async def list_my_geofences(user: User = Depends(current_active_user)):
    geofences = traccar.get_geofences()
    if user.is_superuser:
        return geofences
    # Filter by geofences owned by user (if owner_id is stored in description or metadata)
    return [g for g in geofences if g.get("description", "").find(str(user.id)) != -1]

# Update geofence (owner or admin)
@app.put("/geofences/{geofence_id}", tags=["geofence"])
async def update_geofence(geofence_id: int, geofence: GeofenceUpdate, user: User = Depends(current_active_user)):
    # Only allow if user owns geofence or is admin
    geofences = traccar.get_geofences()
    target = next((g for g in geofences if g["id"] == geofence_id), None)
    if not target:
        raise HTTPException(status_code=404, detail="Geofence not found")
    if not user.is_superuser and str(user.id) not in target.get("description", ""):
        raise HTTPException(status_code=403, detail="Not allowed")
    return traccar.update_geofence(geofence_id, geofence.dict(exclude_unset=True))

# Delete geofence (owner or admin)
@app.delete("/geofences/{geofence_id}", tags=["geofence"])
async def delete_geofence(geofence_id: int, user: User = Depends(current_active_user)):
    geofences = traccar.get_geofences()
    target = next((g for g in geofences if g["id"] == geofence_id), None)
    if not target:
        raise HTTPException(status_code=404, detail="Geofence not found")
    if not user.is_superuser and str(user.id) not in target.get("description", ""):
        raise HTTPException(status_code=403, detail="Not allowed")
    return traccar.delete_geofence(geofence_id)

# Notification endpoint: Get geofence breach events for current user
@app.get("/notifications/geofence-breaches", tags=["notifications"])
async def geofence_breach_notifications(user: User = Depends(current_active_user)):
    # Get all geofence breach events from Traccar
    events = traccar.get_events()
    # Filter for geofence breach events for user's vehicles (if possible)
    # For demo: filter by event type and user id in geofence description
    user_events = [e for e in events if e.get("type") == "geofenceEnter" and str(user.id) in e.get("attributes", {}).get("description", "")]
    return user_events




# --- FastAPI Users routes ---
app.include_router(
    fastapi_users.get_auth_router(auth_backend),
    prefix="/auth/jwt",
    tags=["auth"],
)
app.include_router(
    fastapi_users.get_register_router(UserRead, UserCreate),
    prefix="/auth",
    tags=["auth"],
)
app.include_router(
    fastapi_users.get_users_router(UserRead, UserUpdate),
    prefix="/users",
    tags=["users"],
)

from typing import Optional
# In-memory vehicle storage
vehicles = []

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

class VehicleData(BaseModel):
    latitude: float
    longitude: float
    driver_name: str
    vehicle_no_plate: str
    public: int  # 0 = public, 1 = private
    accident: int  # 0 = no accident, 1 = accident
    owner_id: Optional[str] = None  # user id of owner if private

class DeviceCreate(BaseModel):
    device_name: str
    username: str
    password: str
    description: str = None
# ...existing code...


# Admin endpoint: Add device credentials (superuser only)
@app.post("/admin/device")
def add_device(device: DeviceCreate, db: Session = Depends(get_db), user: User = Depends(current_superuser)):
    db_device = db.query(Device).filter(Device.username == device.username).first()
    if db_device:
        raise HTTPException(status_code=400, detail="Device with this username already exists.")
    new_device = Device(
        device_name=device.device_name,
        username=device.username,
        password=device.password,
        description=device.description
    )
    db.add(new_device)
    db.commit()
    db.refresh(new_device)
    return {"success": True, "device_id": new_device.id}

# Admin endpoint: List all devices (superuser only)
@app.get("/admin/devices", response_model=List[DeviceCreate])
def list_devices(db: Session = Depends(get_db), user: User = Depends(current_superuser)):
    return db.query(Device).all()

@app.post("/vehicle")
def add_vehicle(data: VehicleData, user: User = Depends(current_active_user)):
    # If private, set owner_id to current user
    if data.public == 1:
        data.owner_id = str(user.id)
    vehicles.append(data)
    return {"success": True, "message": "Vehicle data added."}

@app.get("/vehicles/public", response_model=List[VehicleData])
def get_public_vehicles():
    return [v for v in vehicles if v.public == 0]

@app.get("/vehicles/private", response_model=List[VehicleData])
def get_private_vehicles(user: User = Depends(current_active_user)):
    # Only show private vehicles owned by user or if user is superuser, show all
    if user.is_superuser:
        return [v for v in vehicles if v.public == 1]
    return [v for v in vehicles if v.public == 1 and v.owner_id == str(user.id)]

@app.get("/vehicles/accidents", response_model=List[VehicleData])
def get_accident_vehicles():
    return [v for v in vehicles if v.accident == 1]

@app.get("/")
def read_root():
    return {"message": "Vehicle Tracking Backend (FastAPI) is running!"}

@app.get("/devices")
def get_devices():
    """Get all devices from Traccar server."""
    return traccar.get_devices()

@app.get("/positions")
def get_positions():
    """Get all device positions from Traccar server."""
    return traccar.get_positions()

@app.get("/geofences")
def get_geofences():
    """Get all geofences from Traccar server."""
    return traccar.get_geofences()

@app.get("/events")
def get_events(device_id: int = None, from_date: str = None, to_date: str = None):
    """Get events (notifications) from Traccar server."""
    return traccar.get_events(device_id, from_date, to_date)

# Optionally remove legacy /login endpoint if FastAPI Users is used for all auth
