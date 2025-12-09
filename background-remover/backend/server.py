from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
import os
import requests
import aiofiles
from dotenv import load_dotenv
import uuid
from pathlib import Path

load_dotenv()

app = FastAPI()

# CORS Configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=[os.getenv("CORS_ORIGINS", "*")],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Create uploads directory if it doesn't exist
UPLOADS_DIR = Path("/tmp/uploads")
UPLOADS_DIR.mkdir(exist_ok=True)

REMOVE_BG_API_KEY = os.getenv("REMOVE_BG_API_KEY")

@app.get("/")
async def root():
    return {"message": "Background Remover API is running"}

@app.post("/api/remove-background")
async def remove_background(file: UploadFile = File(...)):
    """
    Remove background from uploaded image using Remove.bg API
    """
    if not REMOVE_BG_API_KEY:
        raise HTTPException(status_code=500, detail="API key not configured")
    
    # Validate file type
    allowed_types = ["image/jpeg", "image/jpg", "image/png", "image/webp"]
    if file.content_type not in allowed_types:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid file type. Allowed types: {', '.join(allowed_types)}"
        )
    
    # Read file content
    content = await file.read()
    
    # Check file size (20MB limit)
    if len(content) > 20 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="File size exceeds 20MB limit")
    
    try:
        # Call Remove.bg API
        response = requests.post(
            "https://api.remove.bg/v1.0/removebg",
            files={"image_file": content},
            data={"size": "auto"},
            headers={"X-Api-Key": REMOVE_BG_API_KEY},
            timeout=30
        )
        
        if response.status_code == 200:
            # Generate unique filename
            output_filename = f"{uuid.uuid4()}.png"
            output_path = UPLOADS_DIR / output_filename
            
            # Save processed image
            async with aiofiles.open(output_path, "wb") as f:
                await f.write(response.content)
            
            return {
                "success": True,
                "filename": output_filename,
                "message": "Background removed successfully"
            }
        else:
            error_msg = response.json().get("errors", [{}])[0].get("title", "Unknown error")
            raise HTTPException(
                status_code=response.status_code,
                detail=f"Remove.bg API error: {error_msg}"
            )
    
    except requests.exceptions.Timeout:
        raise HTTPException(status_code=504, detail="Request timeout. Please try again.")
    except requests.exceptions.RequestException as e:
        raise HTTPException(status_code=500, detail=f"API request failed: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error processing image: {str(e)}")

@app.get("/api/download/{filename}")
async def download_file(filename: str):
    """
    Download processed image
    """
    file_path = UPLOADS_DIR / filename
    
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="File not found")
    
    return FileResponse(
        path=file_path,
        filename=filename,
        media_type="image/png"
    )

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)
