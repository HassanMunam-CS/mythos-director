# 🎬 Mythos Director — AI Multimodal Creative Storytelling

> **Hackathon Submission** — *Gemini Live Agent Challenge: Creative Storyteller Category*

Mythos Director transforms a simple story idea into a **fully produced, cinematic multimedia experience** — combining AI-generated narration, illustrations, videos, and human-like voiceover — all streamed live to the browser in real time.

---

## ✨ What It Does

Enter a story prompt like *"A dragon protecting a mountain village from invaders"*, and Mythos Director will:

1. 🧠 **Write a Director's Script** — Gemini 2.5 Flash acts as a Creative Director, writing a structured, interleaved story with text narration, image prompts, and video prompts
2. 🎨 **Generate Illustrations** — Imagen 3.0 paints photorealistic scene illustrations in 16:9 cinematic aspect ratio
3. 🎬 **Generate Cinematic Videos** — Veo 2.0 produces short cinematic video clips for action scenes and dramatic moments
4. 🎙️ **Narrate with Human Voice** — Google Cloud Text-to-Speech Neural2 provides warm, human-sounding storytelling narration
5. 📡 **Stream Everything Live** — All content is streamed via Server-Sent Events (SSE), appearing in the browser as it's generated — text flows word by word, images and videos appear inline as they're ready

The result is a **living, breathing multimedia story** that unfolds before your eyes like a movie.

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        BROWSER (Frontend)                       │
│  index.html + app.js + style.css                                │
│  ┌──────────┐  ┌──────────────┐  ┌────────────────────────────┐ │
│  │ Story    │  │ SSE Stream   │  │ Narration Engine           │ │
│  │ Input    │──│ Consumer     │──│ Cloud TTS Audio Queue      │ │
│  │ Form     │  │ & Renderer   │  │ + Browser TTS Fallback     │ │
│  └──────────┘  └──────────────┘  └────────────────────────────┘ │
└───────────────────────────┬─────────────────────────────────────┘
                            │ POST /generate_story
                            │ SSE Stream Response
                            ▼
┌─────────────────────────────────────────────────────────────────┐
│                     FastAPI Backend (main.py)                    │
│                                                                 │
│  ┌───────────────────────────────────────────────────────────┐  │
│  │               AI Orchestration (ai_gemini.py)             │  │
│  │                                                           │  │
│  │  Step 1: Director's Script                                │  │
│  │  ┌─────────────────────────────────────┐                  │  │
│  │  │ Gemini 2.5 Flash                    │                  │  │
│  │  │ Structured JSON → StoryScript       │                  │  │
│  │  │ (text + image + video blocks)       │                  │  │
│  │  └─────────────────────────────────────┘                  │  │
│  │                                                           │  │
│  │  Step 2: Production Layer                                 │  │
│  │  ┌──────────┐  ┌──────────┐  ┌────────────────────┐      │  │
│  │  │ Imagen   │  │ Veo 2.0  │  │ Cloud TTS Neural2  │      │  │
│  │  │ 3.0      │  │ Video    │  │ Human-like Voice    │      │  │
│  │  │ Images   │  │ Clips    │  │ Narration           │      │  │
│  │  └──────────┘  └──────────┘  └────────────────────┘      │  │
│  └───────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
```

### Two-Phase Pipeline

| Phase | Model | Purpose |
|-------|-------|---------|
| **1. Scriptwriting** | `gemini-2.5-flash` | AI Creative Director writes a structured JSON script with interleaved `text`, `image`, and `video` blocks |
| **2. Production** | `imagen-3.0-generate-002` | Generates 16:9 photorealistic scene illustrations |
| | `veo-2.0-generate-001` | Generates cinematic video clips for action/dramatic scenes |
| | Cloud TTS `Neural2-F` | Warm, sweet female narrator voice with SSML prosody control |

---

## 🚀 Google Cloud APIs & Models Used

| API / Service | Model | What It Does |
|---------------|-------|--------------|
| **Vertex AI — Gemini** | `gemini-2.5-flash` | Story scriptwriting with structured JSON output |
| **Vertex AI — Imagen** | `imagen-3.0-generate-002` | Photorealistic scene illustration generation |
| **Vertex AI — Veo** | `veo-2.0-generate-001` | Cinematic video clip generation |
| **Google Cloud Text-to-Speech** | `en-US-Neural2-F` | Human-like narration audio synthesis |

---

## 📁 Project Structure

```
mythos-director/
├── index.html          # Frontend — story input & multimedia display
├── style.css           # Dark theme UI with glassmorphism & animations
├── app.js              # SSE consumer, audio queue, narration system
├── main.py             # FastAPI server, SSE endpoint, static file mount
├── ai_gemini.py        # Core AI orchestration (Gemini + Imagen + Veo + TTS)
├── story_engine.py     # Scene generation utilities (parallel media gen)
├── requirements.txt    # Python dependencies
├── Dockerfile          # Cloud Run deployment container
├── temp_images/        # Runtime directory for generated images & videos
└── README.md           # This file
```

---

## ⚙️ Setup & Installation

### Prerequisites

- **Python 3.11+**
- **Google Cloud account** with a project that has the following APIs enabled:
  - Vertex AI API
  - Cloud Text-to-Speech API
- **Google Cloud CLI** (`gcloud`) installed and authenticated

### 1. Clone the Repository

```bash
git clone https://github.com/YOUR_USERNAME/mythos-director.git
cd mythos-director
```

### 2. Set Up Google Cloud Credentials

```bash
# Authenticate with Google Cloud
gcloud auth login
gcloud auth application-default login

