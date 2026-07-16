from flask import Flask, request, jsonify, Response, stream_with_context
from flask_cors import CORS
import os
import base64
import json
from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()
app = Flask(__name__)
CORS(app)

client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

@app.route("/", methods=["GET"])
def home():
    return "Python Engine Running!"

@app.route("/api/chat", methods=["POST"])
def chat():
    try:
        data = request.get_json()
        messages = data.get("messages")
        
        if not messages:
            return jsonify({"error": "No messages provided"}), 400
            
        formatted_history = []
        for msg in messages:
            google_role = "user" if msg["role"] == "user" else "model"
            parts = []
            
            # Handle images exactly like before
            if msg.get("image"):
                header, encoded = msg["image"].split(",", 1)
                mime_type = header.split(":")[1].split(";")[0]
                image_bytes = base64.b64decode(encoded)
                parts.append(types.Part.from_bytes(data=image_bytes, mime_type=mime_type))
                
            if msg.get("text"):
                parts.append({"text": msg["text"]})
                
            formatted_history.append({
                "role": google_role,
                "parts": parts
            })
            
        system_prompt = (
            "You are a premium, ultra-intelligent AI Assistant with advanced computer vision. "
            "You were entirely designed and engineered by Gnyaanesh during his professional internship. "
            "If a user asks who created you, proudly credit Gnyaanesh."
        )
        
        # THE STREAMING ENGINE
        def generate():
            try:
                response_stream = client.models.generate_content_stream(
                    model='gemini-2.5-flash',
                    contents=formatted_history,
                    config=types.GenerateContentConfig(
                        system_instruction=system_prompt
                    )
                )
                
                # Loop through the chunks of words as Gemini generates them
                for chunk in response_stream:
                    if chunk.text:
                        yield f"data: {json.dumps(chunk.text)}\n\n"
            
            # INNER EXCEPT: Gracefully handling API limits!
            except Exception as e:
                error_message = str(e)
                if "429" in error_message or "RESOURCE_EXHAUSTED" in error_message:
                    friendly_reply = "The server is currently experiencing high traffic. Please wait a few seconds and try sending your message again!"
                    yield f"data: {json.dumps(friendly_reply)}\n\n"
                else:
                    yield f"data: {json.dumps('AI Error: ' + error_message)}\n\n"

        # Return the open stream to React
        return Response(stream_with_context(generate()), mimetype='text/event-stream')
        
    # OUTER EXCEPT: Handling standard server crashes safely
    except Exception as e:
        print("Server Setup Error:", e)
        return jsonify({"error": "Server error processing request"}), 500

if __name__ == "__main__":
    app.run(port=8000, debug=True)