import os
import re
import sqlite3
import feedparser
from flask import Flask, render_template, jsonify, request
from flask_apscheduler import APScheduler
from pydantic import BaseModel, Field, field_validator
from groq import Groq

app = Flask(__name__)

# --- APScheduler Background Task Setup ---
class Config:
    SCHEDULER_API_ENABLED = True

app.config.from_object(Config())
scheduler = APScheduler()
scheduler.init_app(app)
scheduler.start()

# Default daily schedule state (stored in memory)
USER_SCHEDULE = {"hour": 9, "minute": 0}  # Default 9:00 AM

# Initialize Groq Client
groq_client = Groq(api_key=os.environ.get("GROQ_API_KEY"))

DB_PATH = "database.db"

# Keyword to High-Quality Image Fallback Mapping
TECH_IMAGE_MAP = {
    "game": "https://images.unsplash.com/photo-1550745165-9bc0b252726f?auto=format&fit=crop&w=1200&q=80",
    "svg": "https://images.unsplash.com/photo-1618005182384-a83a8bd57fbe?auto=format&fit=crop&w=1200&q=80",
    "css": "https://images.unsplash.com/photo-1507238691740-187a5b1d37b8?auto=format&fit=crop&w=1200&q=80",
    "docker": "https://images.unsplash.com/photo-1607799279861-4dd421887fb3?auto=format&fit=crop&w=1200&q=80",
    "python": "https://images.unsplash.com/photo-1526379095098-d400fd0bf935?auto=format&fit=crop&w=1200&q=80",
    "ai": "https://images.unsplash.com/photo-1677442136019-21780efad99a?auto=format&fit=crop&w=1200&q=80",
    "database": "https://images.unsplash.com/photo-1544383835-bda2bc66a55d?auto=format&fit=crop&w=1200&q=80",
    "web": "https://images.unsplash.com/photo-1555066931-4365d14bab8c?auto=format&fit=crop&w=1200&q=80",
    "security": "https://images.unsplash.com/photo-1550751827-4bd374c3f58b?auto=format&fit=crop&w=1200&q=80"
}

def clean_text_field(text: str) -> str:
    """Converts snake_case or raw identifier strings into readable sentences."""
    if not text:
        return ""
    cleaned = re.sub(r'[_]+', ' ', str(text))
    cleaned = cleaned.strip()
    if cleaned:
        cleaned = cleaned[0].upper() + cleaned[1:]
    return cleaned

def resolve_tech_image(core_tech, mapped_subject):
    """Generates a dynamic banner URL based on the core technology or mapped subject."""
    text = f"{core_tech} {mapped_subject}".lower()
    for key, url in TECH_IMAGE_MAP.items():
        if key in text:
            return url
    return "https://images.unsplash.com/photo-1518770660439-4636190af475?auto=format&fit=crop&w=1200&q=80"

# ------------------------------------------------------------------
# 1. Pydantic Model
# ------------------------------------------------------------------
class NewsCardOutput(BaseModel):
    title: str = Field(description="Catchy title of the article")
    summary: str = Field(description="60-word concise summary of the specific blog post")
    mapped_subject: str = Field(description="Core academic CS subject")
    syllabus_gap: str = Field(description="Clear explanation of why standard college textbooks miss this tool.")
    placement_relevance: str = Field(description="Clear explanation of how knowing this helps in interviews.")
    key_takeaways: list[str] = Field(description="Exactly 3 actionable bullet points for students.")
    
    core_technology: str = Field(description="SPECIFIC technology/concept name.")
    tech_overview: str = Field(description="A beginner-friendly 3-sentence primer.")

    @field_validator('key_takeaways', mode='before')
    @classmethod
    def coerce_key_takeaways(cls, v):
        if isinstance(v, str):
            items = [s.strip("•- 1234567890.") for s in re.split(r'\n|\|\|\|', v) if s.strip()]
            return items if items else [v]
        return v

