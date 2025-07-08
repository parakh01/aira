# Client Information Usage Examples - ✅ COMPLETE

## STATUS: IMPLEMENTATION COMPLETE - READY FOR PRODUCTION

## How Client Information Gets Used in the WebSocket Server

The WebSocket server now tracks and uses client-specific information in several key places:

### 1. **Client Information Storage**

```python
# Three main dictionaries store client-specific data:
self.client_sessions: Dict[WebSocketServerProtocol, Dict[str, Any]] = {}      # Session configurations
self.client_preferences: Dict[WebSocketServerProtocol, Dict[str, Any]] = {}   # Parsed preferences  
self.client_metadata: Dict[WebSocketServerProtocol, Dict[str, Any]] = {}      # Connection metadata
```

### 2. **Client Information Parsing Points**

#### A. **Connection Time** (in `handle_client`)
```python
self.client_metadata[websocket] = {
    "connection_time": datetime.now().isoformat(),
    "remote_address": str(websocket.remote_address),
    "session_id": self.generate_event_id(),
    "user_agent": websocket.request_headers.get("User-Agent", "unknown"),
    "origin": websocket.request_headers.get("Origin", "unknown")
}
```

#### B. **Session Updates** (in `handle_session_update`)
```python
# When client sends session.update event
session_data = event.get("session", {})
self.client_sessions[websocket].update(session_data)
self._parse_client_preferences(websocket, session_data)
```

#### C. **Custom Client Data** (in `_parse_client_preferences`)
```python
preferences.update({
    "model": session_data.get("model", "gpt-4o-realtime-preview"),
    "voice": session_data.get("voice", "alloy"),
    "instructions": session_data.get("instructions", "You are a helpful assistant."),
    "temperature": session_data.get("temperature", 0.8),
    "custom": session_data.get("custom", {})  # Your custom fields!
})
```

### 3. **Where Client Information Gets Used**

#### A. **Audio Processing** (in `process_audio_and_respond`)
```python
# Get client-specific information
client_prefs = self.get_client_preferences(websocket)
client_metadata = self.get_client_metadata(websocket)

# Use in your processing pipeline:
# 1. ASR with client's audio format
audio_format = client_prefs.get('input_audio_format', 'pcm16')

# 2. LLM with client's model and settings  
model = client_prefs.get('model', 'gpt-4o-realtime-preview')
temperature = client_prefs.get('temperature', 0.8)
instructions = client_prefs.get('instructions', 'You are a helpful assistant.')

# 3. TTS with client's voice preference
voice = client_prefs.get('voice', 'alloy')
output_format = client_prefs.get('output_audio_format', 'pcm16')
```

#### B. **Streaming Processing** (in `handle_audio_buffer_append`)
```python
# Pass client preferences to streaming processor
self.streaming_processors[websocket] = StreamingAudioProcessor(
    websocket, self, 
    enable_partial_responses=enable_partial_responses,
    config=streaming_config,
    client_preferences=client_prefs  # Client-specific config!
)
```

## 4. **How to Parse Custom Client Information**

### Client-Side (sending custom data):
```javascript
// In your client, send session.update with custom fields
client.updateSession({
    model: "gpt-4o-realtime-preview",
    voice: "nova",
    temperature: 0.9,
    instructions: "You are a Spanish language tutor.",
    custom: {
        user_id: "user_123",
        language: "spanish", 
        skill_level: "intermediate",
        preferred_topics: ["travel", "food", "culture"],
        session_type: "conversation_practice"
    }
});
```

### Server-Side (parsing custom data):
```python
def _parse_client_preferences(self, websocket: WebSocketServerProtocol, session_data: Dict[str, Any]):
    # ... existing code ...
    
    # Parse your custom fields
    custom_fields = session_data.get("custom", {})
    if custom_fields:
        preferences["custom"] = custom_fields
        
        # Extract specific custom information
        user_id = custom_fields.get("user_id")
        language = custom_fields.get("language", "english")
        skill_level = custom_fields.get("skill_level", "beginner") 
        topics = custom_fields.get("preferred_topics", [])
        session_type = custom_fields.get("session_type", "general")
        
        # Store for later use
        preferences.update({
            "user_id": user_id,
            "language": language,
            "skill_level": skill_level,
            "preferred_topics": topics,
            "session_type": session_type
        })
        
        logger.info(f"Client {websocket.remote_address} - User: {user_id}, Language: {language}, Level: {skill_level}")

# Use in your processing
async def process_audio_and_respond(self, websocket: WebSocketServerProtocol, item_id: str):
    client_prefs = self.get_client_preferences(websocket)
    
    # Use custom client information
    user_id = client_prefs.get("user_id", "anonymous")
    language = client_prefs.get("language", "english")
    skill_level = client_prefs.get("skill_level", "beginner")
    topics = client_prefs.get("preferred_topics", [])
    
    # Customize processing based on client info
    if language == "spanish":
        # Use Spanish ASR model
        asr_model = "whisper-spanish"
        
        # Customize LLM instructions
        instructions = f"You are a Spanish tutor for {skill_level} level students. Focus on topics: {', '.join(topics)}"
        
        # Use Spanish TTS voice
        voice = "spanish_voice"
    
    # Process with client-specific settings
    # text = your_asr_function(audio_bytes, model=asr_model, language=language)
    # response = your_llm_function(text, instructions=instructions, user_context={"id": user_id, "level": skill_level})
    # audio = your_tts_function(response, voice=voice, language=language)
```

## 5. **Access Methods Available**

```python
# Get client preferences (parsed from session.update)
client_prefs = self.get_client_preferences(websocket)

# Get client metadata (connection info)
client_metadata = self.get_client_metadata(websocket)

# Get raw session data
client_session = self.get_client_session(websocket)

# Example usage:
user_agent = client_metadata.get("user_agent", "unknown")
connection_time = client_metadata.get("connection_time")
preferred_voice = client_prefs.get("voice", "alloy")
custom_user_id = client_prefs.get("user_id")
```

## 6. **Real-World Usage Examples**

### A. **User Authentication & Personalization**
```python
# Store user credentials/tokens in custom fields
custom_data = {
    "auth_token": "abc123",
    "user_profile": {
        "name": "John Doe",
        "subscription": "premium",
        "preferences": {
            "response_speed": "fast",
            "formality": "casual"
        }
    }
}

# Use in processing
if client_prefs.get("user_profile", {}).get("subscription") == "premium":
    # Use premium features
    model = "gpt-4o-premium"
    max_tokens = 4000
else:
    # Use standard features  
    model = "gpt-4o-mini"
    max_tokens = 1000
```

### B. **Multi-Language Support**
```python
# Client sends language preference
custom_data = {
    "language": "french",
    "region": "canada",
    "accent": "quebec"
}

# Server adapts processing
language = client_prefs.get("language", "english")
region = client_prefs.get("region", "us")

# Use appropriate models
asr_model = f"whisper-{language}-{region}"
tts_voice = f"{language}_{region}_voice"
```

### C. **Context-Aware Processing**
```python
# Client sends context information
custom_data = {
    "conversation_context": "medical_consultation",
    "user_role": "patient", 
    "specialist": "cardiology",
    "urgency": "routine"
}

# Server customizes behavior
context = client_prefs.get("conversation_context", "general")
if context == "medical_consultation":
    instructions = "You are a medical AI assistant. Be precise, empathetic, and recommend consulting healthcare professionals."
    temperature = 0.3  # Lower temperature for medical accuracy
```

This system gives you complete flexibility to parse and use any client-specific information you need!
