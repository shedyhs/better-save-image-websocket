"""
WebSocket Save with Real Prompt ID for ComfyUI
Fixed version - More compatible with ComfyUI's execution flow
"""

from PIL import Image
import numpy as np
import json
import time

try:
    import comfy.utils
    COMFY_AVAILABLE = True
except ImportError:
    COMFY_AVAILABLE = False


class WebSocketSavePromptID:
    """
    Save images via WebSocket with real prompt_id
    """
    
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "images": ("IMAGE", ),
            }
        }
    
    RETURN_TYPES = ()
    FUNCTION = "save_via_websocket"
    OUTPUT_NODE = True
    CATEGORY = "image/output"
    
    def save_via_websocket(self, images):
        if not COMFY_AVAILABLE:
            print("[WebSocketSavePromptID] Error: ComfyUI not available")
            return {}
        
        # Get prompt_id with minimal intrusion
        prompt_id = None
        
        # Try to get from server only (safest method)
        try:
            from server import PromptServer
            if hasattr(PromptServer, 'instance') and PromptServer.instance:
                server = PromptServer.instance
                if hasattr(server, 'last_prompt_id'):
                    prompt_id = str(server.last_prompt_id)
                    print(f"[WebSocketSavePromptID] Found prompt_id: {prompt_id}")
        except Exception:
            pass
        
        # Fallback if not found
        if not prompt_id:
            prompt_id = f"noid_{int(time.time() * 1000)}"
            print(f"[WebSocketSavePromptID] Using fallback prompt_id: {prompt_id}")
        
        # Process images - keep it simple like the original
        try:
            pbar = comfy.utils.ProgressBar(images.shape[0])
            step = 0
            
            for image in images:
                # Convert exactly like the original SaveImageWebsocket
                i = 255. * image.cpu().numpy()
                img = Image.fromarray(np.clip(i, 0, 255).astype(np.uint8))
                
                # Simple metadata
                metadata = json.dumps({
                    "prompt_id": prompt_id,
                    "index": step
                })
                
                # Send via WebSocket
                pbar.update_absolute(step, images.shape[0], ("PNG", img, metadata))
                step += 1
            
            print(f"[WebSocketSavePromptID] Sent {images.shape[0]} images with prompt_id: {prompt_id}")
            
        except Exception as e:
            print(f"[WebSocketSavePromptID] Error: {e}")
        
        # Return empty dict like the original
        return {}
    
    @classmethod
    def IS_CHANGED(cls, images):
        # Same as original
        return time.time()


# Alternative: Minimal wrapper around original SaveImageWebsocket
class WebSocketSavePromptIDMinimal:
    """
    Minimal version - wraps the original with prompt_id
    """
    
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "images": ("IMAGE", ),
            }
        }
    
    RETURN_TYPES = ()
    FUNCTION = "save_images"  # Same function name as original
    OUTPUT_NODE = True
    CATEGORY = "image/output"
    
    def save_images(self, images):
        """Same signature as original SaveImageWebsocket"""
        if not COMFY_AVAILABLE:
            return {}
        
        # Get prompt_id quietly
        prompt_id = "unknown"
        try:
            from server import PromptServer
            if hasattr(PromptServer, 'instance') and PromptServer.instance:
                if hasattr(PromptServer.instance, 'last_prompt_id'):
                    prompt_id = str(PromptServer.instance.last_prompt_id)
        except:
            pass
        
        # Process exactly like original
        pbar = comfy.utils.ProgressBar(images.shape[0])
        step = 0
        
        for image in images:
            i = 255. * image.cpu().numpy()
            img = Image.fromarray(np.clip(i, 0, 255).astype(np.uint8))
            
            # Only difference: add metadata
            metadata = f'{{"prompt_id":"{prompt_id}","i":{step}}}'
            
            pbar.update_absolute(step, images.shape[0], ("PNG", img, metadata))
            step += 1
        
        return {}
    
    @classmethod
    def IS_CHANGED(cls, images):
        return time.time()


NODE_CLASS_MAPPINGS = {
    "WebSocketSavePromptID": WebSocketSavePromptID,
    "WebSocketSavePromptIDMinimal": WebSocketSavePromptIDMinimal,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "WebSocketSavePromptID": "Save Image WebSocket (with Prompt ID)",
    "WebSocketSavePromptIDMinimal": "Save Image WebSocket (Minimal + ID)",
}