# Set your project
gcloud config set project YOUR_GOOGLE_CLOUD_PROJECT_ID
```

### 3. Set Environment Variables

```bash
# Required: Your Google Cloud Project ID
export GOOGLE_CLOUD_PROJECT="YOUR_GOOGLE_CLOUD_PROJECT_ID"

# Optional: Path to your service account key (if not using ADC)
# export GOOGLE_APPLICATION_CREDENTIALS="/path/to/your/service-account-key.json"
```

On **Windows (PowerShell)**:
```powershell
$env:GOOGLE_CLOUD_PROJECT = "YOUR_GOOGLE_CLOUD_PROJECT_ID"
```

### 4. Install Dependencies

```bash
pip install -r requirements.txt
```

### 5. Run Locally

```bash
uvicorn main:app --reload --port 8080
```

Open your browser at **http://localhost:8080** and start creating stories!

---

## 🐳 Docker & Cloud Run Deployment

### Build & Run with Docker

```bash
docker build -t mythos-director .
docker run -p 8080:8080 \
  -e GOOGLE_CLOUD_PROJECT="YOUR_GOOGLE_CLOUD_PROJECT_ID" \
  -v $HOME/.config/gcloud:/root/.config/gcloud \
  mythos-director
```

### Deploy to Google Cloud Run

```bash
# Build and push the container image
gcloud builds submit --tag gcr.io/YOUR_GOOGLE_CLOUD_PROJECT_ID/mythos-director

# Deploy to Cloud Run
gcloud run deploy mythos-director \
  --image gcr.io/YOUR_GOOGLE_CLOUD_PROJECT_ID/mythos-director \
  --platform managed \
  --region us-central1 \
  --allow-unauthenticated \
  --set-env-vars GOOGLE_CLOUD_PROJECT="YOUR_GOOGLE_CLOUD_PROJECT_ID"
```

---

## 🎮 How to Use

1. **Enter a Story Idea** — Type any creative prompt, e.g., *"A cyberpunk detective solving a mystery in neon-lit Tokyo"*
2. **Add Genre** *(optional)* — Specify a genre like Fantasy, Sci-Fi, Horror, Romance
3. **Add Characters** *(optional)* — Name key characters, e.g., *"Detective Kai, the AI companion Yuki"*
4. **Click "Generate Story"** — Watch as the AI Director writes, illustrates, films, and narrates your story in real time!

### What You'll Experience

- 📝 **Text** flows into the page word-by-word
- 🖼️ **Images** appear inline between paragraphs as Imagen generates them
- 🎬 **Videos** auto-play inline for dramatic action scenes
- 🎙️ **Narration** plays automatically with a warm human voice (Cloud TTS) or browser TTS as fallback

---

## 🔑 API Keys & Configuration

This project uses **Google Cloud Application Default Credentials (ADC)**. No API keys are hardcoded.

To configure:

| Variable | Description | Required |
|----------|-------------|----------|
| `GOOGLE_CLOUD_PROJECT` | Your Google Cloud project ID | ✅ Yes |
| `GOOGLE_APPLICATION_CREDENTIALS` | Path to service account JSON key | ❌ Optional (uses ADC by default) |

### Enable Required APIs

```bash
gcloud services enable aiplatform.googleapis.com
gcloud services enable texttospeech.googleapis.com
```

---

## 🧪 Technical Highlights

### Structured JSON Output
The story script is generated using Gemini's **structured output mode** with a Pydantic schema (`StoryScript`), ensuring reliable, parseable JSON every time — no regex parsing or fragile string splitting.

### Server-Sent Events (SSE) Streaming
Content streams from the backend to the frontend via SSE, enabling real-time progressive rendering. Text appears word-by-word, and media elements (images, videos, audio) are injected inline as they're generated.

### Graceful Fallback Chain
- **Video fails** → Falls back to a still image via Imagen
- **Cloud TTS fails** → Falls back to browser-native `speechSynthesis`
- **Image fails** → Transparent 1x1 pixel placeholder (no broken icons)

### Dual Narration System
- **Primary**: Google Cloud TTS Neural2-F with SSML prosody — warm, sweet, human-sounding
- **Fallback**: Browser `speechSynthesis` with optimized voice selection (Microsoft Zira, Google voices, macOS Samantha)

### Audio Queue Management
Both Cloud TTS audio clips and browser TTS utterances are managed through dedicated queues, ensuring narration plays sequentially without overlapping.

---

## 🎯 Hackathon Category

**Creative Storyteller** — This project demonstrates:

- ✅ **Multimodal output** — Text, images, video, and audio all generated by AI
- ✅ **Gemini interleaved output** — AI directs the mix of media types per scene
- ✅ **Real-time streaming** — Content appears live via SSE
- ✅ **Multiple Google AI models** — Gemini 2.5 Flash + Imagen 3.0 + Veo 2.0 + Cloud TTS
- ✅ **Production-ready** — Dockerized, deployable to Cloud Run
- ✅ **Error handling & fallbacks** — Graceful degradation at every layer

---

## 📜 License

MIT License — feel free to build upon this project.

---

<p align="center">
  <b>Built with ❤️ using Google Gemini, Imagen, Veo & Cloud TTS</b><br>
  <i>Mythos Director — Where AI Becomes the Storyteller</i>
</p>
