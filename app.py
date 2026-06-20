"""
app.py — VoiceScribe UI v2: Premium clinical light theme, non-tech-user friendly
"""
import json
import os
from pathlib import Path
import datetime

import gradio as gr
from dotenv import load_dotenv

from grounding import SOAP_FIELDS, check_all_fields
from pdf_export import export_pdf
from soap_extractor import extract_soap
from transcribe import transcribe

load_dotenv()

# ── CSS ─────────────────────────────────────────────────────────────────────
CSS = """
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&family=JetBrains+Mono:wght@400&display=swap');
*{box-sizing:border-box}
body,.gradio-container{background:#f0f4f8!important;font-family:'Inter',sans-serif!important;color:#0f172a!important}

/* Header */
.vs-header{background:linear-gradient(135deg,#1e3a5f 0%,#1d4ed8 55%,#0d9488 100%);padding:22px 36px;border-radius:0;margin-bottom:0}
.vs-header h1{font-size:1.9rem;font-weight:800;color:#fff;margin:0 0 2px;letter-spacing:-.02em}
.vs-header p{color:rgba(255,255,255,.72);font-size:.85rem;margin:0}

/* How it works */
.how-strip{background:#fff;border-bottom:1px solid #e2e8f0;padding:14px 36px;display:flex;align-items:center;gap:4px}
.hs{display:flex;align-items:center;gap:8px;padding:0 12px}
.hs-num{width:28px;height:28px;border-radius:50%;background:linear-gradient(135deg,#1d4ed8,#0d9488);color:#fff;display:flex;align-items:center;justify-content:center;font-size:.8rem;font-weight:700;flex-shrink:0}
.hs-text strong{display:block;font-size:.78rem;font-weight:700;color:#0f172a}
.hs-text span{font-size:.7rem;color:#64748b}
.hs-arrow{color:#cbd5e1;font-size:1.1rem;flex-shrink:0}

/* Cards */
.card{background:#fff;border:1px solid #e2e8f0;border-radius:14px;padding:22px;box-shadow:0 1px 4px rgba(0,0,0,.06);margin-bottom:14px}
.card-header{display:flex;align-items:center;gap:10px;margin-bottom:14px;padding-bottom:12px;border-bottom:1px solid #f1f5f9}
.card-num{width:30px;height:30px;border-radius:50%;background:linear-gradient(135deg,#1d4ed8,#0d9488);color:#fff;display:flex;align-items:center;justify-content:center;font-size:.8rem;font-weight:700;flex-shrink:0}
.card-title{font-size:.95rem;font-weight:700;color:#0f172a;margin:0}
.card-sub{font-size:.75rem;color:#64748b;margin:0}
.hint{font-size:.78rem;color:#475569;background:#f8fafc;border-left:3px solid #1d4ed8;padding:8px 12px;border-radius:0 6px 6px 0;margin-bottom:12px}

/* Buttons */
.btn-p button{background:linear-gradient(135deg,#1d4ed8,#2563eb)!important;border:none!important;color:#fff!important;font-weight:600!important;border-radius:10px!important;box-shadow:0 2px 8px rgba(29,78,216,.28)!important;transition:all .2s!important}
.btn-p button:hover{transform:translateY(-1px)!important;box-shadow:0 4px 14px rgba(29,78,216,.38)!important}
.btn-t button{background:linear-gradient(135deg,#0d9488,#14b8a6)!important;border:none!important;color:#fff!important;font-weight:600!important;border-radius:10px!important;box-shadow:0 2px 8px rgba(13,148,136,.28)!important;transition:all .2s!important}
.btn-t button:hover{transform:translateY(-1px)!important}
.btn-e button{background:linear-gradient(135deg,#16a34a,#22c55e)!important;border:none!important;color:#fff!important;font-weight:700!important;border-radius:10px!important;font-size:1rem!important;box-shadow:0 2px 8px rgba(22,163,74,.3)!important;transition:all .2s!important}
.btn-e button:hover{transform:translateY(-1px)!important;box-shadow:0 4px 14px rgba(22,163,74,.4)!important}
.btn-r button{background:#fff!important;border:1.5px solid #1d4ed8!important;color:#1d4ed8!important;font-weight:500!important;border-radius:8px!important}

/* SOAP field label colors */
.sf-s label{color:#0369a1!important;font-weight:600!important}
.sf-o label{color:#7c3aed!important;font-weight:600!important}
.sf-a label{color:#b45309!important;font-weight:600!important}
.sf-p label{color:#15803d!important;font-weight:600!important}

/* Transcript */
.tx-box textarea{font-family:'JetBrains Mono',monospace!important;font-size:.83rem!important;background:#f8fafc!important;border-color:#e2e8f0!important;color:#0f172a!important;line-height:1.65!important}

/* Grounding cards */
.gc{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-top:10px}
.gf{background:#fff;border-radius:8px;padding:12px;border:1px solid #e2e8f0}
.gf-v{border-left:4px solid #16a34a!important}
.gf-u{border-left:4px solid #dc2626!important}
.gf-name{font-size:.68rem;font-weight:700;text-transform:uppercase;letter-spacing:.06em;color:#64748b;margin-bottom:5px}
.badge-v{display:inline-flex;align-items:center;gap:4px;background:#dcfce7;color:#15803d;border-radius:20px;padding:3px 10px;font-size:.76rem;font-weight:600}
.badge-u{display:inline-flex;align-items:center;gap:4px;background:#fee2e2;color:#dc2626;border-radius:20px;padding:3px 10px;font-size:.76rem;font-weight:600}
.gf-reason{font-size:.7rem;color:#94a3b8;margin-top:4px;line-height:1.4}

/* Callout */
.callout{background:#eff6ff;border:1px solid #bfdbfe;border-radius:10px;padding:12px 16px;font-size:.8rem;color:#1e40af;display:flex;gap:10px;margin-top:12px;line-height:1.6}

/* Export card */
.export-card{background:#fff;border:2px solid #1d4ed8;border-radius:14px;padding:22px;box-shadow:0 2px 12px rgba(29,78,216,.08);margin-top:16px}

/* General inputs */
input[type=text],.gradio-container input,.gradio-container textarea{border-radius:8px!important;border-color:#e2e8f0!important}
input[type=text]:focus,.gradio-container input:focus{border-color:#1d4ed8!important;box-shadow:0 0 0 3px rgba(29,78,216,.1)!important}
"""

