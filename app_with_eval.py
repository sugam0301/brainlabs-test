# app.py
import streamlit as st
from langchain_groq import ChatGroq
from langchain_core.messages import HumanMessage, SystemMessage
from dotenv import load_dotenv
import os
import json
import re
from typing import Dict, List
import textstat
from groq import Groq

# =============================
# 1. LOAD ENV + INIT LLMs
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
        model_kwargs={"response_format": {"type": "json_object"}}
    )

@st.cache_resource
def get_groq_client():
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        st.error("Set GROQ_API_KEY in .env file!")
        return None
    return Groq(api_key=api_key)

llm = get_llm()
client = get_groq_client()
if not llm or not client:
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
# 4. BUILD PROMPT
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
IMPORTANT: Output ONLY valid JSON, nothing else.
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
# 5. GENERATE ADS
# =============================
def generate_ads(messages) -> List[str]:
    try:
        response = llm.invoke(messages)
        content = response.content.strip()
        json_match = re.search(r'\{[\s\S]*\}', content)
        if json_match:
            data = json.loads(json_match.group(0))
        else:
            data = json.loads(content)
        ads = data.get("ads", [])
        return [ad.strip() for ad in ads if len(ad.split()) <= 30]
    except Exception as e:
        return [f"JSON parse failed: {str(e)}"]

# =============================
# 6. EVALUATION: READABILITY
# =============================
def check_readability(ad: str) -> dict:
    sentences = len(re.split(r'[.!?]+', ad.strip()))
    if sentences == 0:
        sentences = 1
    score = textstat.flesch_reading_ease(ad)
    status = "PASS" if score >= 60 else "FAIL"
    note = " (Short text)" if sentences < 3 else ""
    return {"score": round(score, 1), "status": status, "sentences": sentences, "note": note}

# =============================
# 7. EVALUATION: URGENCY (Groq SDK)
# =============================
def check_urgency(ad: str) -> dict:
    system_prompt = """You are an ad urgency rater. 
Rate ONLY on FOMO, excitement, time pressure, CTA strength. 
Respond with JUST a number from 1 to 10. No words, no JSON."""
    user_prompt = f'Rate this ad for urgency: "{ad}"'

    try:
        completion = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            temperature=0.2,
            max_completion_tokens=5,
        )
        raw = completion.choices[0].message.content.strip()
        match = re.search(r'\b([1-9]|10)\b', raw)
        score = int(match.group(1)) if match else 5
        score = max(1, min(10, score))
        status = "PASS" if score >= 8 else "FAIL"
        return {"score": score, "status": status, "raw": raw}
    except Exception as e:
        return {"score": 5, "status": "FAIL", "error": str(e)[:50]}

# =============================
# 8. RENDER ADS + EVALUATION
# =============================
def render_ads(ads: List[str], segment: Dict):
    st.subheader(f"Segment: **{segment['segment_id']}**")
    st.caption(f"*{segment['persona_name']}* – {segment['traits']}")

    results = []
    total_words = 0

    for i, ad in enumerate(ads, 1):
        word_count = len(ad.split())
        total_words += word_count
        read = check_readability(ad)
        urg = check_urgency(ad)
        overall = "PASS" if read["status"] == "PASS" and urg["status"] == "PASS" and word_count <= 25 else "FAIL"

        with st.expander(f"Ad {i} | `{word_count} words` | **{overall}**", expanded=True):
            st.info(ad)
            col1, col2 = st.columns(2)
            with col1:
                st.metric("Readability", f"{read['score']}", delta=read['status'])
                st.caption(f"{read['sentences']} sentence{'' if read['sentences']==1 else 's'}{read['note']}")
            with col2:
                st.metric("Urgency", f"{urg['score']}/10", delta=urg['status'])
                if 'raw' in urg:
                    st.caption(f"Raw: `{urg['raw']}`")

        results.append({
            "ad": ad,
            "word_count": word_count,
            "readability": read,
            "urgency": urg,
            "overall": overall
        })

    # Summary
    passed = sum(1 for r in results if r["overall"] == "PASS")
    avg_words = total_words / len(ads)
    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("Avg Word Count", f"{avg_words:.1f}", delta="Good" if avg_words <= 22 else "Keep ≤25")
    with col2:
        st.metric("Passed Ads", f"{passed}/3", delta="Good" if passed == 3 else "Improve")
    with col3:
        if passed == 3:
            st.success("ALL ADS HIGH-CONVERTING!")
        elif passed >= 2:
            st.warning("Most ready — tweak fails")
        else:
            st.error("Rewrite for urgency & clarity")

    # Best Ad
    valid = [r for r in results if r["overall"] == "PASS"]
    if valid:
        best = max(valid, key=lambda x: x["readability"]["score"] + x["urgency"]["score"] * 10)
        best_idx = ads.index(best["ad"]) + 1
        score = best["readability"]["score"] + best["urgency"]["score"] * 10
        st.success(f"**BEST AD: Ad {best_idx}** (Score: {score:.0f})")
        st.code(best["ad"], language="text")

# =============================
# 9. STREAMLIT UI
# =============================
st.set_page_config(page_title="AdBlitz AI", layout="centered")
st.title("AdBlitz AI")
st.markdown("### *Black Friday Hyper-Personalized Ad Copy Generator + Validator*")
st.caption("Powered by **LangChain + Groq** | JSON-Structured | Real-Time Scoring")

with st.form("ad_form"):
    col1, col2 = st.columns(2)
    with col1:
        region = st.selectbox("Region", ["NY", "CA"])
        gender = st.selectbox("Gender", ["Male", "Female", "Other"])
    with col2:
        age = st.selectbox("Age Group", ["18-24", "25-40", "40+"])
        product = st.text_input("Product", "4K TV", help="e.g., Winter Jacket, AirPods")
        offer = st.text_input("Deal", "50% OFF", help="e.g., Buy 1 Get 1, Free Gift")

    submitted = st.form_submit_button("Generate & Evaluate 3 Ads!", type="primary", use_container_width=True)

    if submitted:
        current_key = f"{region}|{gender}|{age}|{product}|{offer}"
        if 'last_key' not in st.session_state or st.session_state.last_key != current_key:
            st.session_state.last_key = current_key
            st.rerun()

        with st.spinner("Generating + validating ads..."):
            segment = create_segment(region, gender, age)
            messages = build_messages(segment, product, offer)
            ads = generate_ads(messages)
            if ads and not ads[0].startswith("JSON parse failed"):
                render_ads(ads, segment)
            else:
                st.error("Failed to generate valid ads. Try again.")
                if ads:
                    st.code(ads[0])

            with st.expander("View AI Prompt (Debug)"):
                st.code(messages[0].content, language="text")

# Footer
st.markdown("---")
st.markdown("**Evaluation Metrics**")
col1, col2 = st.columns(2)
with col1:
    st.info("**Quantitative**: ≤25 words, Readability ≥60")
with col2:
    st.info("**Qualitative**: Urgency ≥8/10 (FOMO + CTA)")

st.markdown("*Built with ❤️ using Groq, LangChain, Streamlit & textstat*")