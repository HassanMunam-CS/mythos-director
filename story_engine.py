import logging
import asyncio
from ai_gemini import generate_story_scene, generate_scene_image, generate_scene_audio

logger = logging.getLogger(__name__)

async def generate_full_scene(prompt: str) -> dict:
    """Generates a full scene including text, image, and audio."""
    logger.info(f"Generating full scene for prompt: {prompt}")
    
    # Generate text narration first as it drives the multimodal assets
    scene_text = await generate_story_scene(prompt)
    
    # Generate image and audio in parallel
    image_task = asyncio.create_task(generate_scene_image(scene_text))
    audio_task = asyncio.create_task(generate_scene_audio(scene_text))
    
    image_url, audio_url = await asyncio.gather(image_task, audio_task)
    
    return {
        "text": scene_text,
        "image": image_url,
        "audio": audio_url
    }

async def edit_scene(action: str, current_text: str, current_image: str) -> dict:
    """Edits an existing scene based on user request."""
    logger.info(f"Editing scene: {action}")
    new_text = await generate_story_scene(f"{action}. Current text context: {current_text}")
    
    # Generate new audio for the new text
    new_audio = await generate_scene_audio(new_text)
    
    # Regenerate image if requested by the edit context, otherwise keep current
    action_lower = action.lower()
    if any(keyword in action_lower for keyword in ["image", "picture", "character", "look", "scene"]):
        new_image = await generate_scene_image(new_text)
    else:
        new_image = current_image
        
    return {
        "text": new_text,
        "image": new_image,
        "audio": new_audio
    }
