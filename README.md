
1️⃣ **Load setup:** Load `.env`, initialize ChatGroq for ad generation and Groq SDK for urgency scoring.

2️⃣ **Persona data:** Store audience personas by region, gender, and age.

3️⃣ **Create segment:** Build a customer segment with persona name, traits, and location hint.

4️⃣ **Build prompt:** Generate a JSON-only prompt for 3 short ad copies.

5️⃣ **Generate ads:** Use ChatGroq to create 3 ads and parse the JSON output.

6️⃣ **Evaluate ads:** Check each ad’s readability (textstat) and urgency (Groq model).

7️⃣ **Render results:** Show ads, scores, and highlight the best-performing one.

8️⃣ **Streamlit UI:** User inputs details → generate → validate → display ads neatly.