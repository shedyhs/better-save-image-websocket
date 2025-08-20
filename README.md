# 🚀 ComfyUI WebSocket Save with Prompt ID

Custom node for ComfyUI that saves images via WebSocket with the real prompt_id from the execution request.

## 📋 Features

- ✅ **Captures the REAL prompt_id** from ComfyUI execution request
- ✅ **Sends images via WebSocket** without saving to disk
- ✅ **Includes metadata** with each image (prompt_id, timestamp, index, etc.)
- ✅ **Compatible** with ComfyUI's native WebSocket API
- ✅ **No conflicts** with existing SaveImageWebsocket node

## 🔧 Installation

### Method 1: Via ComfyUI Manager (Recommended)

1. Open ComfyUI in your browser
2. Click on **Manager** button (usually in the sidebar)
3. Go to **"Install Custom Nodes"**
4. Click on **"Install via Git URL"** button
5. Enter this URL:
   ```
   https://github.com/shedyhs/better-save-image-websocket
   ```
6. Click **Install**
7. **Restart ComfyUI** when prompted
8. Done! ✅

### Method 2: Manual Installation

1. Navigate to your ComfyUI custom nodes folder:
   ```bash
   cd ComfyUI/custom_nodes/
   ```

2. Clone this repository:
   ```bash
   git clone https://github.com/shedyhs/better-save-image-websocket
   ```

3. Restart ComfyUI

## 📍 Where to Find the Node

After installation, you can find the node in ComfyUI:

1. **Double-click** on the canvas to open the node menu
2. Navigate to: **`image`** → **`output`**
3. Look for: **"Save Image WebSocket (with Prompt ID)"**

Or use the search:
- Double-click and type: `websocket` or `prompt`

## 📨 WebSocket Message Format

When an image is sent through this node, the WebSocket receives a binary message with this structure:

```
[8 BYTES header][PNG image data][JSON metadata]
```

### Message Structure:
- **Bytes 0-7**: Header (image type and format)
- **Bytes 8+**: PNG image data + JSON metadata

### JSON Metadata Example:
```json
{
  "prompt_id": "abc123-def456-789xyz",  // Real prompt_id from the request!
  "node_id": "5",
  "image_index": 0,
  "total_images": 1,
  "filename_prefix": "ComfyUI",
  "timestamp": 1734567890.123,
  "timestamp_str": "20241219_143050"
}
```

## 💻 Client Examples

### Python Example

```python
import websocket
import json
import struct
from PIL import Image
import io

# Connect to ComfyUI WebSocket
ws = websocket.WebSocket()
ws.connect("ws://127.0.0.1:8188/ws?clientId=your-client-id")

while True:
    message = ws.recv()
    
    # Binary message (image)
    if isinstance(message, bytes):
        # Skip 8-byte header
        data = message[8:]
        
        # Find JSON metadata at the end
        json_start = data.rfind(b'{')
        
        if json_start > 0:
            # Separate image and metadata
            image_data = data[:json_start]
            metadata_json = data[json_start:]
            
            # Parse metadata
            metadata = json.loads(metadata_json.decode('utf-8'))
            prompt_id = metadata['prompt_id']
            
            print(f"Received image with prompt_id: {prompt_id}")
            
            # Save image if needed
            img = Image.open(io.BytesIO(image_data))
            img.save(f"{prompt_id}_{metadata['image_index']}.png")
```

### JavaScript/Node.js Example

```javascript
const WebSocket = require('ws');
const fs = require('fs');

// Generate a unique client ID
const clientId = Math.random().toString(36).substring(7);

// Connect to ComfyUI WebSocket
const ws = new WebSocket(`ws://127.0.0.1:8188/ws?clientId=${clientId}`);

ws.on('open', () => {
    console.log('✅ Connected to ComfyUI WebSocket');
    console.log(`📍 Client ID: ${clientId}`);
});

