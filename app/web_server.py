import uvicorn
import uuid
import os
import json
import pickle  # <-- ADDED: For saving the encoding file
import face_recognition  # <-- ADDED: The core face recognition library
from fastapi import FastAPI, File, UploadFile, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

# --- Basic Setup ---
app = FastAPI()
app.mount("/static", StaticFiles(directory="app/static"), name="static")

UPLOADS_DIR = "uploads"
PRESENTER_DATA_DIR = "presenter_data"
PRESENTER_DB_FILE = "presenters.json"

os.makedirs(UPLOADS_DIR, exist_ok=True)
os.makedirs(PRESENTER_DATA_DIR, exist_ok=True)

# --- Helper Functions ---
def get_presenter_db():
    if not os.path.exists(PRESENTER_DB_FILE):
        return []
    with open(PRESENTER_DB_FILE, "r") as f:
        try:
            return json.load(f)
        except json.JSONDecodeError:
            return []

def save_presenter_db(db):
    with open(PRESENTER_DB_FILE, "w") as f:
        json.dump(db, f, indent=2)

# --- NEW FUNCTION: Process and Save Face Encoding ---
def create_face_encoding(image_path):
    """Loads an image, finds the face, and returns its encoding."""
    try:
        # Load the image file
        image = face_recognition.load_image_file(image_path)
        
        # Generate encodings for all faces in the image
        # We assume the first face found is the presenter
        encodings = face_recognition.face_encodings(image)
        
        if encodings:
            return encodings[0]
        else:
            return None
    except Exception as e:
        print(f"Error processing face encoding: {e}")
        return None

# --- API Endpoints ---
@app.get("/", response_class=HTMLResponse)
async def get_upload_form(request: Request):
    with open("app/static/index.html", "r") as f:
        return HTMLResponse(content=f.read())

@app.post("/upload")
async def handle_upload(
    name: str = Form(...),
    duration: int = Form(...),
    headshot: UploadFile = File(...),
    presentation: UploadFile = File(...)
):
    presenter_id = str(uuid.uuid4())
    
    # --- 1. Save Files ---
    presenter_upload_dir = os.path.join(UPLOADS_DIR, presenter_id)
    os.makedirs(presenter_upload_dir, exist_ok=True)
    
    presentation_filename = presentation.filename
    presentation_path = os.path.join(presenter_upload_dir, presentation_filename)
    with open(presentation_path, "wb") as f:
        f.write(await presentation.read())
        
    headshot_filename = headshot.filename
    headshot_path = os.path.join(presenter_upload_dir, headshot_filename)
    with open(headshot_path, "wb") as f:
        f.write(await headshot.read())

    # --- 2. Process and Save Face Encoding ---
    # This section replaces the old TODO
    face_encoding = create_face_encoding(headshot_path)
    
    if face_encoding is None:
        # If no face is found, return an error message
        return JSONResponse(
            status_code=400,
            content={"message": "No face could be detected in the uploaded headshot. Please use a clear photo."},
        )
        
    # Define the path for the encoding file and save it
    face_encoding_filename = f"{presenter_id}.pkl"
    face_encoding_path = os.path.join(PRESENTER_DATA_DIR, face_encoding_filename)
    with open(face_encoding_path, "wb") as f:
        pickle.dump(face_encoding, f)

    # --- 3. Update the Database ---
    db = get_presenter_db()
    
    new_presenter = {
        "presenter_id": presenter_id,
        "name": name,
        "duration_minutes": duration,
        "presentation_path": presentation_path,
        "face_encoding_path": face_encoding_path, # Updated path
    }
    
    db.append(new_presenter)
    save_presenter_db(db)

    print(f"Successfully registered presenter: {name} with ID: {presenter_id}")
    
    return RedirectResponse(url="/", status_code=303)