# ── Grounding HTML helpers ──────────────────────────────────────────────────

FIELD_LABELS = {"subjective": "S — Subjective", "objective": "O — Objective",
                "assessment": "A — Assessment", "plan": "P — Plan"}

def _grounding_html(grounding: dict) -> str:
    html = '<div class="gc">'
    for field, label in FIELD_LABELS.items():
        r = grounding.get(field, {"verified": False, "score": 0.0, "reason": "Not checked."})
        cls = "gf gf-v" if r["verified"] else "gf gf-u"
        badge = f'<span class="badge-v">✓ Verified &nbsp;{r["score"]:.0%}</span>' if r["verified"] \
            else f'<span class="badge-u">⚠ Unverified &nbsp;{r["score"]:.0%}</span>'
        html += (f'<div class="{cls}"><div class="gf-name">{label}</div>'
                 f'{badge}<div class="gf-reason">{r["reason"]}</div></div>')
    html += '</div>'
    return html

# ── Pipeline functions ───────────────────────────────────────────────────────

def run_transcription(audio_path):
    if audio_path is None:
        return gr.update(value="⚠ No audio provided. Record or upload a file first."), gr.update(value="")
    try:
        tx = transcribe(audio_path)
        return gr.update(value=tx), gr.update(value="")
    except Exception as e:
        return gr.update(value=f"❌ Transcription failed: {e}"), gr.update(value="")


def run_extraction(transcript_text):
    empty_html = "<p style='color:#94a3b8;font-size:.85rem'>Run transcription first, then click Extract.</p>"
    if not transcript_text or not transcript_text.strip():
        return (gr.update(value=""),)*4 + (gr.update(value=empty_html), gr.update(value="{}"))

    result = extract_soap(transcript_text)
    if result["error"]:
        err = f"❌ {result['error']}"
        return (gr.update(value=err),)*4 + (
            gr.update(value=f"<p style='color:#dc2626'>{result['error']}</p>"),
            gr.update(value="{}"))

    soap = result["soap"]
    grounding = check_all_fields(soap["source_spans"], transcript_text)
    state = json.dumps({"soap": soap, "grounding": grounding}, indent=2)
    return (
        gr.update(value=soap["subjective"]),
        gr.update(value=soap["objective"]),
        gr.update(value=soap["assessment"]),
        gr.update(value=soap["plan"]),
        gr.update(value=_grounding_html(grounding)),
        gr.update(value=state),
    )


def recheck_grounding(tx, s, o, a, p):
    if not tx or not tx.strip():
        return gr.update(value="<p style='color:#94a3b8'>No transcript loaded.</p>")
    spans = {"subjective": s or "", "objective": o or "", "assessment": a or "", "plan": p or ""}
    return gr.update(value=_grounding_html(check_all_fields(spans, tx)))


