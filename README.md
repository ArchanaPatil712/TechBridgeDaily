# TechBridgeDaily 🚀

**TechBridgeDaily** is an automated EdTech web platform that bridges the gap between university computer science syllabi and real-world industry technologies. It ingests live tech articles via RSS, uses an LLM to extract structured learning insights, and presents them alongside an interactive AI tutor (**Byte**) to help engineering students prepare for placements.

**Live Demo:** [https://techbridgedaily.onrender.com](https://techbridgedaily.onrender.com)

---

## ✨ Features

* **Automated RSS Ingestion:** Pulls the latest unread web development articles from DEV.to (`https://dev.to/feed/tag/webdev`) on a configurable daily schedule using `Flask-APScheduler`.
* **Structured AI Analysis:** Uses the Groq API (`openai/gpt-oss-20b`) with Pydantic validation to generate:
  * Concise 60-word article summaries
  * Core academic CS subject mapping
  * **Syllabus Gap** (why textbooks miss the tool) & **Placement Relevance**
  * 3 actionable **Key Takeaways**
  * Foundational 3-sentence **Tech Overview**
* **Ask Byte (AI Tutor):** Built-in Q&A chatbot powered by Groq that answers student doubts in context of the current day's technology drop.
* **On-Demand & Archived Learning:** Fetch the next unread article anytime via **FETCH NEXT TECH** and browse all previous drops in the **ARCHIVE**.
* **Dynamic Banner Fallback:** Automatically attaches article images from RSS feeds or falls back to curated tech photography matched by keyword.

---

## 🛠️ Tech Stack

* **Backend:** Python, Flask, Gunicorn, Flask-APScheduler
* **AI & Validation:** Groq API (`openai/gpt-oss-20b`), Pydantic v2
* **Data & Feed Parsing:** SQLite (`database.db`), `feedparser`, `requests`
* **Frontend:** HTML, CSS, JavaScript (Flask Jinja2 templates)
* **Deployment:** GitHub + Render

---

## 📁 Project Structure

```text
TechBridgeDaily/
├── app.py               # Flask app, RSS pipeline, Groq integration & API routes
├── requirements.txt     # Python dependencies for Render deployment
├── database.db          # Auto-generated SQLite database for news cards
└── templates/
    └── index.html       # Main dashboard, archive & Ask Byte UI
```

---

## ⚙️ Local Setup

1. **Clone the repository:**
   ```bash
   git clone [https://github.com/ArchanaPatil712/TechBridgeDaily.git](https://github.com/ArchanaPatil712/TechBridgeDaily.git)
   cd TechBridgeDaily
   ```

2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Set your Groq API key:**
   * **Windows (PowerShell):**
     ```powershell
     $env:GROQ_API_KEY="your_groq_api_key_here"
     ```
   * **macOS / Linux:**
     ```bash
     export GROQ_API_KEY="your_groq_api_key_here"
     ```

4. **Run the app:**
   ```bash
   python app.py
   ```
   Open `http://127.0.0.1:5000` in your browser. The SQLite database initializes automatically and seeds the first article on startup.

---

## 🔌 API Endpoints

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/` | Renders the dashboard with the latest tech card and archive |
| `POST` | `/run-pipeline` | Triggers RSS ingestion and processes the next unread article |
| `POST` | `/api/ask-doubt` | Sends a student question to Byte (AI Tutor) with current card context |
| `POST` | `/api/set-schedule` | Updates the daily automated ingestion time (`hour`, `minute`) |

---

## 🚀 Deployment (Render)

1. Push your repository to GitHub with `gunicorn` and `Flask-APScheduler` included in `requirements.txt`.
2. Create a **Web Service** on [Render](https://render.com) connected to the repository.
3. Add `GROQ_API_KEY` under **Environment Variables**.
4. Set the **Start Command** to:
   ```bash
   gunicorn app:app
   ```

---

## 👩‍💻 Author

**Archana Patil**  
GitHub: [@ArchanaPatil712](https://github.com/ArchanaPatil712)