ws.on('message', (data) => {
    // Check if it's a binary message (Buffer in Node.js)
    if (Buffer.isBuffer(data)) {
        // Skip the 8-byte header
        const imageAndMetadata = data.slice(8);
        
        // Find where JSON starts (look for last '{')
        let jsonStart = -1;
        for (let i = imageAndMetadata.length - 1; i >= 0; i--) {
            if (imageAndMetadata[i] === 123) { // 123 is ASCII code for '{'
                jsonStart = i;
                break;
            }
        }
        
        if (jsonStart > 0) {
            // Separate image data and metadata
            const imageData = imageAndMetadata.slice(0, jsonStart);
            const metadataBuffer = imageAndMetadata.slice(jsonStart);
            
            // Parse metadata JSON
            const metadata = JSON.parse(metadataBuffer.toString('utf-8'));
            
            console.log('📨 Image received with metadata:');
            console.log(`   prompt_id: ${metadata.prompt_id}`);
            console.log(`   image_index: ${metadata.image_index}`);
            console.log(`   total_images: ${metadata.total_images}`);
            console.log(`   timestamp: ${metadata.timestamp}`);
            
            // Save image to file
            const filename = `${metadata.prompt_id}_${metadata.image_index}.png`;
            fs.writeFileSync(filename, imageData);
            console.log(`💾 Image saved as: ${filename}`);
        }
    } 
    // Text message (execution status)
    else {
        const message = JSON.parse(data.toString());
        
        if (message.type === 'executing') {
            const nodeId = message.data?.node;
            if (nodeId) {
                console.log(`⚙️  Executing node: ${nodeId}`);
            } else {
                console.log('✅ Execution complete');
            }
        }
    }
});

ws.on('error', (error) => {
    console.error('❌ WebSocket error:', error);
});

ws.on('close', () => {
    console.log('🔌 WebSocket connection closed');
});
```

### Browser JavaScript Example

```javascript
// Browser-based WebSocket client
class ComfyUIWebSocketClient {
    constructor(serverAddress = '127.0.0.1:8188') {
        this.serverAddress = serverAddress;
        this.clientId = Math.random().toString(36).substring(7);
        this.ws = null;
        this.images = [];
    }
    
    connect() {
        return new Promise((resolve, reject) => {
            this.ws = new WebSocket(`ws://${this.serverAddress}/ws?clientId=${this.clientId}`);
            
            this.ws.onopen = () => {
                console.log('✅ Connected to ComfyUI');
                console.log(`📍 Client ID: ${this.clientId}`);
                resolve();
            };
            
            this.ws.onmessage = async (event) => {
                // Binary message (Blob in browser)
                if (event.data instanceof Blob) {
                    const arrayBuffer = await event.data.arrayBuffer();
                    const bytes = new Uint8Array(arrayBuffer);
                    
                    // Skip 8-byte header
                    const dataWithoutHeader = bytes.slice(8);
                    
                    // Find JSON metadata (last '{' character)
                    let jsonStart = -1;
                    for (let i = dataWithoutHeader.length - 1; i >= 0; i--) {
                        if (dataWithoutHeader[i] === 123) { // '{'
                            jsonStart = i;
                            break;
                        }
                    }
                    
                    if (jsonStart > 0) {
                        // Extract image and metadata
                        const imageBytes = dataWithoutHeader.slice(0, jsonStart);
                        const metadataBytes = dataWithoutHeader.slice(jsonStart);
                        
                        // Parse metadata
                        const metadataText = new TextDecoder().decode(metadataBytes);
                        const metadata = JSON.parse(metadataText);
                        
                        console.log('📨 Image received:', metadata);
                        
                        // Create blob URL for image
                        const imageBlob = new Blob([imageBytes], { type: 'image/png' });
                        const imageUrl = URL.createObjectURL(imageBlob);
                        
                        // Store image with metadata
                        this.images.push({
                            url: imageUrl,
                            metadata: metadata,
                            blob: imageBlob
                        });
                        
                        // Trigger custom event
                        this.onImageReceived(imageUrl, metadata);
                    }
                }
                // Text message
                else if (typeof event.data === 'string') {
                    const message = JSON.parse(event.data);
                    this.onStatusMessage(message);
                }
            };
            
            this.ws.onerror = (error) => {
                console.error('❌ WebSocket error:', error);
                reject(error);
            };
        });
    }
    
