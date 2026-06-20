<div align="center">

# 🩺 VoiceScribe

### Voice-to-SOAP Clinical Documentation Assistant

**Speak freely. VoiceScribe transcribes, extracts, verifies, and documents — safely.**

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white)](https://python.org)
[![Groq](https://img.shields.io/badge/Groq-Whisper%20%2B%20LLaMA3-F55036?style=flat-square&logo=groq&logoColor=white)](https://groq.com)
[![Gradio](https://img.shields.io/badge/Gradio-6.x-FF7C00?style=flat-square&logo=gradio&logoColor=white)](https://gradio.app)
[![License: MIT](https://img.shields.io/badge/License-MIT-22c55e?style=flat-square)](LICENSE)
[![Clinical Tool](https://img.shields.io/badge/For%20Clinical%20Review%20Only-⚕-0d9488?style=flat-square)]()

---

*A doctor dictates. VoiceScribe listens, structures, and verifies every word against what was actually said.*

</div>

---

## 📖 Table of Contents

- [What is VoiceScribe?](#-what-is-voicescribe)
- [Why It Exists — The Patient Safety Problem](#-why-it-exists--the-patient-safety-problem)
- [Live Demo](#-live-demo)
- [Architecture](#-architecture)
- [The Grounding Check — How It Works](#-the-grounding-check--how-it-works)
- [Features](#-features)
- [Quick Start](#-quick-start)
- [Usage Guide](#-usage-guide)
- [File Structure](#-file-structure)
- [Deploy to HuggingFace Spaces](#-deploy-to-huggingface-spaces)
- [Tech Stack](#-tech-stack)
- [Limitations](#-limitations--honest-assessment)
- [Roadmap](#-roadmap)

---

## 🔬 What is VoiceScribe?

VoiceScribe is a **voice-to-SOAP clinical documentation assistant** that:

1. **Transcribes** a doctor's free-form voice dictation using Groq Whisper
2. **Extracts** a structured SOAP note (Subjective, Objective, Assessment, Plan) using LLaMA3 — with a strict "extract only what was said" instruction
3. **Verifies** every extracted field against the original transcript using fuzzy string matching (not a second AI)
4. **Flags** any field that cannot be traced back to the doctor's actual words as ⚠️ **Unverified**
5. **Exports** the reviewed, doctor-edited note as a clean clinical PDF

The goal is to dramatically reduce documentation time while ensuring the AI never puts words in the doctor's mouth.

---

## ⚠️ Why It Exists — The Patient Safety Problem

> *"An AI that writes 'patient is on metformin' when the doctor never mentioned it isn't a quality problem — it's a patient safety incident."*

Clinical documentation is increasingly delegated to AI. The standard approach — send transcript to LLM, print output — creates an invisible hallucination risk. In a medical context, a fabricated lab value, invented medication, or assumed diagnosis can:

- Influence downstream clinical decisions
- Be filed as a permanent medical record
- Create medico-legal liability

VoiceScribe's **grounding check** makes this risk *visible*. Every SOAP field must cite the verbatim transcript span it was derived from. If that span can't be found in the original speech, the field is flagged — not silently trusted.

---

## 🚀 Live Demo

> Run locally in 3 commands — see [Quick Start](#-quick-start) below.

For a public URL (72-hour temporary link):
```bash
# Add share=True to app.py launch() and run:
python app.py
# Gradio will print a public URL like: https://abc123.gradio.live
```

For a **permanent public deployment**, see [Deploy to HuggingFace Spaces](#-deploy-to-huggingface-spaces).

---

## 🏗️ Architecture

```
┌────────────────────────────────────────────────────────────────┐
│                    Gradio UI  (app.py)                         │
│                                                                │
│  [🎙 Microphone / File Upload]                                 │
│          │                                                     │
│          ▼                                                     │
│  ┌─────────────────┐                                           │
│  │  transcribe.py  │ ◄── Groq API: whisper-large-v3           │
│  │  Speech → Text  │     Fast, accurate, medical-vocabulary   │
│  └────────┬────────┘                                           │
│           │  raw transcript string                             │
│           ▼                                                    │
│  ┌──────────────────────┐                                      │
│  │  soap_extractor.py   │ ◄── Groq API: llama-3.3-70b-versatile│
│  │  Transcript → JSON   │     temperature=0, strict prompt    │
│  │  + source_spans      │     returns SOAP + verbatim spans   │
│  └──────────┬───────────┘                                      │
│             │  {subjective, objective, assessment, plan,       │
│             │   source_spans: {field: "exact quote"}}         │
│             ▼                                                  │
│  ┌──────────────────────────────────────┐                      │
│  │  grounding.py  (THE SAFETY LAYER)    │                      │
│  │  difflib.SequenceMatcher             │                      │
│  │  exact match OR fuzzy sliding window │                      │
│  │  verified if score ≥ 80%            │                      │
│  └──────────────────┬───────────────────┘                      │
│                     │  {field: {verified, score, reason}}     │
│                     ▼                                          │
│  ┌─────────────────────────────────┐                           │
│  │  Gradio UI — Review & Edit      │                           │
│  │  ✓ Verified fields (green)      │                           │
│  │  ⚠ Unverified fields (red)     │                           │
│  │  Doctor edits → Re-check        │                           │
│  └────────────────┬────────────────┘                           │
│                   │                                            │
│                   ▼                                            │
│  ┌─────────────────────────────────┐                           │
│  │  pdf_export.py                  │                           │
│  │  reportlab Platypus             │                           │
│  │  Clinical PDF + audit warnings  │                           │
│  └─────────────────────────────────┘                           │
└────────────────────────────────────────────────────────────────┘
```

---

## 🔒 The Grounding Check — How It Works

This is the core differentiator. Here is the exact algorithm — simple enough to explain in 2 minutes:

### Step 1: Force source citation
The LLM extraction prompt requires the model to return a `source_spans` object alongside each SOAP field:

```json
{
  "subjective": "Patient reports chest pain since this morning.",
  "source_spans": {
    "subjective": "chest pain since this morning"
  }
}
```

The source span must be a **verbatim excerpt** from the transcript — not a summary, not a paraphrase.

### Step 2: Verify independently (no second LLM)
`grounding.py` checks each span against the transcript using two methods:

```python
# 1. Exact substring check (case-insensitive)
if span.lower() in transcript.lower():
    return verified = True, score = 1.0

# 2. Fuzzy sliding-window match
step = max(1, span_len // 4)
for i in range(0, tx_len - span_len + 1, step):
    window = transcript[i : i + span_len]
    ratio = SequenceMatcher(None, span.lower(), window.lower()).ratio()
    best_ratio = max(best_ratio, ratio)

verified = best_ratio >= 0.80   # 80% threshold
```

**No embeddings. No second LLM. Pure string comparison.** Every step is traceable and explainable.

### Step 3: Doctor sees the flags
- **✓ Verified** (green) = span found in transcript ≥ 80% match
- **⚠ Unverified** (red) = span couldn't be found — doctor must review
- Warnings are embedded in the exported PDF as an audit trail

---

## ✨ Features

| Feature | Description |
|---|---|
| 🎙 **Voice Input** | Record live or upload `.wav`, `.mp3`, `.m4a`, `.webm` |
| 📝 **Auto-Transcription** | Groq Whisper (whisper-large-v3) — fast, accurate |
| ⚕️ **SOAP Extraction** | Strict no-hallucination prompt, temperature=0 |
| 🔒 **Grounding Check** | Fuzzy string-match safety layer — no second LLM |
| ✏️ **Editable Fields** | Doctor can correct any field before exporting |
| 🔄 **Re-check Button** | Re-run grounding after manual edits |
| 📄 **Clinical PDF** | Color-coded sections, unverified warnings, sign-off area |
| 🩺 **Non-tech Friendly** | 5-step guided flow with helper text throughout |

---

## ⚡ Quick Start

### Prerequisites
- Python 3.10+
- A [Groq API key](https://console.groq.com) (free tier works)

### Installation

```bash
# 1. Clone the repo
git clone https://github.com/divyaannsh/voicescribe.git
cd voicescribe

# 2. Create virtual environment
python3 -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Add your API key
cp .env.example .env
# Open .env and set: GROQ_API_KEY=your_key_here

# 5. Run
python app.py
```

Open your browser at **http://localhost:7860**

---

## 📋 Usage Guide

Follow the 5-step flow shown at the top of the app:

| Step | What to do |
|---|---|
| **1 — Record Voice** | Click the microphone icon and speak your clinical notes naturally, OR drag-and-drop an audio file |
| **2 — Transcribe** | Click "▶ Step 1: Transcribe Audio" — the raw transcript appears |
| **3 — Extract SOAP** | Click "⚕ Step 2: Extract SOAP Note" — all four fields populate automatically |
| **4 — Review Grounding** | Check the grounding badges. Green ✓ = verified. Red ⚠ = needs manual review |
| **5 — Export PDF** | Enter Patient Name, Clinician, Date → click "📄 Export PDF" → download |

### Sample Dictation to Test With

> *"Patient is a 45-year-old male presenting with chest pain that started this morning. He describes it as a pressure sensation, about 7 out of 10. Blood pressure was 140 over 90, heart rate 88. No fever. I'm thinking this could be angina. We'll do an EKG and start him on aspirin 325 milligrams and refer him to cardiology."*

Expected result: all 4 SOAP fields populated and verified at ≥ 80%.

---

## 📁 File Structure

```
voicescribe/
├── app.py               # Gradio UI — wires all modules, 5-step layout
├── transcribe.py        # Groq Whisper transcription module
├── soap_extractor.py    # LLaMA3 SOAP extraction with strict prompt
├── grounding.py         # Fuzzy-match grounding check (the safety layer)
├── pdf_export.py        # reportlab clinical PDF with color-coded sections
├── requirements.txt     # Python dependencies
├── .env.example         # API key template
└── README.md
```

---

## 🚀 Deploy to HuggingFace Spaces

For a **permanent public URL** accessible from any computer:

### 1. Create a Space
Go to [huggingface.co/new-space](https://huggingface.co/new-space):
- **SDK**: Gradio
- **Name**: voicescribe

### 2. Add your API key as a Secret
In Space Settings → Variables and Secrets:
```
Name:  GROQ_API_KEY
Value: your_groq_api_key_here
```

### 3. Push the code
```bash
git remote add space https://huggingface.co/spaces/YOUR_USERNAME/voicescribe
git push space main
```

Your app will be live at:
```
https://huggingface.co/spaces/YOUR_USERNAME/voicescribe
```

> ⚠️ **Important**: Never hardcode or commit your `GROQ_API_KEY`. Always use Secrets/environment variables on hosted platforms.

---

## 🛠️ Tech Stack

| Component | Technology | Why |
|---|---|---|
| **UI Framework** | Gradio 6.x (Blocks API) | Rapid clinical UI, audio input built-in |
| **Transcription** | Groq API → `whisper-large-v3` | Fastest Whisper inference available |
| **SOAP Extraction** | Groq API → `llama-3.3-70b-versatile` | High accuracy, low latency |
| **Fallback Model** | `llama-3.1-8b-instant` | Auto-fallback on primary failure |
| **Grounding Check** | Python stdlib `difflib.SequenceMatcher` | No extra deps, fully explainable |
| **PDF Export** | `reportlab` Platypus | Professional clinical document layout |
| **Environment** | `python-dotenv` | Secure API key management |

---

## ⚠️ Limitations — Honest Assessment

| Limitation | Detail |
|---|---|
| **Lexical grounding only** | The grounding check uses fuzzy string matching, not semantic similarity. A paraphrased-but-accurate statement may be flagged ⚠ Unverified even though it is clinically correct. This is a known false-positive risk — by design, over-flagging is safer than missing a hallucination. |
| **Whisper accuracy** | `whisper-large-v3` is highly accurate but not perfect, especially with rare drug names, accents, or background noise. Transcription errors propagate into SOAP extraction. |
| **No speaker diarization** | If multiple speakers are present, all speech is treated as a single voice. |
| **Context window** | Very long dictations (>10 min) may be truncated by the LLM's context window. |
| **Not a legal medical record** | VoiceScribe generates a documentation aid. The exported PDF must be reviewed and signed by the clinician before filing. |
| **No PHI encryption** | Patient names and dictation content are sent to Groq's API. Do not use with real patient data without a BAA (Business Associate Agreement) with Groq. |
| **No persistent storage** | Notes are not saved between sessions. Export your PDF before closing. |

---

## 🗺️ Roadmap

- [ ] HuggingFace Spaces deployment with one-click setup
- [ ] PHI redaction before API call
- [ ] EHR integration (FHIR export)
- [ ] Multi-language support (Hindi, Spanish)
- [ ] Semantic grounding via sentence embeddings
- [ ] Session history and note management
- [ ] IEC 62304 compliance documentation

---

## 📜 License

MIT License — see [LICENSE](LICENSE) file.

> **Disclaimer**: VoiceScribe is a research/productivity tool. It is NOT approved for autonomous clinical use. All generated notes must be reviewed and signed by a licensed clinician before being filed as a medical record.

---

<div align="center">

Built with ❤️ for clinicians who spend too much time on paperwork.

**[⭐ Star this repo](https://github.com/divyaannsh/voicescribe)** if you find it useful!

</div>