def export_to_pdf(s, o, a, p, state_json, patient, clinician, date_str):
    soap = {"subjective": s or "Not mentioned", "objective": o or "Not mentioned",
            "assessment": a or "Not mentioned", "plan": p or "Not mentioned"}
    flags = {"subjective": True, "objective": True, "assessment": True, "plan": True}
    try:
        st = json.loads(state_json or "{}")
        g = st.get("grounding", {})
        flags = {f: g.get(f, {}).get("verified", True) for f in SOAP_FIELDS}
    except Exception:
        pass

    out_dir = Path(__file__).parent / "exports"
    out_dir.mkdir(exist_ok=True)
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    path = str(out_dir / f"soap_{ts}.pdf")
    try:
        final = export_pdf(soap, flags, patient_name=patient, clinician=clinician,
                           date_str=date_str, output_path=path)
        return gr.update(value=final)
    except Exception as e:
        return gr.update(value=None)

# ── UI ───────────────────────────────────────────────────────────────────────

def build_ui():
    with gr.Blocks(title="VoiceScribe — Clinical SOAP Assistant") as demo:

        # Header
        gr.HTML("""
        <div class="vs-header">
          <h1>🩺 VoiceScribe</h1>
          <p>Voice-to-SOAP Clinical Documentation &nbsp;·&nbsp; Groq Whisper + LLaMA3 &nbsp;·&nbsp; Grounding-verified</p>
        </div>
        <div class="how-strip">
          <div class="hs"><div class="hs-num">1</div><div class="hs-text"><strong>Record Voice</strong><span>Speak your notes</span></div></div>
          <div class="hs-arrow">›</div>
          <div class="hs"><div class="hs-num">2</div><div class="hs-text"><strong>Transcribe</strong><span>AI converts to text</span></div></div>
          <div class="hs-arrow">›</div>
          <div class="hs"><div class="hs-num">3</div><div class="hs-text"><strong>Extract SOAP</strong><span>Structured note</span></div></div>
          <div class="hs-arrow">›</div>
          <div class="hs"><div class="hs-num">4</div><div class="hs-text"><strong>Verify &amp; Edit</strong><span>Review grounding</span></div></div>
          <div class="hs-arrow">›</div>
          <div class="hs"><div class="hs-num">5</div><div class="hs-text"><strong>Export PDF</strong><span>Clinical document</span></div></div>
        </div>
        """)

        _state = gr.State("{}")

        with gr.Row(equal_height=False):

            # ── Left column ──────────────────────────────────────────────
            with gr.Column(scale=5):

                gr.HTML("""<div class="card">
                  <div class="card-header">
                    <div class="card-num">1</div>
                    <div><p class="card-title">Record Your Voice Notes</p>
                    <p class="card-sub">Click the microphone to record, or drag &amp; drop an audio file</p></div>
                  </div>
                  <div class="hint">💡 Speak naturally — describe the patient's symptoms, your findings, assessment and plan as you normally would during dictation.</div>
                </div>""")

                audio_input = gr.Audio(
                    sources=["microphone", "upload"], type="filepath",
                    label="🎙 Audio Input", elem_id="audio_in")

                transcribe_btn = gr.Button(
                    "▶  Step 1: Transcribe Audio", elem_classes=["btn-p"], size="lg")

                gr.HTML("""<div class="card" style="margin-top:16px">
                  <div class="card-header">
                    <div class="card-num">2</div>
                    <div><p class="card-title">Review the Transcript</p>
                    <p class="card-sub">Check for errors — you can edit directly before extracting</p></div>
                  </div>
                  <div class="hint">✏️ Fix any mis-heard words before clicking Extract. The more accurate the transcript, the better the SOAP note.</div>
                </div>""")

                transcript_box = gr.Textbox(
                    label="Raw Transcript (editable)", lines=8,
                    placeholder="Your transcript will appear here after clicking Transcribe…",
                    elem_classes=["tx-box"], elem_id="tx_box")

                extract_btn = gr.Button(
                    "⚕  Step 2: Extract SOAP Note", elem_classes=["btn-t"], size="lg")

            # ── Right column ─────────────────────────────────────────────
            with gr.Column(scale=7):

                gr.HTML("""<div class="card">
                  <div class="card-header">
                    <div class="card-num">3</div>
                    <div><p class="card-title">SOAP Note — Review &amp; Edit</p>
                    <p class="card-sub">All fields are editable — correct anything before exporting</p></div>
                  </div>
                  <div class="hint">📋 Each field shows only what was explicitly stated in your dictation. "Not mentioned" means the AI found no content for that section — it did <strong>not</strong> guess.</div>
                </div>""")

                with gr.Row():
                    with gr.Column():
                        subj = gr.Textbox(label="S — Subjective  (Patient complaints & history)",
                                         lines=5, placeholder="Patient-reported symptoms…",
                                         elem_classes=["sf-s"], elem_id="subj")
                    with gr.Column():
                        obj = gr.Textbox(label="O — Objective  (Measurements & findings)",
                                        lines=5, placeholder="Vitals, exam results, labs…",
                                        elem_classes=["sf-o"], elem_id="obj")
                with gr.Row():
                    with gr.Column():
                        assess = gr.Textbox(label="A — Assessment  (Diagnosis / impression)",
                                           lines=5, placeholder="Clinical impression…",
                                           elem_classes=["sf-a"], elem_id="assess")
                    with gr.Column():
                        plan = gr.Textbox(label="P — Plan  (Treatment & follow-up)",
                                         lines=5, placeholder="Medications, referrals, follow-up…",
                                         elem_classes=["sf-p"], elem_id="plan")

                gr.HTML("""<div class="card" style="margin-top:4px">
                  <div class="card-header">
                    <div class="card-num">4</div>
                    <div><p class="card-title">Grounding Check — Safety Verification</p>
                    <p class="card-sub">Each field is verified against the original transcript</p></div>
                  </div>
                  <div class="hint">🔒 <strong>Verified ✓</strong> = the AI's claim was found in your actual words. &nbsp;
                  <strong>Unverified ⚠</strong> = could not be traced back — review before filing.</div>
                </div>""")

                grounding_display = gr.HTML(
                    value="<p style='color:#94a3b8;font-size:.85rem;padding:8px'>Grounding results will appear here after extraction.</p>",
                    elem_id="grounding_display")

                gr.HTML("""<div class="callout">
                  <span>🛡️</span>
                  <span><strong>Why this matters:</strong> LLMs can hallucinate medical content. 
                  The grounding check uses string matching (not a second AI) to verify every field 
                  against the transcript — so you know exactly what came from your voice vs. what the AI inferred.</span>
                </div>""")

                recheck_btn = gr.Button(
                    "🔄  Re-check Grounding (use after editing)",
                    elem_classes=["btn-r"], size="sm")

        # ── Export ───────────────────────────────────────────────────────
        gr.HTML("""<div class="export-card">
          <div class="card-header" style="border-bottom:1px solid #e2e8f0;padding-bottom:12px;margin-bottom:16px">
            <div class="card-num">5</div>
            <div><p class="card-title">Export Clinical PDF</p>
            <p class="card-sub">Fill in patient details, then click Export — a download link will appear below</p></div>
          </div>
          <div class="hint">📄 The PDF will include all four SOAP sections, grounding warnings on unverified fields, and a clinician review section.</div>
        </div>""")

        with gr.Row():
            patient_box = gr.Textbox(label="Patient Name", placeholder="e.g. John Doe",
                                     scale=3, elem_id="patient")
            clinician_box = gr.Textbox(label="Clinician Name", placeholder="e.g. Dr. Sarah Smith",
                                       scale=3, elem_id="clinician")
            date_box = gr.Textbox(label="Date", value=datetime.date.today().isoformat(),
                                  scale=2, elem_id="date")
            export_btn = gr.Button("📄  Export PDF", elem_classes=["btn-e"], scale=2, size="lg")

        pdf_output = gr.File(label="⬇ Download your SOAP note PDF", elem_id="pdf_out")

        with gr.Accordion("🔍 Developer: Raw JSON state", open=False):
            raw_json = gr.Code(label="LLM output + grounding", language="json",
                               value="{}", elem_id="raw_json")

        # ── Event wiring ─────────────────────────────────────────────────
        transcribe_btn.click(run_transcription, [audio_input], [transcript_box, raw_json])

        extract_btn.click(
            run_extraction, [transcript_box],
            [subj, obj, assess, plan, grounding_display, raw_json]
        ).then(lambda x: x, [raw_json], [_state])

        recheck_btn.click(
            recheck_grounding, [transcript_box, subj, obj, assess, plan], [grounding_display])

        export_btn.click(
            export_to_pdf,
            [subj, obj, assess, plan, _state, patient_box, clinician_box, date_box],
            [pdf_output])

    return demo


if __name__ == "__main__":
    demo = build_ui()
    demo.launch(
        server_name="0.0.0.0", server_port=7860,
        share=True, inbrowser=True,
        css=CSS,
        theme=gr.themes.Base(
            primary_hue=gr.themes.colors.blue,
            neutral_hue=gr.themes.colors.slate,
            font=[gr.themes.GoogleFont("Inter"), "sans-serif"],
        ),
    )
