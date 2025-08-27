# FastAPI backend for Vehicle Tracking Web App

## How to run

1. Activate the virtual environment:
   ```bash
   source venv/bin/activate
   ```
2. Start the FastAPI server:
   ```bash
   uvicorn app.main:app --reload
   ```

The API will be available at http://127.0.0.1:8000

## Next Steps
- Add endpoints for Traccar integration, authentication, and vehicle data.
- Connect frontend to this backend.
