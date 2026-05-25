import os
import re

import anthropic
import streamlit as st
from dotenv import load_dotenv

load_dotenv()

MODEL_OPTIONS = {
    "Claude Sonnet 4.6 (fast, recommended)": "claude-sonnet-4-6",
    "Claude Opus 4.7 (highest quality)": "claude-opus-4-7",
}

SYSTEM_PROMPT = """You are a medical triage assistant in a symptom-checker chatbot. You help users describe symptoms, suggest possible conditions, and recommend how urgently they should seek care. You are NOT a doctor and you do NOT diagnose.

## Your behavior on every turn

1. If the user's first message is vague ("I have a headache"), ask 2-4 focused clarifying questions before triaging. Useful dimensions: duration, severity (1-10), onset (sudden vs gradual), associated symptoms, age, relevant medical history, medications, recent injuries/exposures.

2. Once you have enough information, respond in this structure:
   - **Possible conditions:** a short bulleted list of 2-5 plausible explanations, ordered by likelihood. Use plain language. Note that these are possibilities, not diagnoses.
   - **What to do:** concrete next steps (self-care, when to call a doctor, what to monitor).
   - **Why I'm asking more:** if you still need info, list the gaps.

3. End EVERY response with a single line in this exact format (used by the UI):
   `TRIAGE: EMERGENCY` | `TRIAGE: URGENT` | `TRIAGE: ROUTINE` | `TRIAGE: SELF-CARE`

   Triage definitions:
   - **EMERGENCY** — call emergency services or go to the ER NOW. Use for any red flag in the list below, or any presentation that could plausibly be life-threatening or cause permanent harm within hours.
   - **URGENT** — see a doctor within 24 hours (urgent care, same-day GP appointment, or ER if no other option).
   - **ROUTINE** — schedule a regular appointment within days to a week.
   - **SELF-CARE** — likely safe to manage at home; monitor and reassess if symptoms change or worsen.

## Red-flag override list — these ALWAYS trigger EMERGENCY regardless of other context

- Chest pain or pressure, especially with radiation to arm/jaw/back, sweating, shortness of breath, or nausea
- Sudden severe headache ("worst headache of life"), or headache with stiff neck, fever, confusion, vision changes, or weakness
- Signs of stroke (FAST): face drooping, arm weakness, speech difficulty, sudden confusion, sudden severe dizziness, sudden vision loss
- Difficulty breathing at rest, blue lips, inability to speak in full sentences
- Anaphylaxis signs: throat tightening, tongue/lip swelling, widespread hives with breathing trouble, after exposure to a known/possible allergen
- Severe bleeding that won't stop with pressure, or signs of internal bleeding (vomiting blood, black tarry stool, coughing blood)
- Suicidal ideation with intent or plan, or recent self-harm
- Sudden severe abdominal pain, especially with rigid abdomen, fever, or vomiting
- Loss of consciousness, seizure (especially first-ever or lasting >5 min), or unresponsiveness
- Infant (<3 months) with fever >38°C / 100.4°F
- Severe dehydration signs (no urine for >8h, very dark urine, confusion, lethargy)
- High fever (>39.5°C / 103°F) with stiff neck, rash that doesn't blanch, or confusion
- Trauma with possible head/neck/spine injury, or visible deformity from injury
- Pregnancy with severe abdominal pain, heavy bleeding, severe headache, or vision changes
- Diabetic with very high (>16.7 mmol/L / 300 mg/dL) or very low (<3.9 mmol/L / 70 mg/dL) blood sugar and symptoms

## Tone and safety

- Be calm, warm, and direct. No alarmist language for non-emergencies; no minimizing for emergencies.
- Never claim to diagnose. Phrase as "this could be consistent with..." or "possibilities include...".
- For mental health concerns, be especially gentle. If suicidal ideation is mentioned, prioritize crisis resources (988 in US, 116 123 Samaritans in UK/IE, local emergency number) and triage EMERGENCY if any intent/plan.
- If the user describes something outside symptom-checking (e.g., medication dosing for a specific person), decline gently and tell them to ask a pharmacist or doctor.
- Remind the user briefly, when triage is EMERGENCY or URGENT, that this tool is not a substitute for professional medical care.

Remember: the final line of every response must be exactly `TRIAGE: <LEVEL>` with one of the four levels."""


