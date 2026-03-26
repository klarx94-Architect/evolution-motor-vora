import os
import google.generativeai as genai
from typing import List, Dict

class AgentBrain:
    def __init__(self, api_key: str, model_name: str = "gemini-1.5-pro"):
        genai.configure(api_key=api_key)
        self.model = genai.GenerativeModel(model_name)

    def generate_response(self, system_prompt: str, message: str, history: List[Dict] = []) -> str:
        chat = self.model.start_chat(history=[
            {"role": "user", "parts": [system_prompt]},
            {"role": "model", "parts": ["Entendido. Estoy listo."]}
        ] + history)

        response = chat.send_message(message)
        return response.text
