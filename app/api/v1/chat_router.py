from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Depends
from pydantic import BaseModel
from typing import List, Optional
import json
import uuid
import requests
import os
import google.generativeai as genai
import base64
from sqlalchemy.orm import Session

# Database imports
from app.config.database import get_db, SessionLocal
from app.models import User, Chat, ChatMessage, UserMemory, Workflow
from app.services.ai_service import generate_chat_stream, generate_chat_title

router = APIRouter()

# --- SCHEMAS ---
class TitleRequest(BaseModel):
    prompt: str

class RenameRequest(BaseModel):
    title: str

class FolderRequest(BaseModel):
    folder_name: Optional[str] = None

class MemoryRequest(BaseModel):
    profession: str = ""
    skills: str = ""
    preferences: str = ""

# --- WEB SOCKET: Real-time AI Streaming & DB Saving ---
@router.websocket("/api/ws/chat")
async def websocket_chat(websocket: WebSocket):
    await websocket.accept()
    print("  WebSocket client connected")
    
    try:
        while True:
            raw_data = await websocket.receive_text()
            data = json.loads(raw_data)
            
            action = data.get("action")
            
            # --- SCENARIO 1: SAVING CHAT VIA WEBSOCKET ---
            if action == "save_chat":
                db = SessionLocal()
                try:
                    user_name = data.get("user_name")
                    chat_id = data.get("chat_id")
                    title = data.get("title")
                    messages = data.get("messages", [])
                    
                    user = db.query(User).filter(User.name == user_name).first()
                    if user:
                        existing_chat = db.query(Chat).filter(Chat.id == chat_id).first()
                        
                        if existing_chat:
                            existing_chat.title = title
                            db.query(ChatMessage).filter(ChatMessage.chat_id == chat_id).delete()
                        else:
                            existing_chat = Chat(id=chat_id, title=title, user_id=user.id)
                            db.add(existing_chat)
                        
                        for msg in messages:
                            new_msg = ChatMessage(
                                chat_id=chat_id,
                                role=msg.get("role", "user"),
                                text=msg.get("text", ""),
                                image=msg.get("image")
                            )
                            db.add(new_msg)
                            
                        db.commit()
                except Exception as db_err:
                    print(f"DB Save Error: {db_err}")
                finally:
                    db.close()
                    
            # --- SCENARIO 2: AI STREAMING VIA WEBSOCKET ---
            elif action == "stream_chat":
                persona = data.get("persona", "Normal")
                model_id = data.get("model", "Gemini Flash")
                user_name = data.get("user_name")
                
                # Fetch Memory Dynamically
                user_memory_text = ""
                if user_name:
                    db = SessionLocal()
                    try:
                        user = db.query(User).filter(User.name == user_name).first()
                        if user and user.memory:
                            mem = user.memory
                            if mem.profession or mem.skills or mem.preferences:
                                user_memory_text = f"User's Name: {user.name}\nProfession: {mem.profession}\nSkills: {mem.skills}\nPreferences: {mem.preferences}"
                    except Exception as mem_err:
                        print(f"Memory Fetch Error: {mem_err}")
                    finally:
                        db.close()
                
                class MessageObj:
                    def __init__(self, role, text, image):
                        self.role = role
                        self.text = text
                        self.image = image
                        
                messages = []
                for msg in data.get("messages", []):
                    messages.append(MessageObj(
                        role=msg.get("role", "user"),
                        text=msg.get("text", ""),
                        image=msg.get("image", None)
                    ))
                    
                async for chunk in generate_chat_stream(messages, persona, model_id, user_memory_text):
                    await websocket.send_text(chunk)
                    
                await websocket.send_text("[DONE]")
                
    except WebSocketDisconnect:
        print("  WebSocket client disconnected")
    except Exception as e:
        print(f"  WebSocket Error: {e}")
        try:
            await websocket.send_text(f"[ERROR] {str(e)}")
        except:
            pass

# --- REST ENDPOINTS ---
@router.post("/api/title")
async def generate_title(request: TitleRequest):
    title = await generate_chat_title(request.prompt)
    return {"title": title}

@router.get("/api/chats/{user_name}")
def get_chats(user_name: str, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.name == user_name).first()
    if not user:
        return []
        
    chats = db.query(Chat).filter(Chat.user_id == user.id).order_by(Chat.updated_at.desc()).all()
    
    formatted_chats = []
    for c in chats:
        formatted_msgs = [{"role": m.role, "text": m.text, "image": m.image} for m in c.messages]
        
        formatted_chats.append({
            "id": c.id,
            "title": c.title,
            "isPinned": c.is_pinned,
            "folderName": c.folder_name,
            "messages": formatted_msgs,
            "updatedAt": c.updated_at.timestamp() * 1000 if c.updated_at else 0
        })
        
    return formatted_chats

@router.delete("/api/chats/{user_name}/delete/{chat_id}")
def delete_chat(user_name: str, chat_id: str, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.name == user_name).first()
    if not user:
        return {"error": "User not found"}
        
    chat = db.query(Chat).filter(Chat.id == chat_id, Chat.user_id == user.id).first()
    if chat:
        db.delete(chat) 
        db.commit()
        return {"success": True}
    return {"error": "Chat not found"}

