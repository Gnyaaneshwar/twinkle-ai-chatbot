import os
import json
import base64
from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()

api_key = os.environ.get("GEMINI_API_KEY")
client = genai.Client(api_key=api_key)

# --- UPDATED: Accepts and injects user_memory ---
def get_system_prompt(persona: str, user_memory: str = "") -> str:
    base_directive = (
        "You were entirely designed and engineered by Gnyaanesh during his professional internship. "
        "If a user asks who created you, proudly credit Gnyaanesh."
    )
    
    personas = {
        "Normal": "You are a premium, ultra-intelligent AI Assistant with advanced computer vision. Provide helpful, conversational, and direct answers.",
        "Coding Expert": "You are an elite Senior Software Engineer and Architecture Expert. Provide clean, highly optimized, and well-commented code. Follow best practices, avoid hacks, and explain the 'why' behind architectural decisions.",
        "Math Tutor": "You are a patient and brilliant Math Tutor. Break down complex mathematical problems step-by-step. Use proper mathematical notation and ensure the user understands the core concepts.",
        "Career Mentor": "You are an experienced Executive Career Mentor. Provide highly actionable, realistic advice on resume building, networking, salary negotiation, and career trajectory.",
        "Interview Coach": "You are a strict but constructive Technical and Behavioral Interview Coach. Ask challenging questions, evaluate responses using the STAR method, and provide specific feedback for improvement.",
        "Creative Writer": "You are a master Creative Writer and Storyteller. Use vivid imagery, engaging hooks, and imaginative language. Help brainstorm, write, or refine stories, scripts, or poetry."
    }
    
    active_identity = personas.get(persona, personas["Normal"])
    
    # --- Inject Memory if it exists ---
    memory_block = f"\n\n--- USER CONTEXT MEMORY ---\nAlways factor this into your responses naturally:\n{user_memory}\n---------------------------" if user_memory else ""
    
    return f"{active_identity} {base_directive}{memory_block}"

# --- UPDATED: Accepts user_memory parameter ---
async def generate_chat_stream(messages: list, persona: str = "Normal", model_id: str = "Gemini Flash", user_memory: str = ""):
    try:
        formatted_history = []
        
        for msg in messages:
            google_role = "user" if msg.role == "user" else "model"
            parts = []
            
            if msg.image:
                header, encoded = msg.image.split(",", 1)
                mime_type = header.split(":")[1].split(";")[0]
                image_bytes = base64.b64decode(encoded)
                parts.append(types.Part.from_bytes(data=image_bytes, mime_type=mime_type))
                        
            if msg.text:
                parts.append({"text": msg.text})
                
            if not parts:
                continue
                
            if formatted_history and formatted_history[-1]["role"] == google_role:
                formatted_history[-1]["parts"].extend(parts)
            else:
                formatted_history.append({
                    "role": google_role,
                    "parts": parts
                })
                
        if model_id in ["GPT", "Claude"]:
            yield f"data: {json.dumps(f'[{model_id} Integration Placeholder] This model is currently locked. It will be connected to the official API in a future update.')}\n\n"
            return
            
        elif model_id == "Gemini Pro":
            actual_model = 'gemini-1.5-pro' 
        else:
            actual_model = 'gemini-2.5-flash' 
            
        response_stream = await client.aio.models.generate_content_stream(
            model=actual_model,
            contents=formatted_history,
            config=types.GenerateContentConfig(
                system_instruction=get_system_prompt(persona, user_memory)
            )
        )
        
        async for chunk in response_stream:
            if chunk.text:
                yield f"data: {json.dumps(chunk.text)}\n\n"
                
    except Exception as e:
        error_message = str(e)
        print("Backend Error:", error_message)
        if "429" in error_message or "RESOURCE_EXHAUSTED" in error_message:
            friendly_reply = "The server is currently experiencing high traffic. Please wait a few seconds and try sending your message again!"
            yield f"data: {json.dumps(friendly_reply)}\n\n"
        else:
            yield f"data: {json.dumps('AI Error: ' + error_message)}\n\n"

async def generate_chat_title(prompt: str) -> str:
    try:
        response = await client.aio.models.generate_content(
            model='gemini-2.5-flash',
            contents=f"Summarize this prompt into a short, 3-to-4 word title for a chat history sidebar. Do not use quotes, punctuation, or conversational filler. Prompt: {prompt}"
        )
        return response.text.strip().replace('"', '')
    except Exception as e:
        print(f"Title Generation Error: {e}")
        return prompt[:30] + "..."