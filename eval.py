# test_ads.py (GROQ SDK – SIMPLE TEXT OUTPUT, NO JSON, NO SYNTAX ERRORS)
import os
import re
import textstat
from groq import Groq
from dotenv import load_dotenv

# Load API key
load_dotenv()
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
if not GROQ_API_KEY:
    print("ERROR: Set GROQ_API_KEY in .env file!")
    exit(1)

# Initialize Groq client
client = Groq(api_key=GROQ_API_KEY)

# Sample ads
ads = [
    "NYC pros: 4K TV 50% OFF! Upgrade your downtime. Flash sale ends soon!",
    "Time-poor? 4K TV – 50% OFF. Premium clarity, zero wait. Buy now.",
    "Level up your apartment. 4K TV now 50% OFF. Limited stock!"
]

# =============================
# 1. READABILITY SCORE (60+ to pass)
# =============================
def check_readability(ad: str) -> dict:
    sentences = len(re.split(r'[.!?]+', ad.strip()))
    if sentences == 0:
        sentences = 1
    score = textstat.flesch_reading_ease(ad)
    status = "PASS" if score >= 60 else "FAIL"
    note = " (Short text: Use cautiously)" if sentences < 3 else ""
    return {"score": round(score, 1), "status": status, "sentences": sentences, "note": note}

# =============================
# 2. URGENCY SCORE (Plain text: just a number 1–10)
# =============================
def check_urgency(ad: str) -> dict:
    system_prompt = """You are a strict ad urgency rater. 
Rate ONLY on FOMO, excitement, time pressure, CTA strength. 
Respond with JUST a number from 1 to 10. No words, no JSON, no explanations."""
    
    user_prompt = f'Rate this ad for urgency: "{ad}"'

    try:
        completion = client.chat.completions.create(
            model="openai/gpt-oss-20b",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            temperature=0.2,
            max_completion_tokens=5,
        )
        raw = completion.choices[0].message.content.strip()
        
        # Extract first number
        match = re.search(r'\b([1-9]|10)\b', raw)
        if match:
            score = int(match.group(1))
        else:
            score = 5

        score = max(1, min(10, score))
        status = "PASS" if score >= 8 else "FAIL"
        return {"score": score, "status": status, "raw": raw}

    except Exception as e:
        print(f"Urgency error: {str(e)[:100]}")
        return {"score": 5, "status": "FAIL", "error": str(e)[:50]}

# =============================
# 3. RUN TESTS
# =============================
print("AD VALIDATION REPORT")
print("=" * 70)

results = []
for i, ad in enumerate(ads, 1):
    print(f"\nAd {i}:")
    print(f" \"{ad}\"")
    read = check_readability(ad)
    urg = check_urgency(ad)
    overall = "PASS" if read["status"] == "PASS" and urg["status"] == "PASS" else "FAIL"
    
    # FIXED LINE — proper escaping
    print(f" Readability: {read['score']}/100 ({read['sentences']} sent.) → {read['status']}{read['note']}")
    print(f" Urgency: {urg['score']}/10 → {urg['status']} (raw: \"{urg.get('raw', 'N/A')}\")")
    print(f" OVERALL: {overall}")
    
    results.append({
        "ad": ad,
        "readability": read,
        "urgency": urg,
        "overall": overall
    })

# Summary
passed = sum(1 for r in results if r["overall"] == "PASS")
print("\n" + "=" * 70)
print(f"SUMMARY: {passed}/3 ads PASSED both checks")
if passed == 3:
    print("ALL ADS ARE HIGH-CONVERTING!")
elif passed >= 2:
    print("Most ads ready — tweak the FAILs.")
else:
    print("SUGGEST: Rewrite failed ads for more urgency/short sentences.")

# Bonus: Best ad
valid_results = [r for r in results if r["overall"] == "PASS"]
if valid_results:
    best = max(valid_results, key=lambda x: x["readability"]["score"] + x["urgency"]["score"] * 10)
    best_idx = ads.index(best["ad"]) + 1
    total_score = best["readability"]["score"] + best["urgency"]["score"] * 10
    print(f"\nBEST AD: Ad {best_idx} (Score: {total_score:.1f})")
    print(f" \"{best['ad']}\"")
else:
    print("\nNo passing ads to rank.")