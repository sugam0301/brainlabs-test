# app.py


import streamlit as st
from langchain_groq import ChatGroq
from langchain_core.messages import HumanMessage, SystemMessage
from dotenv import load_dotenv
import os
import json
import re
from typing import Dict, List

# =============================
# 1. LOAD ENV + INIT LLM
# =============================
load_dotenv()

@st.cache_resource
def get_llm():
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        st.error("Set GROQ_API_KEY in .env file!")
        return None
    
    return ChatGroq(
        model="openai/gpt-oss-20b",
        temperature=0.8,
        max_tokens=2000,
        timeout=30,
        max_retries=2,
        model_kwargs={"response_format": {"type": "json_object"}}  # ← Enforces JSON
    )

llm = get_llm()
if not llm:
    st.stop()

# =============================
# 2. PERSONA DATABASE
# =============================
PERSONA_DB = {
    "NY": {
        "Male": {
            "18-24": {"name": "Tech-Savvy Urban Explorer", "traits": "Early adopter, social media active, values innovation"},
            "25-40": {"name": "Career-Driven Professional", "traits": "Goal-oriented, brand-conscious, time-poor"},
            "40+": {"name": "Established Family Provider", "traits": "Practical, quality-focused, loyalty-driven"}
        },
        "Female": {
            "18-24": {"name": "Style-Conscious Trendsetter", "traits": "Fashion-forward, peer-influenced, self-expressive"},
            "25-40": {"name": "Ambitious Multi-Tasker", "traits": "Efficiency-driven, self-care focused, premium seeker"},
            "40+": {"name": "Savvy Home Manager", "traits": "Budget-conscious, review-driven, reliability-focused"}
        },
        "Other": {
            "18-24": {"name": "Inclusive Urban Explorer", "traits": "Diverse, community-focused, values inclusivity"},
            "25-40": {"name": "Balanced Modern Professional", "traits": "Adaptable, values flexibility and authenticity"},
            "40+": {"name": "Wise Community Leader", "traits": "Trusts experience, community-driven, values reliability"}
        }
    },
    "CA": {
        "Male": {
            "18-24": {"name": "West Coast Innovator", "traits": "Eco-conscious, tech-enthusiast, active lifestyle"},
            "25-40": {"name": "Silicon Valley Professional", "traits": "Performance-driven, health-conscious, cutting-edge"},
            "40+": {"name": "Lifestyle Optimist", "traits": "Health-focused, experience-driven, quality of life"}
        },
        "Female": {
            "18-24": {"name": "Conscious Creator", "traits": "Purpose-driven, artistic, sustainability-focused"},
            "25-40": {"name": "Wellness-Focused Professional", "traits": "Holistic lifestyle, premium quality, eco-conscious"},
            "40+": {"name": "Experienced Curator", "traits": "Refined taste, supports local, craftsmanship-valued"}
        },
        "Other": {
            "18-24": {"name": "Inclusive Coastal Innovator", "traits": "Open-minded, creative, values sustainability"},
            "25-40": {"name": "Balanced Wellness Seeker", "traits": "Mindful, adaptable, community-oriented"},
            "40+": {"name": "Seasoned Lifestyle Advocate", "traits": "Values authenticity, experience, and balance"}
        }
    }
}

# =============================
# 3. CREATE SEGMENT
# =============================
def create_segment(region: str, gender: str, age: str) -> Dict:
    key_age = age if age != "40+" else "40+"
    persona = PERSONA_DB.get(region, {}).get(gender, {}).get(key_age, {})
    segment_id = f"{region} - {gender} - {age}"
    return {
        "segment_id": segment_id,
        "persona_name": persona.get("name", "Unknown Persona"),
        "traits": persona.get("traits", "No traits"),
        "location_hint": "NYC, urban, fast-paced" if region == "NY" else "California, sunny, lifestyle-driven"
    }

