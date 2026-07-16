import os
from dotenv import load_dotenv
from google import genai

# Load your API key
load_dotenv()
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

print("Connecting to Google to fetch your specific models...")
print("-" * 40)

try:
    # Ask Google for the list of models your key can see
    models = client.models.list()
    for m in models:
        # Print the exact name of the models you have access to
        print(m.name)
except Exception as e:
    print("Failed to fetch models:", e)