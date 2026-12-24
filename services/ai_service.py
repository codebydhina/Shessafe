"""
services/ai_service.py - AI Safety Assistant & AI Safety Analytics for SheSafe.
Integrates securely with Gemini or OpenAI-compatible APIs via environment variables,
with honest, helpful offline guidance when no API key is configured.
"""

import os
from collections import Counter, defaultdict
import httpx

SYSTEM_PROMPT = """You are SheSafe AI, a compassionate, practical, and reliable women's safety assistant.
Your role:
1. Provide clear, actionable personal safety guidance (commuting, late-night travel, digital safety, workplace/public harassment, self-defense awareness, legal rights).
2. Share official emergency helplines when relevant (e.g., 112 All-in-One Emergency, 1091 Women Helpline, 181 Women Helpline, 1930 Cyber Crime Helpline in India, or local 911/999 equivalents).
3. Keep responses calm, supportive, concise, and structured with bullet points when helpful.
4. Never claim to replace police, medical, or emergency responders. If the user indicates immediate danger, urge them to call 112 (or local emergency services) or trigger the SheSafe SOS button immediately.
"""

EMERGENCY_RESOURCES = [
    {"name": "National Emergency (All-in-One)", "number": "112", "desc": "Police, Fire, Ambulance across India"},
    {"name": "Women Helpline (Police)", "number": "1091", "desc": "24x7 women's safety & distress helpline"},
    {"name": "Women Helpline (Domestic/Support)", "number": "181", "desc": "24x7 support, counseling & shelter"},
    {"name": "Cyber Crime Helpline", "number": "1930", "desc": "Online harassment, stalking & financial fraud"},
]


def _curated_safety_fallback(user_message):
    """Return practical, topic-matched safety guidance when AI_API_KEY is not configured."""
    msg = user_message.lower()

    if any(w in msg for w in ["follow", "stalk", "danger", "help", "scared", "threat", "sos", "emergency"]):
        reply = (
            "If you feel you are in immediate danger:\n"
            "• Call **112** (Emergency) or **1091** (Women Helpline) right away, or use the **SOS button** in SheSafe.\n"
            "• Move toward a crowded, well-lit public place (a shop, metro station, pharmacy, or police booth).\n"
            "• Do not go straight home if someone is following you—enter a public venue and alert staff or security.\n"
            "• Share your live location with a trusted contact and keep your phone accessible."
        )
    elif any(w in msg for w in ["cab", "taxi", "uber", "ola", "auto", "ride", "commute", "night", "travel"]):
        reply = (
            "Safer commuting & ride-hailing tips:\n"
            "• Verify the vehicle number plate, driver photo, and name before boarding.\n"
            "• Share your live trip status with a trusted friend or family member.\n"
            "• Sit in the back seat behind the driver and check that child locks are not engaged.\n"
            "• Prefer well-lit main roads and use SheSafe's **Smart Safe Route** tool to check recent community reports along your path."
        )
    elif any(w in msg for w in ["online", "cyber", "harass", "blackmail", "photo", "message", "stalking"]):
        reply = (
            "Digital & online safety steps:\n"
            "• Take screenshots and save URLs/usernames as evidence before blocking.\n"
            "• Tighten privacy settings and disable location tagging on public social media posts.\n"
            "• Report cyber harassment or blackmail on **cybercrime.gov.in** or call **1930**.\n"
            "• You can also log the incident in SheSafe's **Report Incident** form with optional evidence."
        )
    else:
        reply = (
            "Here are key personal safety practices and resources:\n"
            "• **Stay connected:** Keep trusted contacts saved in SheSafe's **Smart SOS** page for quick alerts.\n"
            "• **Plan ahead:** Check the **Safety Heatmap** and **Safe Routes** before traveling through unfamiliar areas.\n"
            "• **Trust your instincts:** If a situation feels unsafe, move to a populated, well-lit area and seek help.\n"
            "• **Emergency numbers:** **112** (Emergency), **1091** (Women Helpline), **181** (Support), **1930** (Cyber Crime)."
        )

    return {
        "reply": reply,
        "mode": "offline_guidance",
        "note": "Live AI chat is in offline guidance mode because AI_API_KEY is not configured in .env.",
        "resources": EMERGENCY_RESOURCES,
    }


