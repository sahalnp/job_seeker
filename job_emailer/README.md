# Automated Job Application Emailer & Discovery (Linux, macOS, Windows)

Cross-platform Python automation that discovers matching software/AI jobs, generates a tailored 1-page CV PDF matching your exact CV layout for each job description, and sends tailored application emails via Gmail SMTP.

## Requirements
- Python 3.12+ (`pip install requests beautifulsoup4`)
- Google Chrome, Chromium, or Microsoft Edge (for HTML → PDF CV rendering; optionally set `CHROME_PATH` in `.env`)

## `.env` Configuration

Create `job_emailer/.env`:

```env
# Required for sending via Gmail
GMAIL=your_email@gmail.com
GMAIL_APP_PASSWORD=xxxx xxxx xxxx xxxx

# Optional AI CV tailoring (pick any one)
GROQ_API_KEY=gsk_...
OPENAI_API_KEY=sk-...
GEMINI_API_KEY=...

# Optional Google Search / Aggregator job discovery
SERPER_API_KEY=...
JSEARCH_API_KEY=...
```

## Usage (Any OS)

1. **Run once (discover + preview without sending):**
   ```bash
   python run_automation.py --dry-run
   ```
2. **Run once (discover + tailor CVs + send up to 25 + notify):**
   ```bash
   python run_automation.py
   ```
3. **Auto-install daily schedule (auto-detects Linux, macOS, or Windows):**
   ```bash
   python setup_schedule.py --os auto --times 10:00,22:00
   ```
   Or pick an OS explicitly (`--os linux`, `--os macos`, `--os windows`) or preview with `--print-only`:
   - **Linux / macOS:** Installs a `crontab` entry.
   - **Windows:** Creates Windows Task Scheduler tasks (`JobEmailer_1`, `JobEmailer_2`).