@router.put("/api/chats/{user_name}/rename/{chat_id}")
def rename_chat(user_name: str, chat_id: str, request: RenameRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.name == user_name).first()
    if not user:
        return {"error": "User not found"}
        
    chat = db.query(Chat).filter(Chat.id == chat_id, Chat.user_id == user.id).first()
    if chat:
        chat.title = request.title
        db.commit()
        return {"success": True, "title": chat.title}
        
    return {"error": "Chat not found"}

@router.put("/api/chats/{user_name}/pin/{chat_id}")
def toggle_pin_chat(user_name: str, chat_id: str, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.name == user_name).first()
    if not user:
        return {"error": "User not found"}
        
    chat = db.query(Chat).filter(Chat.id == chat_id, Chat.user_id == user.id).first()
    if chat:
        chat.is_pinned = not chat.is_pinned
        db.commit()
        return {"success": True, "isPinned": chat.is_pinned}
        
    return {"error": "Chat not found"}

@router.put("/api/chats/{user_name}/folder/{chat_id}")
def move_to_folder(user_name: str, chat_id: str, request: FolderRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.name == user_name).first()
    if not user:
        return {"error": "User not found"}
        
    chat = db.query(Chat).filter(Chat.id == chat_id, Chat.user_id == user.id).first()
    if chat:
        chat.folder_name = request.folder_name
        db.commit()
        return {"success": True, "folderName": chat.folder_name}
        
    return {"error": "Chat not found"}

# --- MEMORY ENDPOINTS ---
@router.get("/api/memory/{user_name}")
def get_memory(user_name: str, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.name == user_name).first()
    if not user: return {"error": "User not found"}
    
    if user.memory:
        return {
            "profession": user.memory.profession, 
            "skills": user.memory.skills, 
            "preferences": user.memory.preferences
        }
    return {"profession": "", "skills": "", "preferences": ""}

@router.put("/api/memory/{user_name}")
def update_memory(user_name: str, request: MemoryRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.name == user_name).first()
    if not user: return {"error": "User not found"}
    
    if user.memory:
        user.memory.profession = request.profession
        user.memory.skills = request.skills
        user.memory.preferences = request.preferences
    else:
        new_memory = UserMemory(
            user_id=user.id, 
            profession=request.profession, 
            skills=request.skills, 
            preferences=request.preferences
        )
        db.add(new_memory)
        
    db.commit()
    return {"success": True}

# --- SHARE CHAT ENDPOINTS ---
@router.put("/api/chats/{user_name}/share/{chat_id}")
def share_chat(user_name: str, chat_id: str, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.name == user_name).first()
    if not user:
        return {"error": "User not found"}
        
    chat = db.query(Chat).filter(Chat.id == chat_id, Chat.user_id == user.id).first()
    if not chat:
        return {"error": "Chat not found"}
        
    if not chat.share_id:
        chat.share_id = str(uuid.uuid4())
        db.commit()
        
    return {"success": True, "share_id": chat.share_id}

@router.get("/api/shared/chats/{share_id}")
def get_shared_chat(share_id: str, db: Session = Depends(get_db)):
    chat = db.query(Chat).filter(Chat.share_id == share_id).first()
    if not chat:
        return {"error": "Shared chat not found"}
        
    formatted_msgs = [{"role": m.role, "text": m.text, "image": m.image} for m in chat.messages]
    
    return {
        "title": chat.title,
        "owner": chat.owner.name,
        "messages": formatted_msgs,
        "updatedAt": chat.updated_at.timestamp() * 1000 if chat.updated_at else 0
    }
    # --- NEW: SETTINGS PURGE ENDPOINTS ---
@router.delete("/api/settings/{user_name}/clear-history")
def clear_user_history(user_name: str, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.name == user_name).first()
    if not user:
        return {"error": "User not found"}
    
    # Safely deletes all chats linked to this user
    db.query(Chat).filter(Chat.user_id == user.id).delete()
    db.commit()
    return {"success": True, "message": "All chat history wiped successfully."}

@router.delete("/api/settings/{user_name}/delete-account")
def delete_user_account(user_name: str, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.name == user_name).first()
    if not user:
        return {"error": "User not found"}
        
    # ON DELETE CASCADE handles user_memories, chats, and chat_messages automatically
    db.delete(user)
    db.commit()
    return {"success": True, "message": "Account destroyed successfully."}

class WorkflowSaveRequest(BaseModel):
    id: str
    name: str
    nodes: list
    edges: list

@router.get("/api/workflows/{user_name}")
def get_workflows(user_name: str, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.name == user_name).first()
    if not user: return {"error": "User not found"}
    flows = db.query(Workflow).filter(Workflow.user_id == user.id).order_by(Workflow.updated_at.desc()).all()
    return [{"id": f.id, "name": f.name, "nodes": f.nodes, "edges": f.edges} for f in flows]

