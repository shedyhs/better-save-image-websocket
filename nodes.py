"""
Better Save Image - WebSocket and Webhook nodes for ComfyUI
Includes both WebSocket with Prompt ID and Webhook multipart/form-data support
"""

from PIL import Image
import numpy as np
import comfy.utils
import time
import json
import io
import struct
import requests
import traceback
import inspect
from datetime import datetime
from io import BytesIO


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


class WebhookSaveImage:
    """
    Save images to a webhook endpoint using multipart/form-data
    Sends images with prompt_id to any HTTP endpoint
    """
    
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "images": ("IMAGE",),
                "webhook_url": ("STRING", {
                    "default": "http://localhost:3000/webhook",
                    "multiline": False
                }),
            }
        }

    RETURN_TYPES = ()
    FUNCTION = "save_images"
    OUTPUT_NODE = True
    CATEGORY = "api/image"

    def get_prompt_id(self) -> str:
        """
        Attempts to retrieve the real prompt_id from execution context
        """
        # Method 1: Try from PromptServer (same as WebSocket node)
        try:
            from server import PromptServer
            if hasattr(PromptServer, 'instance') and PromptServer.instance:
                if hasattr(PromptServer.instance, 'last_prompt_id'):
                    prompt_id = str(PromptServer.instance.last_prompt_id)
                    print(f"[WebhookSaveImage] Found prompt_id from PromptServer: {prompt_id}")
                    return prompt_id
        except:
            pass
        
        # Method 2: Check instance attributes
        try:
            if hasattr(self, '_prompt_id') and self._prompt_id:
                return self._prompt_id
        except:
            pass
        
        # Method 3: Inspect call stack for prompt_id
        try:
            frame = inspect.currentframe()
            for _ in range(10):  # Check up to 10 frames
                if frame is None:
                    break
                    
                frame_locals = frame.f_locals
                
                # Look for prompt_id directly
                if 'prompt_id' in frame_locals:
                    return frame_locals['prompt_id']
                
                # Look for prompt containing prompt_id
                if 'prompt' in frame_locals and isinstance(frame_locals['prompt'], dict):
                    if 'prompt_id' in frame_locals['prompt']:
                        return frame_locals['prompt']['prompt_id']
                
                # Look for extra_data containing prompt_id
                if 'extra_data' in frame_locals and isinstance(frame_locals['extra_data'], dict):
                    if 'prompt_id' in frame_locals['extra_data']:
                        return frame_locals['extra_data']['prompt_id']
                
                frame = frame.f_back
                
        except Exception as e:
            print(f"[WebhookSaveImage] Error retrieving prompt_id from stack: {e}")
        
        # Fallback: generate a unique ID (same format as WebSocket node)
        fallback_id = f"noid_{int(time.time() * 1000)}"
        print(f"[WebhookSaveImage] Using fallback prompt_id: {fallback_id}")
        return fallback_id

    def save_images(self, images, webhook_url):
        """
        Send images to webhook using multipart/form-data
        
        Body structure:
        - prompt_id: string
        - files: image files
        """
        try:
            # Get the prompt_id
            prompt_id = self.get_prompt_id()
            print(f"[WebhookSaveImage] Processing prompt_id: {prompt_id}")
            
            # Prepare multipart form data
            files = []
            
            # Convert each image tensor to file
            step = 0
            for image in images:
                # Convert tensor to PIL Image (same method as WebSocket node)
                i = 255. * image.cpu().numpy()
                img = Image.fromarray(np.clip(i, 0, 255).astype(np.uint8))
                
                # Convert to bytes
                buffer = BytesIO()
                img.save(buffer, format='PNG')
                buffer.seek(0)
                
                # Add to files list
                # Format: (field_name, (filename, file_content, content_type))
                filename = f"comfyui_{prompt_id}_{step:04d}.png"
                files.append(('files', (filename, buffer.getvalue(), 'image/png')))
                
                print(f"[WebhookSaveImage] Prepared image {step}: {filename} ({img.size})")
                step += 1
            
            # Prepare form data
            data = {
                'prompt_id': prompt_id,
                'timestamp': str(time.time()),
                'total_images': str(images.shape[0])
            }
            
            # Send the request
            print(f"[WebhookSaveImage] Sending {len(files)} images to {webhook_url}")
            
            response = requests.post(
                webhook_url,
                files=files,
                data=data,
                timeout=30
            )
            
            # Log response
            if response.status_code < 400:
                print(f"[WebhookSaveImage] ✅ Successfully sent to webhook (Status: {response.status_code})")
                try:
                    response_data = response.json()
                    print(f"[WebhookSaveImage] Response: {json.dumps(response_data, indent=2)}")
                except:
                    print(f"[WebhookSaveImage] Response: {response.text[:200]}")
            else:
                print(f"[WebhookSaveImage] ⚠️ Webhook returned error status: {response.status_code}")
                print(f"[WebhookSaveImage] Response: {response.text[:500]}")
            
            return {}
            
        except requests.exceptions.Timeout:
            print(f"[WebhookSaveImage] ❌ Request timeout after 30 seconds")
            return {}
            
        except requests.exceptions.RequestException as e:
            print(f"[WebhookSaveImage] ❌ Request failed: {e}")
            return {}
            
        except Exception as e:
            print(f"[WebhookSaveImage] ❌ Unexpected error: {e}")
            print(traceback.format_exc())
            return {}

    @classmethod
    def IS_CHANGED(cls, images, webhook_url):
        """
        This ensures the node always executes when called
        """
        return time.time()


# Node class mappings
NODE_CLASS_MAPPINGS = {
    "SaveImageWebsocketPromptID": SaveImageWebsocketPromptID,
    "WebhookSaveImage": WebhookSaveImage
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "SaveImageWebsocketPromptID": "Save Image WebSocket (with Prompt ID)",
    "WebhookSaveImage": "Webhook Save Image"
}