# =============================
# 4. BUILD PROMPT (LangChain Messages)
# =============================
def build_messages(segment: Dict, product: str, offer: str) -> List:
    system_prompt = f"""You are an expert Amazon Black Friday ad copywriter.
Write 3 SHORT, HIGH-CONVERTING ad copies (max 25 words each).
Tone: Urgent, exciting, benefit-focused. Use light emojis. Include the deal.
Platform: Instagram & Google Ads.
NEVER repeat phrases. Vary structure.

Audience Persona:
- Name: {segment["persona_name"]}
- Traits: {segment["traits"]}
- Location Style: {segment["location_hint"]}

Product: {product}
Deal: {offer}

IMPORTANT: Output ONLY valid JSON, nothing else. No explanations.
Format:
{{
  "ads": ["ad1", "ad2", "ad3"]
}}
"""

    return [
        SystemMessage(content=system_prompt),
        HumanMessage(content="Generate the 3 ads now in JSON format only.")
    ]

# =============================
# 5. CALL LLM + PARSE JSON (NO CACHING!)
# =============================
def generate_ads(messages) -> List[str]:
    try:
        response = llm.invoke(messages)
        content = response.content.strip()

        # Extract JSON block
        json_match = re.search(r'\{[\s\S]*\}', content)
        if json_match:
            json_str = json_match.group(0)
            data = json.loads(json_str)
            ads = data.get("ads", [])
            return [ad.strip() for ad in ads if len(ad.split()) <= 30]

        # Fallback
        try:
            data = json.loads(content)
            ads = data.get("ads", [])
            return [ad.strip() for ad in ads if len(ad.split()) <= 30]
        except:
            pass

        return [f"JSON parse failed: {content[:200]}..."]

    except Exception as e:
        return [f"LLM Error: {str(e)}"]

# =============================
# 6. RENDER OUTPUT
# =============================
def render_ads(ads: List[str], segment: Dict):
    st.subheader(f"Segment: **{segment['segment_id']}**")
    st.caption(f"*{segment['persona_name']}* – {segment['traits']}")

    total_words = 0
    for i, ad in enumerate(ads, 1):
        word_count = len(ad.split())
        total_words += word_count
        status = "Good" if word_count <= 25 else "Warning"
        st.markdown(f"**Ad {i}** | `{word_count} words` | {status}")
        st.info(ad)
        st.divider()

    avg = total_words / len(ads)
    st.metric("Avg Word Count", f"{avg:.1f}", delta="Good" if avg <= 22 else "Keep under 25")

# =============================
# 7. STREAMLIT UI
# =============================
st.set_page_config(page_title="AdBlitz AI", layout="centered")
st.title("AdBlitz AI")
st.markdown("### *Black Friday Hyper-Personalized Ad Copy Generator*")
st.caption("Powered by **LangChain + Groq (GPT-OSS-20B)** | Instant | JSON-Structured")

with st.form("ad_form"):
    col1, col2 = st.columns(2)
    with col1:
        region = st.selectbox("Region", ["NY", "CA"])
        gender = st.selectbox("Gender", ["Male", "Female", "Other"])
    with col2:
        age = st.selectbox("Age Group", ["18-24", "25-40", "40+"])
        product = st.text_input("Product", "4K TV", help="e.g., Winter Jacket, AirPods")
        offer = st.text_input("Deal", "50% OFF", help="e.g., Buy 1 Get 1, Free Gift")

    submitted = st.form_submit_button("Generate 3 Ads!", type="primary", use_container_width=True)

    if submitted:
        # === FORCE FRESH GENERATION ON INPUT CHANGE ===
        current_key = f"{region}|{gender}|{age}|{product}|{offer}"
        if 'last_key' not in st.session_state or st.session_state.last_key != current_key:
            st.session_state.last_key = current_key
            st.rerun()  # Ensures clean state
        # =============================================

        with st.spinner("Generating 3 personalized ads..."):
            segment = create_segment(region, gender, age)
            messages = build_messages(segment, product, offer)
            ads = generate_ads(messages)
            render_ads(ads, segment)

            with st.expander("View AI Prompt (Debug)"):
                st.code(messages[0].content, language="text")

# Footer
st.markdown("---")
st.markdown("**Evaluation Metrics**")
col1, col2 = st.columns(2)
with col1:
    st.info("**Quantitative**: Word count ≤ 25")
with col2:
    st.info("**Qualitative**: Excitement score (future)")