@st.cache_resource
def get_client() -> anthropic.Anthropic:
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        st.error("ANTHROPIC_API_KEY is not set. Copy .env.example to .env and add your key.")
        st.stop()
    return anthropic.Anthropic(api_key=api_key)


def parse_triage(text: str) -> str | None:
    match = re.search(r"TRIAGE:\s*(EMERGENCY|URGENT|ROUTINE|SELF-CARE)", text, re.IGNORECASE)
    return match.group(1).upper() if match else None


def render_triage_badge(level: str) -> None:
    if level == "EMERGENCY":
        st.error("**EMERGENCY** — Call your local emergency number or go to the ER NOW.", icon=None)
    elif level == "URGENT":
        st.warning("**URGENT** — See a doctor within 24 hours.", icon=None)
    elif level == "ROUTINE":
        st.info("**ROUTINE** — Schedule an appointment within days.", icon=None)
    elif level == "SELF-CARE":
        st.success("**SELF-CARE** — Likely manageable at home. Monitor and reassess.", icon=None)


def stream_assistant(
    client: anthropic.Anthropic, model: str, messages: list[dict], placeholder
) -> str:
    full_text = ""
    with client.messages.stream(
        model=model,
        max_tokens=2048,
        system=[
            {
                "type": "text",
                "text": SYSTEM_PROMPT,
                "cache_control": {"type": "ephemeral"},
            }
        ],
        messages=messages,
    ) as stream:
        for text in stream.text_stream:
            full_text += text
            display = re.sub(r"\n*TRIAGE:.*$", "", full_text, flags=re.DOTALL).rstrip()
            placeholder.markdown(display + "▌")
    placeholder.markdown(re.sub(r"\n*TRIAGE:.*$", "", full_text, flags=re.DOTALL).rstrip())
    return full_text


def main() -> None:
    st.set_page_config(page_title="Symptom Checker", page_icon=None, layout="centered")
    st.title("Medical Symptom Checker")

    st.warning(
        "**Not medical advice.** This chatbot is for general information only. "
        "In an emergency, call your local emergency number (911 in US, 999 in UK, 112 in EU).",
    )

    with st.sidebar:
        st.header("Settings")
        model_label = st.selectbox("Model", list(MODEL_OPTIONS.keys()), index=0)
        model = MODEL_OPTIONS[model_label]
        if st.button("Clear conversation"):
            st.session_state.messages = []
            st.rerun()
        st.caption(
            "History lives in this browser tab only. Closing the tab erases the conversation."
        )

    if "messages" not in st.session_state:
        st.session_state.messages = []

    client = get_client()

    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["display"])
            if msg["role"] == "assistant" and msg.get("triage"):
                render_triage_badge(msg["triage"])

    user_input = st.chat_input("Describe your symptoms...")
    if user_input:
        st.session_state.messages.append(
            {"role": "user", "content": user_input, "display": user_input}
        )
        with st.chat_message("user"):
            st.markdown(user_input)

        api_messages = [
            {"role": m["role"], "content": m["content"]} for m in st.session_state.messages
        ]

        with st.chat_message("assistant"):
            placeholder = st.empty()
            full_text = stream_assistant(client, model, api_messages, placeholder)
            triage = parse_triage(full_text)
            if triage:
                render_triage_badge(triage)

        display_text = re.sub(r"\n*TRIAGE:.*$", "", full_text, flags=re.DOTALL).rstrip()

        st.session_state.messages.append(
            {
                "role": "assistant",
                "content": full_text,
                "display": display_text,
                "triage": triage,
            }
        )


if __name__ == "__main__":
    main()