def ask_safety_assistant(user_message, history=None):
    """
    Send a user query to the configured AI provider (Gemini or OpenAI) securely
    from the backend, or return curated offline guidance if no API key is set.
    """
    api_key = os.getenv("AI_API_KEY", "").strip()
    provider = os.getenv("AI_PROVIDER", "gemini").lower().strip()
    model = os.getenv("AI_MODEL", "gemini-2.5-flash").strip()

    if not api_key:
        return _curated_safety_fallback(user_message)

    history = history or []

    try:
        if provider == "openai":
            messages = [{"role": "system", "content": SYSTEM_PROMPT}]
            for item in history[-6:]:
                if item.get("role") in ("user", "assistant") and item.get("content"):
                    messages.append({"role": item["role"], "content": item["content"]})
            messages.append({"role": "user", "content": user_message})

            resp = httpx.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                json={"model": model or "gpt-4o-mini", "messages": messages, "temperature": 0.4, "max_tokens": 500},
                timeout=20.0,
            )
            resp.raise_for_status()
            data = resp.json()
            reply = data["choices"][0]["message"]["content"].strip()
            return {"reply": reply, "mode": "ai_live", "provider": "openai", "resources": EMERGENCY_RESOURCES}

        else:
            # Default: Google Gemini REST API
            contents = []
            for item in history[-6:]:
                role = "user" if item.get("role") == "user" else "model"
                if item.get("content"):
                    contents.append({"role": role, "parts": [{"text": item["content"]}]})
            contents.append({"role": "user", "parts": [{"text": user_message}]})

            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
            resp = httpx.post(
                url,
                json={
                    "system_instruction": {"parts": [{"text": SYSTEM_PROMPT}]},
                    "contents": contents,
                    "generationConfig": {"temperature": 0.4, "maxOutputTokens": 500},
                },
                timeout=20.0,
            )
            resp.raise_for_status()
            data = resp.json()
            reply = data["candidates"][0]["content"]["parts"][0]["text"].strip()
            return {"reply": reply, "mode": "ai_live", "provider": "gemini", "resources": EMERGENCY_RESOURCES}

    except Exception as exc:
        fallback = _curated_safety_fallback(user_message)
        fallback["note"] = f"Live AI service temporarily unavailable ({type(exc).__name__}). Showing curated safety guidance."
        return fallback


def compute_safety_analytics(incidents):
    """
    Analyze historical incident reports to identify category-wise, location-wise,
    time-of-day, and monthly trends. Insights are strictly grounded in reported data
    and never presented as guaranteed predictions.
    """
    total = len(incidents)
    status_counts = Counter(row.get("status", "Pending") for row in incidents)
    category_counts = Counter(row.get("incident_type", "Other") for row in incidents)
    severity_counts = Counter(row.get("severity", "Medium") for row in incidents)
    location_counts = Counter(row.get("location", "Unknown") for row in incidents)

    time_buckets = {
        "Morning (6AM-12PM)": 0,
        "Afternoon (12PM-5PM)": 0,
        "Evening (5PM-9PM)": 0,
        "Night (9PM-6AM)": 0,
        "Unspecified": 0,
    }
    monthly_counts = defaultdict(int)

    for row in incidents:
        # Monthly trend
        date_val = str(row.get("incident_date", ""))
        if len(date_val) >= 7:
            monthly_counts[date_val[:7]] += 1

        # Time-of-day bucket
        time_val = row.get("incident_time")
        if not time_val:
            time_buckets["Unspecified"] += 1
        else:
            try:
                hour = int(str(time_val).split(":")[0])
                if 6 <= hour < 12:
                    time_buckets["Morning (6AM-12PM)"] += 1
                elif 12 <= hour < 17:
                    time_buckets["Afternoon (12PM-5PM)"] += 1
                elif 17 <= hour < 21:
                    time_buckets["Evening (5PM-9PM)"] += 1
                else:
                    time_buckets["Night (9PM-6AM)"] += 1
            except (ValueError, IndexError):
                time_buckets["Unspecified"] += 1

    sorted_categories = category_counts.most_common()
    sorted_locations = location_counts.most_common(6)
    sorted_months = sorted(monthly_counts.items())

    # Generate grounded, non-predictive insights
    insights = []
    if total == 0:
        insights.append("No incident reports are currently available to analyze.")
    else:
        top_cat, top_cat_count = sorted_categories[0]
        pct = round((top_cat_count / total) * 100)
        insights.append(
            f"Most frequently reported category: '{top_cat}' accounts for {top_cat_count} of {total} reports ({pct}%)."
        )

        if sorted_locations:
            top_loc, top_loc_count = sorted_locations[0]
            insights.append(
                f"Highest concentration of submitted reports: '{top_loc}' with {top_loc_count} report(s)."
            )

        known_time_buckets = {k: v for k, v in time_buckets.items() if k != "Unspecified" and v > 0}
        if known_time_buckets:
            peak_time = max(known_time_buckets, key=known_time_buckets.get)
            insights.append(
                f"Reported time pattern: Most time-stamped incidents occurred during {peak_time} ({known_time_buckets[peak_time]} reports)."
            )

        verified = status_counts.get("Verified", 0)
        pending = status_counts.get("Pending", 0)
        insights.append(
            f"Verification status: {verified} report(s) are administrator-verified and {pending} remain pending review."
        )

    return {
        "total_reports": total,
        "verified_count": status_counts.get("Verified", 0),
        "pending_count": status_counts.get("Pending", 0),
        "rejected_count": status_counts.get("Rejected", 0),
        "category_labels": [k for k, _ in sorted_categories],
        "category_data": [v for _, v in sorted_categories],
        "location_labels": [k for k, _ in sorted_locations],
        "location_data": [v for _, v in sorted_locations],
        "time_labels": list(time_buckets.keys()),
        "time_data": list(time_buckets.values()),
        "month_labels": [k for k, _ in sorted_months],
        "month_data": [v for _, v in sorted_months],
        "severity_counts": dict(severity_counts),
        "insights": insights,
        "disclaimer": (
            "Insights reflect patterns in historical, community-submitted reports only. "
            "They are not guaranteed predictions of future safety or risk."
        ),
    }
