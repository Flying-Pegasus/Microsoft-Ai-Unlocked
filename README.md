# ⚖️ NyayaAI — AI Legal Awareness Assistant for India

> **"Delivering justice awareness through WhatsApp and voice for every Indian citizen"**

NyayaAI is an AI-powered legal assistant that helps Indian citizens understand their legal rights through WhatsApp. Users send text or voice messages, and NyayaAI responds with clear, step-by-step guidance in Hindi or English — including ready-to-use drafts for FIRs, complaints, RTI applications, and legal notices.

---

## 🏗️ Architecture

```
User (WhatsApp)
  → Twilio WhatsApp Sandbox (free)
  → FastAPI Server (Python)
    → Azure OpenAI GPT-4o-mini (legal Q&A)
    → Azure Speech Services (voice STT/TTS, free tier)
    → SQLite (conversation history)
  → Twilio sends reply → User's WhatsApp
```

## ✅ Features

- **Text Q&A**: Ask any legal question in Hindi or English
- **Voice Support**: Send voice notes, get voice + text replies
- **Draft Generation**: FIR complaints, consumer forum complaints, RTI applications, legal notices
- **Conversation Memory**: Remembers context across messages
- **Multilingual**: Responds in the same language you write in (Hindi / English / Hinglish)
- **Updated Laws**: References BNS 2023, BNSS 2023, BSA 2023 (replaced IPC/CrPC/Evidence Act)

## 🚀 Quick Start (15 minutes)

### Prerequisites

- Python 3.10+
- ffmpeg (`sudo apt install ffmpeg` on Ubuntu)
- ngrok account (free at [ngrok.com](https://ngrok.com))

### Step 1: Clone & Install

```bash
cd Microsoft-Ai-Unlocked
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### Step 2: Set Up Azure OpenAI

1. Go to [Azure Portal](https://portal.azure.com)
2. Create an **Azure OpenAI** resource (East US 2 recommended)
3. Go to **Azure AI Foundry** (formerly Azure OpenAI Studio) → Deployments
4. Deploy a **gpt-4o-mini** model — name the deployment `gpt-4o-mini`
5. Copy the **Endpoint** and **API Key** from your resource's Keys & Endpoint page

### Step 3: Set Up Twilio WhatsApp Sandbox

1. Sign up at [twilio.com/try-twilio](https://www.twilio.com/try-twilio) (free trial)
2. In Twilio Console → Messaging → Try it Out → **Send a WhatsApp Message**
3. Follow the instructions to join the sandbox:
   - Save the Twilio sandbox number (e.g., +1 415 523 8886) in your phone
   - Send the join code (e.g., `join <word>-<word>`) from your WhatsApp
4. Copy your **Account SID** and **Auth Token** from [Console](https://console.twilio.com)

### Step 4: Configure Environment

```bash
cp .env.example .env
```

Edit `.env` and fill in your credentials:

```env
AZURE_OPENAI_ENDPOINT=https://your-resource.openai.azure.com/
AZURE_OPENAI_API_KEY=your-key-here
AZURE_OPENAI_DEPLOYMENT=gpt-4o-mini

TWILIO_ACCOUNT_SID=ACxxxxxxxxxx
TWILIO_AUTH_TOKEN=your-auth-token
TWILIO_WHATSAPP_NUMBER=+14155238886
```

### Step 5: Start the Server

```bash
# Terminal 1: Start NyayaAI
source venv/bin/activate
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

```bash
# Terminal 2: Expose via ngrok
ngrok http 8000
```

### Step 6: Connect Twilio to Your Server

1. Copy the ngrok HTTPS URL (e.g., `https://abc123.ngrok-free.app`)
2. In Twilio Console → Messaging → Try it Out → WhatsApp Sandbox Settings
3. Set **"When a message comes in"** to: `https://abc123.ngrok-free.app/webhook`
4. Method: **POST**
5. Save

### Step 7: Test! 🎉

Send a WhatsApp message to your Twilio sandbox number:
- `"Hello"` → Welcome message
- `"How do I file an FIR?"` → Step-by-step guidance
- `"मेरा फोन चोरी हो गया"` → Hindi response with FIR procedure
- `"Draft a consumer complaint for a defective phone"` → Ready-to-use draft

---

## 🎙️ Voice Support Setup (Optional)

Voice features require Azure Speech Services:

1. In Azure Portal, create a **Speech** resource (Central India region recommended for best Hindi voices)
2. Add to your `.env`:
   ```env
   AZURE_SPEECH_KEY=your-speech-key
   AZURE_SPEECH_REGION=centralindia
   ```
3. Install ffmpeg: `sudo apt install ffmpeg`
4. Send a voice note on WhatsApp → NyayaAI will transcribe, answer, and reply in text

> **Note**: Voice replies (TTS → audio back to WhatsApp) require serving audio files via a public URL. 
> For the prototype, voice input works (STT), and responses are sent as text. 
> Full voice reply can be enabled by adding a `/audio` static file endpoint.

---

## 📁 Project Structure

```
Microsoft-Ai-Unlocked/
├── app/
│   ├── main.py                 # FastAPI app entry point
│   ├── config.py               # Environment config
│   ├── routes/
│   │   └── webhook.py          # Twilio webhook handler
│   ├── services/
│   │   ├── openai_service.py   # Azure OpenAI integration
│   │   ├── speech_service.py   # Azure Speech STT/TTS
│   │   └── whatsapp_service.py # Twilio message sending
│   ├── prompts/
│   │   └── legal_system_prompt.py  # Legal AI system prompt
│   ├── models/
│   │   └── conversation.py     # SQLite conversation history
│   └── utils/
│       └── audio.py            # Audio format conversion
├── requirements.txt
├── .env.example
├── .gitignore
└── README.md
```

## 💰 Cost Estimate (Azure Student $100 Credits)

| Service | Monthly Cost |
|---|---|
| Azure OpenAI GPT-4o-mini | ~$3–5 |
| Azure Speech (free tier) | $0 |
| Twilio Sandbox | $0 |
| SQLite | $0 |
| **Total (dev/demo)** | **~$3–5/month** |

Deployment on Azure App Service B1 adds ~$13/month. Total: **~$16–18/month**.

## 🧪 Testing Without Azure

To test the app structure without Azure credentials, start the server and visit:
- `http://localhost:8000` → Service info
- `http://localhost:8000/health` → Health check

The webhook will show config warnings but the server will start.

## 📋 Demo Scenarios

1. **English text**: _"My employer hasn't paid my salary for 3 months. What can I do?"_
2. **Hindi text**: _"मेरा फोन चोरी हो गया, FIR कैसे दर्ज करें?"_
3. **Consumer rights**: _"I bought a defective TV from Amazon. How do I get a refund?"_
4. **Draft generation**: _"Draft a consumer complaint — I bought a phone from Flipkart, screen broke in 2 days, refund denied"_
5. **RTI**: _"How do I file an RTI to know about my pending passport application?"_
6. **Reset**: Send _"reset"_ to clear conversation history

## ⚠️ Disclaimer

NyayaAI provides legal awareness and procedural guidance only. It is NOT a substitute for professional legal advice. For specific legal matters, consult a qualified lawyer or contact **NALSA Helpline: 1800-11-0031** (toll-free).

---

Built for the Microsoft AI Unlocked Hackathon 🇮🇳
