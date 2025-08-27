import os
import requests
from typing import Optional

TRACCAR_URL = os.getenv("TRACCAR_URL", "http://localhost:8082/api")
TRACCAR_USER = os.getenv("TRACCAR_USER", "admin")
TRACCAR_PASSWORD = os.getenv("TRACCAR_PASSWORD", "admin")

class TraccarService:
    def __init__(self):
        self.base_url = TRACCAR_URL
        self.session = requests.Session()
        self.authenticated = False

    def authenticate(self, username: Optional[str] = None, password: Optional[str] = None) -> bool:
        user = username or TRACCAR_USER
        pwd = password or TRACCAR_PASSWORD
        resp = self.session.post(f"{self.base_url}/session", json={"email": user, "password": pwd})
        self.authenticated = resp.status_code == 200
        return self.authenticated

    def get_devices(self):
        if not self.authenticated:
            self.authenticate()
        resp = self.session.get(f"{self.base_url}/devices")
        if resp.status_code == 200:
            return resp.json()
        return []

    def get_positions(self):
        if not self.authenticated:
            self.authenticate()
        resp = self.session.get(f"{self.base_url}/positions")
        if resp.status_code == 200:
            return resp.json()
        return []

    def get_geofences(self):
        if not self.authenticated:
            self.authenticate()
        resp = self.session.get(f"{self.base_url}/geofences")
        if resp.status_code == 200:
            return resp.json()
        return []

    def get_events(self, device_id: Optional[int] = None, from_date: Optional[str] = None, to_date: Optional[str] = None):
        if not self.authenticated:
            self.authenticate()
        params = {}
        if device_id:
            params["deviceId"] = device_id
        if from_date:
            params["from"] = from_date
        if to_date:
            params["to"] = to_date
        resp = self.session.get(f"{self.base_url}/reports/events", params=params)
        if resp.status_code == 200:
            return resp.json()
        return []
