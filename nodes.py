"""
WebSocket Save with Prompt ID - Version with COMFYUI_METADATA marker
Compatible with TypeScript client implementation
"""

from PIL import Image
import numpy as np
import comfy.utils
import time
import json
import io


class SaveImageWebsocketPromptID:
    """
    Save images via WebSocket with prompt_id
    Appends metadata with COMFYUI_METADATA: marker for easy extraction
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
            
            # Create a custom wrapper that will append metadata after the image
            class ImageWithMetadata:
                def __init__(self, pil_image, metadata_dict):
                    self.image = pil_image
                    self.metadata = metadata_dict
                    # Copy PIL Image attributes for compatibility
                    self.mode = pil_image.mode
                    self.size = pil_image.size
                    self.format = 'PNG'
                
                def save(self, fp, format=None, **params):
                    """Save image and then append metadata with marker"""
                    # First, save the image normally (lossless PNG)
                    self.image.save(fp, format=format or 'PNG', compress_level=1, **params)
                    
                    # Then append our metadata with the marker
                    if hasattr(fp, 'write'):
                        # Add the marker that the TypeScript client expects
                        marker = b'COMFYUI_METADATA:'
                        metadata_json = json.dumps(self.metadata).encode('utf-8')
                        
                        fp.write(marker)
                        fp.write(metadata_json)
                        
                        print(f"[SaveImageWebsocketPromptID] Appended metadata with marker: {len(metadata_json)} bytes")
                
                def __getattr__(self, name):
                    # Delegate all other attributes to the PIL Image
                    return getattr(self.image, name)
            
            # Create metadata dictionary
            metadata = {
                "prompt_id": prompt_id,
                "node_id": "SaveImageWebsocketPromptID",
                "image_index": step,
                "total_images": images.shape[0],
                "timestamp": time.time()
            }
            
            # Wrap the image with metadata
            img_with_metadata = ImageWithMetadata(img, metadata)
            
            # Send via WebSocket (will append metadata when saved)
            pbar.update_absolute(step, images.shape[0], ("PNG", img_with_metadata, None))
            step += 1

        print(f"[SaveImageWebsocketPromptID] Sent {images.shape[0]} images with prompt_id: {prompt_id}")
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
