from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel
import logging
import json
import os
from ai_gemini import generate_story_script, stream_story_production

# Setup logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger(__name__)

app = FastAPI(title="Mythos Director API")

class StoryRequest(BaseModel):
    prompt: str
    genre: str | None = None
    characters: str | None = None

@app.post("/generate_story")
async def generate_story_endpoint(request: StoryRequest):
    logger.info(f"Received request to generate story: {request.prompt}")
    full_prompt = request.prompt
    if request.genre:
        full_prompt += f" in the genre of {request.genre}"
    if request.characters:
        full_prompt += f" featuring {request.characters}"
    
    async def event_generator():
        try:
            msg = json.dumps({'type': 'status', 'data': "Writing the Director's Script..."})
            yield f"data: {msg}\n\n"
            
            script = await generate_story_script(full_prompt)
            if not script:
                msg = json.dumps({'type': 'error', 'data': 'Failed to build story structure. Check API key or quota.'})
                yield f"data: {msg}\n\n"
                return
                
            msg = json.dumps({'type': 'status', 'data': 'Entering Production...'})
            yield f"data: {msg}\n\n"
            
            async for event in stream_story_production(script):
                yield f"data: {json.dumps(event)}\n\n"
                
        except Exception as e:
            logger.error(f"Stream generation error: {e}")
            msg = json.dumps({'type': 'error', 'data': str(e)})
            yield f"data: {msg}\n\n"
            
    return StreamingResponse(event_generator(), media_type="text/event-stream")

# Mount temp_images directory for generated art
if not os.path.exists("temp_images"):
    os.makedirs("temp_images")
app.mount("/temp_images", StaticFiles(directory="temp_images"), name="temp_images")

# Mount static files to serve frontend
app.mount("/", StaticFiles(directory=".", html=True), name="static")
