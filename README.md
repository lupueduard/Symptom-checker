# Medical Symptom Checker

A Streamlit chatbot that takes symptoms, suggests possible conditions, and recommends how urgently to see a doctor. Powered by Claude (Anthropic API).

> **Not medical advice.** This is an educational/triage tool. In an emergency, call your local emergency number.

## Quick start

```powershell
# 1. Install dependencies
pip install -r requirements.txt

# 2. Configure API key
copy .env.example .env
# then edit .env and paste your ANTHROPIC_API_KEY

# 3. Run
streamlit run app.py
```

The app opens at http://localhost:8501.

## How it works

- One-file Streamlit app with a chat interface (`st.chat_input` / `st.chat_message`).
- Calls Claude with a triage-focused system prompt that asks clarifying questions, lists possible conditions, and tags every response with one of four urgency levels: `EMERGENCY`, `URGENT`, `ROUTINE`, `SELF-CARE`.
- A persistent red-flag list in the system prompt forces `EMERGENCY` for chest pain with radiation, stroke signs, anaphylaxis, severe bleeding, suicidal ideation, severe shortness of breath, infant fever, etc.
- The system prompt is marked `cache_control: ephemeral` so subsequent turns reuse the cached prefix at ~10% of input cost.
- Responses are streamed.

## Default model

`claude-sonnet-4-6` — switch to `claude-opus-4-7` in the sidebar for higher-quality reasoning.

## Limits

- Conversation lives in `st.session_state` and dies with the browser tab. No accounts, no database.
- English only. No image input (rash photos etc.).
- Not a replacement for a clinician. Not validated against any clinical decision-support standard.
