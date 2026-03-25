# NichePulse AI — Streamlit Research Dashboard

A polished Streamlit dashboard for tracking a client's niche, discovering recent stories, and using Anthropic Claude to generate summaries, talking points, and client-ready briefings.

## Features

- Modern dashboard-first UI
- Keyword and competitor tracking
- Google News RSS search plus optional custom RSS sources
- Article extraction with `trafilatura`
- Claude-powered article analysis
- Client-ready briefing builder
- Streamlit Community Cloud friendly deployment

## Project Structure

- `app.py` — main Streamlit application
- `requirements.txt` — Python dependencies

## Local Run

```bash
pip install -r requirements.txt
streamlit run app.py
```

## Streamlit Deployment

1. Create a GitHub repo and upload these files.
2. Deploy the repo on Streamlit Community Cloud.
3. Add your Anthropic key in app secrets:

```toml
ANTHROPIC_API_KEY = "your_key_here"
```

4. Launch the app and configure:
   - client name
   - niche
   - keywords
   - competitors
   - optional RSS feeds

## Notes

- For best results, analyze at least 3–5 top stories before generating a briefing.
- RSS sources can be customized per client.
- The app uses live article extraction, so some websites may block or limit content extraction.

## Recommended Next Upgrades

- Persistent database storage
- Multi-client workspace support
- Scheduled digests via email or Slack
- Auth layer for internal teams
- Source reliability scoring