    // Override these methods to handle events
    onImageReceived(imageUrl, metadata) {
        // Display image in DOM
        const img = document.createElement('img');
        img.src = imageUrl;
        img.title = `Prompt ID: ${metadata.prompt_id}`;
        document.body.appendChild(img);
    }
    
    onStatusMessage(message) {
        if (message.type === 'executing') {
            console.log('Status:', message);
        }
    }
    
    // Download image
    downloadImage(index) {
        if (this.images[index]) {
            const { blob, metadata } = this.images[index];
            const a = document.createElement('a');
            a.href = URL.createObjectURL(blob);
            a.download = `${metadata.prompt_id}_${metadata.image_index}.png`;
            a.click();
        }
    }
    
    disconnect() {
        if (this.ws) {
            this.ws.close();
        }
    }
}

// Usage
const client = new ComfyUIWebSocketClient();
client.connect().then(() => {
    console.log('Ready to receive images!');
});
```

## 🔄 Workflow Integration

### In your ComfyUI workflow:

1. Add the node: **"Save Image WebSocket (with Prompt ID)"**
2. Connect your image output to the node's input
3. Optional: Set a custom `filename_prefix`
4. Run the workflow

### When sending via API:

```python
import requests
import json

# Your workflow with the WebSocketSavePromptID node
workflow = {
    "5": {
        "inputs": {"images": ["4", 0]},
        "class_type": "WebSocketSavePromptID"
    }
    # ... rest of your workflow
}

# Send to ComfyUI
response = requests.post(
    "http://127.0.0.1:8188/prompt",
    json={"prompt": workflow}
)

# The prompt_id returned here
result = response.json()
prompt_id = result['prompt_id']

# Will be the same prompt_id you receive in the WebSocket!
```

## 📊 Node Input/Output

### Inputs:
- **images** (required): The images to send via WebSocket
- **filename_prefix** (optional): Prefix for identification (default: "ComfyUI")

### Output:
- Sends images via WebSocket with metadata
- No file saved to disk
- Returns empty dict `{}`

## 🐛 Troubleshooting

### Node doesn't appear after installation:
1. Make sure to **restart ComfyUI** after installation
2. Clear browser cache: `Ctrl+Shift+F5` (Windows/Linux) or `Cmd+Shift+R` (Mac)
3. Check the console (F12) for any error messages

### Can't find the real prompt_id:
- The node tries multiple methods to capture the prompt_id
- If it can't find it, it will use a timestamp-based fallback: `noid_[timestamp]`
- Check the ComfyUI console for debug messages

### WebSocket not receiving messages:
1. Ensure your client is connected before running the workflow
2. Check that you're listening on the correct client_id
3. Verify the WebSocket URL matches your ComfyUI server

## 📝 Technical Details

The node attempts to capture the real prompt_id through multiple methods:
1. From the execution context
2. From the PromptServer instance
3. By inspecting the call stack
4. From thread-local storage
5. From global context

This ensures maximum compatibility across different ComfyUI setups and execution methods.

## 🤝 Contributing

Feel free to open issues or submit pull requests if you find bugs or have suggestions for improvements.

## 📄 License

This project is open source and available under the MIT License.

## 👤 Author

Created by [shedyhs](https://github.com/shedyhs)

## 🔗 Links

- **Repository**: https://github.com/shedyhs/better-save-image-websocket
- **ComfyUI**: https://github.com/comfyanonymous/ComfyUI
- **Issues**: https://github.com/shedyhs/better-save-image-websocket/issues
