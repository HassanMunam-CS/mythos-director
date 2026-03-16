import os
import logging
import asyncio
import time
import wave
import io
import base64
import json
import uuid
from google import genai
from google.genai import types
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)

# -----------------
# DATA MODELS
# -----------------
class StoryBlock(BaseModel):
    block_type: str = Field(description="The type of block. Must be one of: 'text', 'image', 'video'.")
    content: str = Field(description="If text, the narration. If image/video, a highly detailed prompt describing what the media should show.")

class StoryScript(BaseModel):
    blocks: list[StoryBlock] = Field(description="A chronologically ordered list of scene blocks to be rendered to the user.")

# -----------------
# AUTHENTICATION & CLIENT
# -----------------

def _setup_adc():
    """Ensure Application Default Credentials are found, even in legacy paths."""
    if os.getenv("GOOGLE_APPLICATION_CREDENTIALS"):
        return
    
    # Check common legacy paths discovered during testing
    appdata = os.getenv("APPDATA")
    if appdata:
        legacy_path = os.path.join(appdata, "gcloud", "legacy_credentials", "YOUR_GOOGLE_ACCOUNT_EMAIL", "adc.json")
        if os.path.exists(legacy_path):
            os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = legacy_path
            logger.info(f"Using ADC from legacy path: {legacy_path}")
            return

_setup_adc()

# Initialize Vertex AI Client globally
# Set GOOGLE_CLOUD_PROJECT env var or replace the placeholder below with your project ID
client = genai.Client(
    vertexai=True, 
    project=os.getenv('GOOGLE_CLOUD_PROJECT', 'YOUR_GOOGLE_CLOUD_PROJECT_ID'), 
    location='us-central1'
)

async def generate_image_url(image_prompt: str) -> str:
    """Generate an image using Vertex AI Imagen 3.0 and return as a base64 data URI."""
    try:
        logger.info(f"Producing scene illustration via Imagen 3.0: {image_prompt[:50]}...")
        
        # Vertex AI Imagen 3.0 call
        response = await asyncio.to_thread(
            client.models.generate_images,
            model='imagen-3.0-generate-002',
            prompt=image_prompt,
            config=types.GenerateImagesConfig(
                number_of_images=1,
                aspect_ratio="16:9",
                output_mime_type="image/jpeg"
            )
        )
        
        if response and response.generated_images:
            img_bytes = response.generated_images[0].image.image_bytes
            
            # Save to disk instead of sending huge base64 in SSE
            filename = f"{uuid.uuid4()}.jpg"
            filepath = os.path.join("temp_images", filename)
            with open(filepath, "wb") as f:
                f.write(img_bytes)
            
            return f"/temp_images/{filename}"
        
        logger.warning(f"Vertex Imagen returned no images. Likely safety filter triggered for: {image_prompt[:50]}")
            
    except Exception as e:
        logger.error(f"Vertex Imagen generation failed: {e}")
    
    # Final fallback if generation or safety filter fails (transparent 1x1 pixel to avoid broken icons)
    return "data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7"

async def generate_video_url(video_prompt: str) -> str:
    """Generate a video using Vertex AI Veo and return a local URL."""
    try:
        logger.info(f"Producing video via Veo: {video_prompt[:60]}...")
        
        # Start the async video generation operation
        operation = await asyncio.to_thread(
            client.models.generate_videos,
            model='veo-2.0-generate-001',
            prompt=video_prompt,
            config=types.GenerateVideosConfig(
                aspect_ratio="16:9",
                number_of_videos=1,
            )
        )
        
        # Poll until the video is ready (max ~3 minutes)
        max_polls = 36  # 36 * 5s = 180s
        for _ in range(max_polls):
            if operation.done is True:
                break
            await asyncio.sleep(5)
            operation = await asyncio.to_thread(
                client.operations.get, operation
            )
        
        if operation.done is not True:
            logger.warning("Video generation timed out after 3 minutes.")
            return ""
        
        if operation.response and operation.response.generated_videos:
            generated_video = operation.response.generated_videos[0]
            
            # Save to disk instead of sending huge data in SSE
            filename = f"{uuid.uuid4()}.mp4"
            filepath = os.path.join("temp_images", filename)
            
            # Direct byte retrieval works on Vertex AI
            video_bytes = generated_video.video.video_bytes
            with open(filepath, "wb") as f:
                f.write(video_bytes)
            
            logger.info(f"Video saved: {filepath} ({len(video_bytes)} bytes)")
            return f"/temp_images/{filename}"
        
        logger.warning(f"Veo returned no videos for: {video_prompt[:50]}")
        return ""
            
    except Exception as e:
        logger.error(f"Vertex Veo video generation failed: {e}")
        return ""

async def generate_story_script(prompt: str) -> StoryScript | None:
    """
    Step 1: AI acts as a Director and writes the entire interleaved script.
    Uses gemini-2.5-flash on Vertex AI.
    """
    system_instruction = (
        "You are a visionary Creative Director. The user will give you a story prompt. "
        "Your task is to write a cohesive, engaging story SCRIPT. "
        "Crucially, you must frequently interleave blocks of 'text' (narration) with blocks of 'image' (still illustrations) "
        "AND blocks of 'video' (short cinematic clips). "
        "A good story should have a MIX of both 'image' and 'video' blocks — use 'video' for action scenes, "
        "dramatic moments, or transitions, and 'image' for establishing shots, portraits, or detailed scenes. "
        "When generating 'image' or 'video' blocks, the 'content' field must be a highly detailed, descriptive prompt "
        "for an AI artist/filmmaker. Tell the story naturally, insert a media block, and then continue narrating as if "
        "it is one fluid multimedia piece. Aim for at least 2 video blocks and 2 image blocks in each story."
    )
    
    try:
        logger.info(f"Generating StoryScript for prompt: {prompt}")
        
        response = await asyncio.to_thread(
            client.models.generate_content,
            model="gemini-2.5-flash",
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction=system_instruction,
                temperature=0.8,
                response_mime_type="application/json",
                response_schema=StoryScript,
            )
        )
        
        if not response or not response.text:
            return None
            
        script_dict = json.loads(response.text)
        return StoryScript(**script_dict)
    except Exception as e:
        logger.error(f"Failed to generate story script on Vertex: {e}")
        return None