# ------------------------------------------------------------------
# 2. Database Setup
# ------------------------------------------------------------------
def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS news_cards (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            source_url TEXT UNIQUE,
            title TEXT,
            summary TEXT,
            mapped_subject TEXT,
            syllabus_gap TEXT,
            placement_relevance TEXT,
            key_takeaways TEXT,
            core_technology TEXT,
            tech_overview TEXT,
            image_url TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    conn.commit()
    conn.close()

init_db()

# ------------------------------------------------------------------
# 3. Pipeline Ingestion & AI Processing
# ------------------------------------------------------------------
def extract_feed_image(entry):
    if 'enclosures' in entry and entry.enclosures:
        for enc in entry.enclosures:
            if enc.get('type', '').startswith('image/'):
                return enc.get('href')
    if 'media_content' in entry and entry.media_content:
        for media in entry.media_content:
            if media.get('medium') == 'image' or media.get('type', '').startswith('image/'):
                return media.get('url')
    return None

def run_ingestion_pipeline():
    """Ingests the next unread item from the RSS feed into the database."""
    feed = feedparser.parse('https://dev.to/feed/tag/webdev')
    if not feed.entries:
        return False, "No RSS feed items found."

    conn = get_db_connection()
    cursor = conn.cursor()

    for entry in feed.entries:
        source_url = entry.link
        
        cursor.execute("SELECT id FROM news_cards WHERE source_url = ?", (source_url,))
        if cursor.fetchone():
            continue

        raw_title = entry.title
        raw_summary = entry.get('summary', '')
        rss_image = extract_feed_image(entry)

        prompt = f"""
        Analyze the following article for engineering students:
        Title: {raw_title}
        Content Snippet: {raw_summary}

        CRITICAL INSTRUCTIONS:
        - You MUST use exact snake_case JSON keys matching the schema: 'title', 'summary', 'mapped_subject', 'syllabus_gap', 'placement_relevance', 'key_takeaways', 'core_technology', 'tech_overview'.
        - 'key_takeaways' MUST be a JSON array of strings.
        - Provide detailed, plain-English sentences for 'syllabus_gap' and 'placement_relevance'.
        - 'core_technology' MUST be the specific tool or granular concept (e.g., 'Docker', 'GraphQL', 'Redux', 'Kubernetes').
        - 'tech_overview' MUST be a 3-sentence foundational primer explaining that specific technology from scratch.
        """

        try:
            chat_completion = groq_client.chat.completions.create(
                model="llama-3.3-70b-versatile",
                messages=[
                    {"role": "system", "content": "You are an expert EdTech assistant. Output strictly valid JSON matching the requested schema keys exactly."},
                    {"role": "user", "content": prompt}
                ],
                response_format={"type": "json_object", "schema": NewsCardOutput.model_json_schema()}
            )

            result = NewsCardOutput.model_validate_json(chat_completion.choices[0].message.content)

            final_image = rss_image or resolve_tech_image(result.core_technology, result.mapped_subject)

            cursor.execute('''
                INSERT INTO news_cards (source_url, title, summary, mapped_subject, syllabus_gap, placement_relevance, key_takeaways, core_technology, tech_overview, image_url)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                source_url,
                result.title,
                result.summary,
                clean_text_field(result.mapped_subject),
                clean_text_field(result.syllabus_gap),
                clean_text_field(result.placement_relevance),
                "|||".join([clean_text_field(p) for p in result.key_takeaways]),
                clean_text_field(result.core_technology),
                result.tech_overview,
                final_image
            ))
            conn.commit()
            conn.close()
            return True, f"Successfully processed: {result.title}"

        except Exception as e:
            conn.close()
            return False, f"Error processing with Groq: {str(e)}"

    conn.close()
    return False, "No new unread articles in RSS feed."

# ------------------------------------------------------------------
# 4. Automated Daily Scheduler
# ------------------------------------------------------------------
@scheduler.task('cron', id='daily_tech_job', hour=USER_SCHEDULE["hour"], minute=USER_SCHEDULE["minute"])
def scheduled_daily_ingestion():
    """Triggers automatic background ingestion every day at the user-scheduled time."""
    with app.app_context():
        success, message = run_ingestion_pipeline()
        print(f"[BACKGROUND AUTOMATION] Daily ingestion status: {success} - {message}")

# ------------------------------------------------------------------
# 5. Flask Routes
# ------------------------------------------------------------------
@app.route('/')
def index():
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Auto-seed on first startup if SQLite database is brand new
    cursor.execute("SELECT COUNT(*) FROM news_cards")
    count = cursor.fetchone()[0]
    
    if count == 0:
        run_ingestion_pipeline()
    
    # Fetch the latest card from database
    cursor.execute("SELECT * FROM news_cards ORDER BY id DESC LIMIT 1")
    latest = cursor.fetchone()
    
    cursor.execute("SELECT * FROM news_cards ORDER BY id DESC")
    all_cards = cursor.fetchall()
    
    conn.close()

    def format_card(row):
        if not row:
            return None
        core_tech = clean_text_field(row["core_technology"] or "")
        mapped_subj = clean_text_field(row["mapped_subject"] or "")
        img_url = row["image_url"] if "image_url" in row.keys() and row["image_url"] else resolve_tech_image(core_tech, mapped_subj)

        return {
            "id": row["id"],
            "source_url": row["source_url"],
            "title": row["title"],
            "summary": row["summary"],
            "mapped_subject": mapped_subj,
            "syllabus_gap": clean_text_field(row["syllabus_gap"]),
            "placement_relevance": clean_text_field(row["placement_relevance"]),
            "key_takeaways": [clean_text_field(p) for p in row["key_takeaways"].split("|||")] if row["key_takeaways"] else [],
            "core_technology": core_tech,
            "tech_overview": row["tech_overview"],
            "image_url": img_url
        }

    return render_template('index.html', 
                            today_card=format_card(latest), 
                            history_cards=[format_card(c) for c in all_cards])

@app.route('/run-pipeline', methods=['POST'])
def trigger_pipeline():
    success, message = run_ingestion_pipeline()
    return jsonify({"success": success, "message": message})

@app.route('/api/set-schedule', methods=['POST'])
def set_schedule():
    """Allows students to dynamically configure their daily pop-up drop time."""
    data = request.json or {}
    hour = int(data.get("hour", 9))
    minute = int(data.get("minute", 0))

    USER_SCHEDULE["hour"] = hour
    USER_SCHEDULE["minute"] = minute

    # Update cron trigger dynamically
    try:
        scheduler.modify_job('daily_tech_job', trigger='cron', hour=hour, minute=minute)
    except Exception:
        pass

    return jsonify({"success": True, "message": f"Daily automated drop scheduled for {hour:02d}:{minute:02d}"})

# ------------------------------------------------------------------
# 6. AI Chatbot / Doubt Resolution Endpoint ("Ask Byte")
# ------------------------------------------------------------------
@app.route('/api/ask-doubt', methods=['POST'])
def ask_doubt():
    """Handles real-time doubt resolution queries sent from the frontend chat interface."""
    try:
        data = request.get_json() or {}
        user_question = data.get('question', '').strip()

        if not user_question:
            return jsonify({'answer': 'Please provide a valid question.'}), 400

        # Optional context: pass the active technology title if available
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT core_technology, summary FROM news_cards ORDER BY id DESC LIMIT 1")
        latest = cursor.fetchone()
        conn.close()

        context_str = ""
        if latest:
            context_str = f" The student is currently studying today's tech drop: '{latest['core_technology']}'."

        completion = groq_client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are Byte, an encouraging and intelligent AI tutor for computer science "
                        "undergraduate students. Answer doubts in a clear, concise, and friendly manner. "
                        f"Keep responses easy to read and under 3-4 sentences.{context_str}"
                    )
                },
                {
                    "role": "user",
                    "content": user_question
                }
            ],
            max_tokens=300
        )

        ai_response = completion.choices[0].message.content
        return jsonify({'answer': ai_response})

    except Exception as e:
        print(f"[CHATBOT ERROR] {str(e)}")
        return jsonify({'answer': 'Sorry, I ran into an issue answering your question right now. Please try again.'}), 500

if __name__ == '__main__':
    app.run(debug=True)