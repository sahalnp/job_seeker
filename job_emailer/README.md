# Automated Job Application Emailer & Nightly Discovery

Discovers matching software/AI jobs, generates a tailored 1-page CV PDF matching your exact CV template and section order for each job description, and sends tailored application emails via Gmail SMTP.

## Required & Optional `.env` Keys

Add these to `solinify-whatsapp-crm-BackEnd/.env` (or `job_emailer/.env`):

```env
# Required for sending via Gmail
GMAIL=npmuhammedsahal@gmail.com
GMAIL_APP_PASSWORD=xxxx xxxx xxxx xxxx

# Optional (for AI-powered CV & bullet tailoring; falls back to keyword tailoring if omitted)
OPENAI_API_KEY=sk-...
# or
GEMINI_API_KEY=...

# Optional (for Google Jobs / LinkedIn / Indeed / Naukri aggregation via RapidAPI JSearch)
JSEARCH_API_KEY=...
```

## Usage

1. **Discover jobs** (from Remotive, Arbeitnow, and JSearch if `JSEARCH_API_KEY` is set):
   ```bash
   python3 job_finder.py
   ```
2. **Dry-run preview** (generates tailored CVs in `generated_cvs/` and prints emails without sending):
   ```bash
   python3 emailer.py
   ```
3. **Send applications**:
   ```bash
   python3 emailer.py --send --delay 15
   ```

## Nightly Cron Setup (Local Linux or AWS EC2)

Run every night at 11:30 PM:
```bash
crontab -e
```
Add:
```cron
30 23 * * * /bin/bash "/path/to/job_emailer/run_nightly.sh"
```

### AWS Hosting Checklist
- Keep the EC2 instance running 24/7 (or trigger via AWS EventBridge).
- Install `python3`, `python3-requests`, `python3-bs4`, and `google-chrome-stable` (or `chromium`) for HTML-to-PDF CV generation.
- Copy `.env` with `GMAIL`, `GMAIL_APP_PASSWORD`, and optional `OPENAI_API_KEY` / `GEMINI_API_KEY` / `JSEARCH_API_KEY`.
