"""
WebSocket Save with Prompt ID - Final Production Version
100% lossless quality with embedded prompt_id
"""

from PIL import Image, PngImagePlugin
import numpy as np
import comfy.utils
import time
import json
import io


class SaveImageWebsocketPromptID:
    """
    Save images via WebSocket with prompt_id embedded in PNG metadata
    100% lossless quality, production ready
    """
    
    @classmethod
    def INPUT_TYPES(s):
        return {"required":
                    {"images": ("IMAGE", ),}
                }

    RETURN_TYPES = ()
    FUNCTION = "save_images"

    OUTPUT_NODE = True

    CATEGORY = "api/image"

    def save_images(self, images):
        # Get the real prompt_id from ComfyUI
        prompt_id = None
        try:
            from server import PromptServer
            if hasattr(PromptServer, 'instance') and PromptServer.instance:
                if hasattr(PromptServer.instance, 'last_prompt_id'):
                    prompt_id = str(PromptServer.instance.last_prompt_id)
                    print(f"[SaveImageWebsocketPromptID] Found prompt_id: {prompt_id}")
        except:
            pass
        
        if not prompt_id:
            prompt_id = f"noid_{int(time.time() * 1000)}"
            print(f"[SaveImageWebsocketPromptID] Using fallback prompt_id: {prompt_id}")
        
        pbar = comfy.utils.ProgressBar(images.shape[0])
        step = 0
        
        for image in images:
            # Convert to numpy array - maintain full precision
            img_numpy = image.cpu().numpy()
            
            # Convert to uint8 maintaining quality
            img_array = np.clip(img_numpy * 255.0, 0, 255).astype(np.uint8)
            
            # Create PIL Image
            img = Image.fromarray(img_array)
            
            # Create PNG metadata with prompt_id
            metadata = PngImagePlugin.PngInfo()
            
            # Add metadata as PNG text chunks (lossless, part of PNG standard)
            metadata.add_text("ComfyUI-PromptID", prompt_id)
            metadata.add_text("ComfyUI-Index", str(step))
            metadata.add_text("ComfyUI-Total", str(images.shape[0]))
            metadata.add_text("ComfyUI-Timestamp", str(time.time()))
            
            # Full metadata as JSON for convenience
            full_metadata = {
                "prompt_id": prompt_id,
                "index": step,
                "total": images.shape[0],
                "timestamp": time.time()
            }
            metadata.add_text("ComfyUI-Metadata", json.dumps(full_metadata))
            
            # Convert to PNG bytes with metadata (lossless)
            img_bytes = io.BytesIO()
            img.save(
                img_bytes, 
                format='PNG', 
                pnginfo=metadata,
                compress_level=1  # Fast compression, still 100% lossless
            )
            img_bytes.seek(0)
            
            # Create new PIL Image from bytes (now has metadata embedded)
            img_with_metadata = Image.open(img_bytes)
            
            # Send via WebSocket (PNG is always lossless)
            pbar.update_absolute(step, images.shape[0], ("PNG", img_with_metadata, None))
            step += 1

        print(f"[SaveImageWebsocketPromptID] Sent {images.shape[0]} lossless images with prompt_id: {prompt_id}")
        return {}

    @classmethod
    def IS_CHANGED(s, images):
        return time.time()


# Node registration
NODE_CLASS_MAPPINGS = {
    "SaveImageWebsocketPromptID": SaveImageWebsocketPromptID,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "SaveImageWebsocketPromptID": "Save Image WebSocket (with Prompt ID)",
}
