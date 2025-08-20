"""
WebSocket Save with Prompt ID - Working Workaround
This version embeds the prompt_id in the image data itself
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
    """
    
    @classmethod
    def INPUT_TYPES(s):
        return {"required": {"images": ("IMAGE", ),}}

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
        
        # Process images
        pbar = comfy.utils.ProgressBar(images.shape[0])
        step = 0
        
        for image in images:
            i = 255. * image.cpu().numpy()
            img = Image.fromarray(np.clip(i, 0, 255).astype(np.uint8))
            
            # WORKAROUND: Embed prompt_id in PNG metadata
            # Create a new image with PNG metadata
            metadata = PngImagePlugin.PngInfo()
            
            # Add our custom metadata
            metadata_dict = {
                "prompt_id": prompt_id,
                "image_index": step,
                "total_images": images.shape[0],
                "timestamp": str(time.time())
            }
            
            # Add as PNG text chunks
            metadata.add_text("prompt_id", prompt_id)
            metadata.add_text("ComfyUI_metadata", json.dumps(metadata_dict))
            
            # Save to bytes with metadata
            img_byte_arr = io.BytesIO()
            img.save(img_byte_arr, format='PNG', pnginfo=metadata)
            img_byte_arr.seek(0)
            
            # Load back as PIL Image with metadata
            img_with_metadata = Image.open(img_byte_arr)
            
            # Send with None as third parameter (no error)
            pbar.update_absolute(step, images.shape[0], ("PNG", img_with_metadata, None))
            step += 1
        
        print(f"[SaveImageWebsocketPromptID] Sent {step} images with prompt_id: {prompt_id}")
        return {}

    @classmethod
    def IS_CHANGED(s, images):
        return time.time()


class SaveImageWebsocketPromptIDCompat:
    """
    Compatible version - appends prompt_id to image data
    """
    
    @classmethod
    def INPUT_TYPES(s):
        return {"required": {"images": ("IMAGE", ),}}

    RETURN_TYPES = ()
    FUNCTION = "save_images"
    OUTPUT_NODE = True
    CATEGORY = "api/image"

    def save_images(self, images):
        # Get prompt_id
        prompt_id = None
        try:
            from server import PromptServer
            if hasattr(PromptServer, 'instance') and PromptServer.instance:
                if hasattr(PromptServer.instance, 'last_prompt_id'):
                    prompt_id = str(PromptServer.instance.last_prompt_id)
        except:
            pass
        
        if not prompt_id:
            prompt_id = f"noid_{int(time.time() * 1000)}"
        
        print(f"[SaveImageWebsocketPromptIDCompat] Processing with prompt_id: {prompt_id}")
        
        pbar = comfy.utils.ProgressBar(images.shape[0])
        
        for idx, image in enumerate(images):
            i = 255. * image.cpu().numpy()
            img = Image.fromarray(np.clip(i, 0, 255).astype(np.uint8))
            
            # Create custom image wrapper that appends metadata
            class ImageWithMetadata:
                def __init__(self, pil_image, metadata):
                    self.image = pil_image
                    self.metadata = metadata
                    # Copy PIL Image attributes
                    self.mode = pil_image.mode
                    self.size = pil_image.size
                    self.format = 'PNG'
                
                def save(self, fp, format=None, **params):
                    """Save image and then append metadata"""
                    # Save the image normally
                    self.image.save(fp, format=format or 'PNG', **params)
                    
                    # If fp is a BytesIO, append metadata
                    if hasattr(fp, 'write'):
                        # Append metadata as JSON at the end
                        metadata_json = json.dumps(self.metadata).encode('utf-8')
                        # Add a marker to find the metadata
                        fp.write(b'COMFYUI_METADATA:')
                        fp.write(metadata_json)
                
                def __getattr__(self, name):
                    # Delegate other attributes to the PIL Image
                    return getattr(self.image, name)
            
            # Create metadata
            metadata = {
                "prompt_id": prompt_id,
                "image_index": idx,
                "total_images": images.shape[0],
                "timestamp": time.time()
            }
            
            # Wrap image with metadata
            img_wrapped = ImageWithMetadata(img, metadata)
            
            # Send (will append metadata when saved)
            pbar.update_absolute(idx, images.shape[0], ("PNG", img_wrapped, None))
        
        print(f"[SaveImageWebsocketPromptIDCompat] Sent {images.shape[0]} images")
        return {}

    @classmethod
    def IS_CHANGED(s, images):
        return time.time()


NODE_CLASS_MAPPINGS = {
    "SaveImageWebsocketPromptID": SaveImageWebsocketPromptID,
    "SaveImageWebsocketPromptIDCompat": SaveImageWebsocketPromptIDCompat,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "SaveImageWebsocketPromptID": "Save Image WebSocket (with Prompt ID)",
    "SaveImageWebsocketPromptIDCompat": "Save Image WebSocket (Prompt ID Compat)",
}
