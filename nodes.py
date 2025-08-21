"""
WebSocket Save with Prompt ID - Direct Append Version
This version directly modifies how the image is saved to append metadata
"""

from PIL import Image
import numpy as np
import comfy.utils
import time
import json
import io
import struct


class SaveImageWebsocketPromptID:
    """
    Save images via WebSocket with prompt_id appended
    Format: [8 BYTES][PNG][COMFYUI_METADATA:{json}]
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
        
        # We need to intercept the server's image handling
        # Let's modify the ProgressBar behavior temporarily
        original_update = None
        metadata_to_append = None
        
        def custom_update(self, value, total, preview_image):
            nonlocal metadata_to_append
            
            if preview_image and len(preview_image) == 3:
                img_format, img_obj, max_size = preview_image
                
                if metadata_to_append and hasattr(img_obj, 'save'):
                    # Create a wrapper that appends metadata
                    class ImageWithAppendedData:
                        def __init__(self, img, metadata):
                            self.img = img
                            self.metadata = metadata
                            # Copy attributes
                            for attr in ['mode', 'size', 'format']:
                                if hasattr(img, attr):
                                    setattr(self, attr, getattr(img, attr))
                        
                        def save(self, fp, format=None, **kwargs):
                            # Save image normally first
                            temp_buffer = io.BytesIO()
                            self.img.save(temp_buffer, format=format or 'PNG')
                            png_data = temp_buffer.getvalue()
                            
                            # Append metadata
                            marker = b'COMFYUI_METADATA:'
                            metadata_json = json.dumps(self.metadata).encode('utf-8')
                            
                            # Write combined data
                            if hasattr(fp, 'write'):
                                fp.write(png_data)
                                fp.write(marker)
                                fp.write(metadata_json)
                            
                            print(f"[SaveImageWebsocketPromptID] Appended {len(metadata_json)} bytes of metadata")
                        
                        def __getattr__(self, name):
                            return getattr(self.img, name)
                    
                    # Replace image with wrapped version
                    preview_image = (img_format, ImageWithAppendedData(img_obj, metadata_to_append), max_size)
                    metadata_to_append = None  # Clear after use
            
            # Call original update
            if original_update:
                return original_update(self, value, total, preview_image)
        
        pbar = comfy.utils.ProgressBar(images.shape[0])
        
        # Temporarily replace the update method
        if hasattr(pbar, 'update_absolute'):
            original_update = pbar.update_absolute.__func__
            pbar.update_absolute = lambda *args, **kwargs: custom_update(pbar, *args, **kwargs)
        
        step = 0
        
        for image in images:
            # Convert to PIL Image
            i = 255. * image.cpu().numpy()
            img = Image.fromarray(np.clip(i, 0, 255).astype(np.uint8))
            
            # Set metadata for this image
            metadata_to_append = {
                "prompt_id": prompt_id,
                "node_id": "SaveImageWebsocketPromptID",
                "image_index": step,
                "total_images": images.shape[0],
                "timestamp": time.time()
            }
            
            # Send - our custom update will handle appending metadata
            pbar.update_absolute(step, images.shape[0], ("PNG", img, None))
            step += 1
        
        # Restore original update method
        if original_update:
            pbar.update_absolute = lambda self, *args, **kwargs: original_update(self, *args, **kwargs)

        print(f"[SaveImageWebsocketPromptID] Sent {images.shape[0]} images with prompt_id: {prompt_id}")
        return {}

    @classmethod
    def IS_CHANGED(s, images):
        return time.time()


NODE_CLASS_MAPPINGS = {
    "SaveImageWebsocketPromptID": SaveImageWebsocketPromptID,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "SaveImageWebsocketPromptID": "Save Image WebSocket (with Prompt ID)",
}
