# WhatsApp Lead Extraction AI Agent - Workflow & Architecture

This document explains in simple, clear terms how the WhatsApp Lead Extraction Agent works, how the data flows, and how the different systems interact.

---

## 1. High-Level Concept

Think of this system as an automated assistant sitting inside your WhatsApp group. 

1. **The Ear:** The **Evolution API** runs in the background and "listens" to WhatsApp.
2. **The Postman:** As soon as someone posts, it instantly sends the message to your Python backend program.
3. **The Brain:** The Python backend filters out messages from other groups, and forwards relevant messages to **Gemini AI** to ask: *"Is this person looking to buy services? If so, what are their details?"*
4. **The CRM Link:** If Gemini says *"Yes, this is a lead"*, the backend writes their details to a local database (`leads.jsonl`) and automatically creates a new contact in **HubSpot**.

---

## 2. System Workflow Diagram

Below is the step-by-step flowchart of what happens when a message is sent in WhatsApp.

```mermaid
sequenceDiagram
    autonumber
    actor Customer as WhatsApp Group Member
    participant WA as WhatsApp Web Server
    participant EVO as Evolution API (Docker)
    participant API as Python FastAPI (Backend)
    participant Gemini as Google Gemini AI (2.5 Flash)
    participant CRM as HubSpot CRM

    Customer->>WA: Sends: "Hi, I am Alex. I want to buy your services..."
    WA->>EVO: Syncs message via WebSockets
    EVO->>API: Sends Webhook (HTTP POST) with message data
    
    Note over API: Checks: Is this from the TARGET_GROUP_JID?
    alt Message is from target group
        API->>Gemini: Sends message: "Is this a lead? Extract details."
        Note over Gemini: Analyzes text and extracts name, email, phone, intent
        Gemini-->>API: Returns structured JSON (is_lead=True)
        
        Note over API: Appends lead to leads.jsonl
        
        API->>CRM: Sends HTTP POST to create Contact
        CRM-->>API: Returns 201 Created (Success)
        Note over API: Logs success to console
    else Message is from another group
        Note over API: Logs: "Ignored message (wrong group)"
    end
```

---

## 3. Detailed Component Breakdown

### Step 1: The WhatsApp Listener (Evolution API)
Because WhatsApp doesn't provide a free, easy API for personal phone numbers, we run the **Evolution API** inside Docker. It connects to WhatsApp by emulating WhatsApp Web (using a library called Baileys). 
* When you scan the QR code, it logs in just like your computer browser would.
* It maintains a persistent connection to WhatsApp, listening for new messages.

### Step 2: The Webhook Handshake
When a new message arrives in your WhatsApp, the Evolution API wraps the message in a structured JSON payload and sends an instant HTTP request (Webhook) to your FastAPI Python server:
* **Destination URL:** `http://host.docker.internal:8000/webhook/whatsapp`

### Step 3: Filtering the Target Group
A busy phone gets messages from everywhere. To ensure we only extract leads from your specific business group, the Python backend compares the incoming message's Group JID with the `TARGET_GROUP_JID` saved in your `.env` file. 
* If it matches: It continues processing.
* If it doesn't match: It prints `Ignored: Message from wrong group` to your terminal and stops.

### Step 4: The AI Processing (Google Gemini)
The message is sent to Gemini (using the `gemini-2.5-flash` model). We use a feature called **Structured Outputs**, which forces Gemini to reply in a strict JSON format matching our schema:
* `is_lead`: True or False
* `name`: Contact Name
* `email`: Contact Email
* `phone`: Contact Phone
* `intent`: What they need help with

Gemini does the cognitive heavy lifting. It can read messy chat messages like *"hey im looking to hire a dev, reach me at bob@example.com"* and successfully extract the name "Bob", the email "bob@example.com", and determine `is_lead = true`.

### Step 5: Database and HubSpot Persistence
If Gemini flags it as a lead:
1. **Local Backup:** The details are appended to `/backend/leads.jsonl` in your project folder.
2. **HubSpot Sync:** The Python backend sends a request to HubSpot's API using your Private App Token. It maps:
   * `name` $\rightarrow$ First Name
   * `email` $\rightarrow$ Email
   * `phone` $\rightarrow$ Phone Number
   * `intent` $\rightarrow$ Message / Notes
   
Your sales team can now instantly see this lead in HubSpot.

---

## 4. Environment Configuration (`.env`)
The entire system behavior is controlled by variables in the `backend/.env` file:
* `GEMINI_API_KEY`: Authenticates with Google Gemini to run AI analysis.
* `HUBSPOT_ACCESS_TOKEN`: Private App token starting with `pat-na2-...` used to authenticate with HubSpot.
* `TARGET_GROUP_JID`: The ID of the specific WhatsApp group chat you want to monitor (e.g., `120363427785973652@g.us`).
