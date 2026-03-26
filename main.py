from fastapi import FastAPI, Request, HTTPException
import httpx
import os
from brain import AgentBrain
from supabase import create_client, Client

app = FastAPI()

# Config
SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")
EVOLUTION_URL = os.getenv("EVOLUTION_URL")
EVOLUTION_API_KEY = os.getenv("EVOLUTION_API_KEY")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)
brain = AgentBrain(api_key=GEMINI_API_KEY)

@app.post("/webhook/evolution")
async def handle_webhook(request: Request):
    data = await request.json()
    
    if data.get("event") != "messages.upsert":
        return {"status": "ignored"}

    msg_data = data.get("data", {})
    message = msg_data.get("message", {})
    remote_jid = msg_data.get("key", {}).get("remoteJid")
    from_me = msg_data.get("key", {}).get("fromMe", False)
    instance = data.get("instance")

    if from_me or not remote_jid:
        return {"status": "ignored_self_or_empty"}

    text = message.get("conversation") or message.get("extendedTextMessage", {}).get("text", "")
    
    if not text:
        return {"status": "no_text"}

    # 1. Buscar el Agente en Supabase según la instancia de Evolution
    # Primero buscamos la relación en la tabla 'instances'
    instance_query = supabase.table("instances").select("agent_id").eq("evolution_instance_name", instance).single().execute()
    
    if not instance_query.data:
        # Fallback para Vora MVP: Si no hay instancia registrada, buscamos el primer agente activo
        agent_query = supabase.table("agents").select("*").eq("status", "active").limit(1).execute()
        agent = agent_query.data[0] if agent_query.data else None
    else:
        # Buscamos el agente específico vinculado a esa instancia
        agent_id = instance_query.data["agent_id"]
        agent_query = supabase.table("agents").select("*").eq("id", agent_id).single().execute()
        agent = agent_query.data
    
    if not agent:
        return {"status": "agent_not_found"}

    # 2. Obtener historial (Simulado por ahora para Vora MVP)
    history = [] # TODO: Implementar AgentMemory con Supabase en Fase B

    # 3. Generar respuesta con Gemini
    response_text = brain.generate_response(agent["system_prompt"], text, history)

    # 4. Enviar a Evolution API
    async with httpx.AsyncClient() as client:
        await client.post(
            f"{EVOLUTION_URL}/message/sendText/{instance}",
            json={
                "number": remote_jid,
                "options": {"delay": 1200, "presence": "composing", "linkPreview": False},
                "textMessage": {"text": response_text}
            },
            headers={"apikey": EVOLUTION_API_KEY}
        )

    # 5. Loggear en Supabase
    supabase.table("operation_logs").insert({
        "agent_id": agent["id"],
        "event_type": "message_responded",
        "payload": {"to": remote_jid, "text": text, "response": response_text}
    }).execute()

    return {"status": "success"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