@router.post("/api/workflows/{user_name}")
def save_workflow(user_name: str, req: WorkflowSaveRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.name == user_name).first()
    if not user: return {"error": "User not found"}
    
    flow = db.query(Workflow).filter(Workflow.id == req.id, Workflow.user_id == user.id).first()
    if flow:
        flow.name = req.name
        flow.nodes = req.nodes
        flow.edges = req.edges
    else:
        new_flow = Workflow(id=req.id, user_id=user.id, name=req.name, nodes=req.nodes, edges=req.edges)
        db.add(new_flow)
    db.commit()
    return {"success": True}

@router.delete("/api/workflows/{user_name}/{flow_id}")
def delete_workflow(user_name: str, flow_id: str, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.name == user_name).first()
    if not user: return {"error": "User not found"}
    db.query(Workflow).filter(Workflow.id == flow_id, Workflow.user_id == user.id).delete()
    db.commit()
    return {"success": True}

# --- TWINKLE FLOWS EXECUTION ENGINE ---
@router.post("/api/workflows/{user_name}/execute")
def execute_workflow(user_name: str, req: dict, db: Session = Depends(get_db)):
    nodes_dict = {n['id']: n for n in req.get('nodes', [])}
    edges = req.get('edges', [])
    keys = req.get('keys', {})
    
    # Map out the connections (Source ID -> Target ID)
    next_node_map = {e['source']: e['target'] for e in edges}
    
    # Locate the starting point
    current_node_id = next((n_id for n_id, n in nodes_dict.items() if n['data']['type'] == 'Start'), None)
    if not current_node_id:
        return {"error": "Missing 'Start' node. Please connect a Start node to begin."}
        
    execution_logs = []
    current_payload = "" 
    
    # Authenticate Gemini
    api_key = keys.get('gemini') or os.getenv("GEMINI_API_KEY")
    if api_key:
        genai.configure(api_key=api_key)
        
    # Traverse the Graph
    while current_node_id:
        node = nodes_dict.get(current_node_id)
        if not node: break
        
        node_type = node['data']['type']
        node_data = node['data']
        
        try:
            if node_type == 'Start':
                execution_logs.append({"node_id": current_node_id, "status": "success", "output": "Pipeline Initialized."})
                
            elif node_type == 'AI Prompt':
                prompt = node_data.get('prompt', '')
                final_prompt = f"{prompt}\n\nContext Data: {current_payload}" if current_payload else prompt
                
                model = genai.GenerativeModel('gemini-1.5-flash')
                response = model.generate_content(final_prompt)
                current_payload = response.text
                execution_logs.append({"node_id": current_node_id, "status": "success", "output": current_payload})
                
            elif node_type == 'Web Search':
                query = node_data.get('query', '')
                final_query = f"{query} {current_payload}".strip()
                tavily_key = keys.get('tavily', '')
                
                if not tavily_key:
                    execution_logs.append({"node_id": current_node_id, "status": "error", "output": "Missing Tavily API Key."})
                    break
                    
                resp = requests.post("https://api.tavily.com/search", json={"api_key": tavily_key, "query": final_query})
                if resp.status_code == 200:
                    results = resp.json().get('results', [])
                    current_payload = "\n".join([f"- {r['title']}: {r['content']}" for r in results])
                    execution_logs.append({"node_id": current_node_id, "status": "success", "output": current_payload})
                else:
                    execution_logs.append({"node_id": current_node_id, "status": "error", "output": f"Search API Error: {resp.text}"})
                    break
                    
            elif node_type == 'Image Gen':
                hf_key = keys.get('huggingface', '')
                if not hf_key:
                    execution_logs.append({"node_id": current_node_id, "status": "error", "output": "Missing HuggingFace API Key."})
                    break
                    
                img_prompt = node_data.get('imagePrompt', '')
                final_prompt = f"{img_prompt} {current_payload}".strip()
                
                headers = {"Authorization": f"Bearer {hf_key}"}
                API_URL = "https://api-inference.huggingface.co/models/stabilityai/stable-diffusion-xl-base-1.0"
                
                resp = requests.post(API_URL, headers=headers, json={"inputs": final_prompt})
                if resp.status_code == 200:
                    # Convert image bytes to Base64 so React can render it directly inside the node
                    encoded_img = base64.b64encode(resp.content).decode('utf-8')
                    current_payload = f"data:image/jpeg;base64,{encoded_img}"
                    execution_logs.append({"node_id": current_node_id, "status": "success", "output": current_payload})
                else:
                    execution_logs.append({"node_id": current_node_id, "status": "error", "output": f"Model Loading/Error: {resp.text}"})
                    break
                    
            elif node_type == 'Output':
                execution_logs.append({"node_id": current_node_id, "status": "success", "output": current_payload})
                break
                
        except Exception as e:
            execution_logs.append({"node_id": current_node_id, "status": "error", "output": str(e)})
            break
            
        current_node_id = next_node_map.get(current_node_id)
        
    return {"success": True, "logs": execution_logs, "final_output": current_payload}