import os
import json
from fastapi import FastAPI, Request
from dotenv import load_dotenv
import google.generativeai as genai
from pydantic import BaseModel, Field

# Load environment variables
load_dotenv()

# Configure Gemini
genai.configure(api_key=os.getenv("GEMINI_API_KEY"))

app = FastAPI()

class LeadData(BaseModel):
    is_lead: bool = Field(description="True if the message contains a lead (someone showing interest or asking for services), False otherwise.")
    name: str = Field(description="The name of the lead, if found. Leave empty if unknown.")
    email: str = Field(description="The email of the lead, if found. Leave empty if unknown.")
    phone: str = Field(description="The phone number of the lead, if found. Leave empty if unknown.")
    intent: str = Field(description="A short summary of what the lead is looking for.")

@app.post("/webhook/whatsapp")
async def whatsapp_webhook(request: Request):
    payload = await request.json()
    
    # Minimal extraction logic for Evolution API v2 messages.upsert
    if payload.get("event") == "messages.upsert":
        data = payload.get("data", {})
        message_info = data.get("message", {})
        key = data.get("key", {})
        remote_jid = key.get("remoteJid", "")
        
        target_group = os.getenv("TARGET_GROUP_JID")
        
        # If target group is set, only process messages from that group
        if target_group and target_group != "" and remote_jid != target_group:
            print(f"⏭️ Ignored: Message from wrong group (Received JID: {remote_jid}, Target: {target_group})")
            return {"status": "ignored", "reason": "not target group"}
            
        # Extract text (WhatsApp has different structures for simple and extended text)
        text = ""
        if "conversation" in message_info:
            text = message_info["conversation"]
        elif "extendedTextMessage" in message_info:
            text = message_info["extendedTextMessage"].get("text", "")
            
        if not text:
            return {"status": "ignored", "reason": "no text"}
            
        sender_name = data.get("pushName", "Unknown")
        
        print(f"\n📩 New Message in Target Group from {sender_name}: '{text}'")
        print("🤖 Analyzing with Gemini...")
        
        # Analyze with Gemini
        model = genai.GenerativeModel('gemini-2.5-flash')
        prompt = f"""
        Analyze the following WhatsApp message from {sender_name}.
        Determine if this person is a lead (showing interest in services/products).
        If yes, extract their details. If some details are missing, leave them empty.
        
        Message:
        "{text}"
        """
        
        try:
            response = model.generate_content(
                prompt,
                generation_config=genai.GenerationConfig(
                    response_mime_type="application/json",
                    response_schema=LeadData
                )
            )
            
            lead_data = json.loads(response.text)
            
            if lead_data.get("is_lead"):
                print("✅ LEAD IDENTIFIED! Details:")
                print(json.dumps(lead_data, indent=2))
                
                # Append to leads.jsonl
                with open("leads.jsonl", "a") as f:
                    f.write(json.dumps(lead_data) + "\n")
                    
                # Push to HubSpot
                hubspot_token = os.getenv("HUBSPOT_ACCESS_TOKEN")
                hubspot_response = None
                if hubspot_token:
                    import requests
                    hubspot_url = "https://api.hubapi.com/crm/v3/objects/contacts"
                    headers = {
                        "Authorization": f"Bearer {hubspot_token}",
                        "Content-Type": "application/json"
                    }
                    properties = {}
                    if lead_data.get("email"):
                        properties["email"] = lead_data.get("email")
                    if lead_data.get("name"):
                        properties["firstname"] = lead_data.get("name")
                    if lead_data.get("phone"):
                        properties["phone"] = lead_data.get("phone")
                    if lead_data.get("intent"):
                        properties["message"] = lead_data.get("intent")
                    
                    if properties:
                        hs_payload = {"properties": properties}
                        try:
                            hs_req = requests.post(hubspot_url, headers=headers, json=hs_payload)
                            if hs_req.status_code in [200, 201]:
                                hubspot_response = hs_req.json()
                            else:
                                print(f"HubSpot Error: {hs_req.status_code} - {hs_req.text}")
                                hubspot_response = {"error": hs_req.text}
                        except Exception as e:
                            print("Error pushing to HubSpot:", e)
                            hubspot_response = {"error": str(e)}

                return {"status": "success", "data": lead_data, "hubspot": hubspot_response}
            else:
                print("❌ Not a lead. Ignoring.")
                return {"status": "ignored", "reason": "not a lead"}
                
        except Exception as e:
            print("❌ Error parsing with Gemini:", e)
            return {"status": "error", "message": str(e)}

    return {"status": "ignored", "reason": "unhandled event"}

@app.get("/")
def health_check():
    return {"status": "ok", "message": "WhatsApp AI Agent is running!"}