async def stream_story_production(script: StoryScript):
    """
    Step 2: The Production Layer. Takes the script and resolves media calls.
    """
    full_narrative = []

    for block in script.blocks:
        if block.block_type == "text":
            words = block.content.split(' ')
            current_chunk = ""
            for word in words:
                current_chunk += word + " "
                if len(current_chunk) > 30:
                    yield {"type": "text", "data": current_chunk}
                    current_chunk = ""
                    await asyncio.sleep(0.02)
            if current_chunk:
                yield {"type": "text", "data": current_chunk}
            yield {"type": "text", "data": "\n\n"}
            full_narrative.append(block.content)
            
            # Generate real human-sounding narration for this paragraph
            try:
                audio_data_uri = await _generate_cloud_tts(block.content)
                if audio_data_uri:
                    yield {"type": "narrate_audio", "data": audio_data_uri}
                else:
                    yield {"type": "narrate", "data": block.content}
            except Exception as e:
                logger.warning(f"Cloud TTS failed for block, falling back to browser: {e}")
                yield {"type": "narrate", "data": block.content}

        elif block.block_type == "image":
            yield {"type": "status", "data": "Painting scene with Imagen 3..."}
            url = await generate_image_url(block.content)
            yield {"type": "image", "data": url}
            
        elif block.block_type == "video":
            yield {"type": "status", "data": "🎬 Generating cinematic video with Veo... (this may take a minute)"}
            url = await generate_video_url(block.content)
            if url:
                yield {"type": "video", "data": url}
            else:
                # Fallback to image if video generation fails
                yield {"type": "status", "data": "Video unavailable, generating still image instead..."}
                url = await generate_image_url(block.content)
                yield {"type": "image", "data": url}
            
    yield {"type": "status", "data": "Story complete! ✨"}


async def _generate_cloud_tts(text: str) -> str:
    """Generate human-sounding narration using Google Cloud Text-to-Speech Neural2 voice."""
    try:
        from google.cloud import texttospeech
        tts_client = texttospeech.TextToSpeechClient()
        
        # Use SSML for expressive, storytelling narration
        ssml_text = f'<speak><prosody rate="medium" pitch="+1st">{text}</prosody></speak>'
        
        synthesis_input = texttospeech.SynthesisInput(ssml=ssml_text)
        
        # Neural2-F = sweet, warm female narrator voice (most human-like)
        voice = texttospeech.VoiceSelectionParams(
            language_code="en-US",
            name="en-US-Neural2-F",
            ssml_gender=texttospeech.SsmlVoiceGender.FEMALE,
        )
        
        audio_config = texttospeech.AudioConfig(
            audio_encoding=texttospeech.AudioEncoding.MP3,
            speaking_rate=0.95,   # Slightly slower for warm storytelling
            pitch=1.0,            # Natural pitch
            volume_gain_db=2.0,   # Slightly louder for clarity
        )
        
        response = await asyncio.to_thread(
            tts_client.synthesize_speech,
            input=synthesis_input,
            voice=voice,
            audio_config=audio_config,
        )
        
        if response.audio_content:
            b64 = base64.b64encode(response.audio_content).decode('utf-8')
            logger.info(f"Cloud TTS generated {len(response.audio_content)} bytes of narration audio")
            return f"data:audio/mp3;base64,{b64}"
        
        return ""
    except Exception as e:
        logger.error(f"Google Cloud TTS error: {e}")
        raise

async def _generate_audio_offline(text: str) -> str:
    """Helper to generate audio using Gemini TTS on Vertex AI."""
    try:
        # Use gemini-1.5-flash as the most reliable modality-capable model on Vertex
        model_name = 'gemini-1.5-flash'
        logger.info(f"Generating narration audio via {model_name}...")
        
        response = await asyncio.to_thread(
            client.models.generate_content,
            model=model_name, 
            contents=f"Read this story with an engaging storytelling voice: {text}",
            config=types.GenerateContentConfig(response_modalities=["AUDIO"])
        )
        
        if not response or not response.candidates:
            logger.warning("No candidates returned for audio generation.")
            return ""
            
        parts = response.candidates[0].content.parts
        for part in parts:
            if part.inline_data and part.inline_data.mime_type.startswith("audio/"):
                audio_bytes = part.inline_data.data
                mime_type = part.inline_data.mime_type
                
                # Directly encode to base64 for the frontend audio player
                b64_encoded = base64.b64encode(audio_bytes).decode('utf-8')
                return f"data:{mime_type};base64,{b64_encoded}"
        
        logger.warning("No audio data parts found in Gemini response.")
        return ""
    except Exception as e:
        error_str = str(e).lower()
        if "allowlisted" in error_str or "unauthorized" in error_str:
            logger.warning(f"Audio modality restricted: {e}")
            raise Exception("Project not allowlisted for Vertex Audio output. Please contact Google Cloud support or use a different project.")
        else:
            logger.error(f"Vertex Audio generation error: {e}")
            raise e

