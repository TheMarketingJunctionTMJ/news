from __future__ import annotations

import html
import json
import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from io import BytesIO
from typing import Any, Dict, List, Optional
from urllib.parse import quote_plus

import feedparser
import pandas as pd
import requests
import streamlit as st
import trafilatura
from anthropic import Anthropic


st.set_page_config(
    page_title="NichePulse AI",
    page_icon="🧠",
    layout="wide",
    initial_sidebar_state="expanded",
)


DEFAULT_TOPICS = [
    "Funding & investment",
    "Product launches",
    "Competitor activity",
    "Regulation & policy",
    "Market trends",
    "Partnerships",
]

DEFAULT_FEEDS = [
    "https://news.google.com/rss/search?q={query}",
]

MODEL_OPTIONS = [
    "claude-3-5-sonnet-latest",
    "claude-3-7-sonnet-latest",
    "claude-sonnet-4-0",
]


@dataclass
class Article:
    title: str
    link: str
    source: str
    published: Optional[datetime]
    summary: str
    niche_score: int
    keywords_hit: List[str]
    content: str = ""
    ai_summary: str = ""
    ai_talking_points: List[str] | None = None
    ai_client_angle: str = ""


def inject_css() -> None:
    st.markdown(
        """
        <style>
        :root {
            --bg: #08111f;
            --panel: rgba(12, 20, 36, 0.78);
            --panel-border: rgba(255,255,255,0.08);
            --muted: #8ca3c7;
            --text: #f5f7fb;
            --accent: #6ea8fe;
            --accent-2: #78ffd6;
            --danger: #ff7a90;
            --chip: rgba(255,255,255,0.06);
        }
        .stApp {
            background:
                radial-gradient(circle at 20% 10%, rgba(110, 168, 254, 0.15), transparent 25%),
                radial-gradient(circle at 80% 0%, rgba(120, 255, 214, 0.12), transparent 22%),
                linear-gradient(180deg, #08111f 0%, #0b1426 40%, #09101d 100%);
            color: var(--text);
        }
        .block-container {
            padding-top: 1.2rem;
            padding-bottom: 2.5rem;
            max-width: 1400px;
        }
        .hero {
            background: linear-gradient(135deg, rgba(16,27,48,0.92), rgba(8,16,31,0.86));
            border: 1px solid var(--panel-border);
            border-radius: 28px;
            padding: 26px 28px;
            backdrop-filter: blur(14px);
            box-shadow: 0 20px 60px rgba(0,0,0,0.28);
            margin-bottom: 1rem;
        }
        .hero h1 {
            margin: 0;
            font-size: 2.15rem;
            line-height: 1.1;
            color: var(--text);
            letter-spacing: -0.03em;
        }
        .hero p {
            margin: 0.6rem 0 0 0;
            color: var(--muted);
            font-size: 1rem;
        }
        .kpi {
            background: var(--panel);
            border: 1px solid var(--panel-border);
            border-radius: 22px;
            padding: 18px 18px 14px 18px;
            min-height: 120px;
            box-shadow: inset 0 1px 0 rgba(255,255,255,0.02), 0 16px 40px rgba(0,0,0,0.15);
        }
        .kpi .label {
            color: var(--muted);
            font-size: 0.84rem;
            text-transform: uppercase;
            letter-spacing: 0.08em;
        }
        .kpi .value {
            color: var(--text);
            font-size: 2rem;
            font-weight: 700;
            margin-top: 0.3rem;
        }
        .kpi .sub {
            color: #bfd0ee;
            font-size: 0.92rem;
            margin-top: 0.3rem;
        }
        .section-title {
            font-size: 1.1rem;
            font-weight: 700;
            color: var(--text);
            margin: 0.25rem 0 0.75rem 0;
        }
        .glass-card {
            background: var(--panel);
            border: 1px solid var(--panel-border);
            border-radius: 24px;
            padding: 18px;
            margin-bottom: 14px;
            backdrop-filter: blur(12px);
            box-shadow: 0 14px 30px rgba(0,0,0,0.18);
        }
        .article-card {
            background: linear-gradient(180deg, rgba(14, 24, 44, 0.96), rgba(10, 17, 32, 0.92));
            border: 1px solid rgba(255,255,255,0.08);
            border-radius: 24px;
            padding: 18px;
            margin-bottom: 14px;
        }
        .article-title a {
            color: var(--text);
            text-decoration: none;
            font-weight: 700;
            font-size: 1.04rem;
        }
        .article-title a:hover { color: var(--accent-2); }
        .meta {
            color: var(--muted);
            font-size: 0.86rem;
            margin-top: 0.35rem;
            margin-bottom: 0.75rem;
        }
        .summary {
            color: #d8e3f8;
            line-height: 1.6;
            font-size: 0.97rem;
        }
        .chip {
            display: inline-block;
            padding: 6px 10px;
            border-radius: 999px;
            background: var(--chip);
            border: 1px solid rgba(255,255,255,0.06);
            color: #d9e7ff;
            font-size: 0.78rem;
            margin-right: 6px;
            margin-top: 6px;
        }
        .ai-panel {
            background: rgba(110, 168, 254, 0.08);
            border: 1px solid rgba(110, 168, 254, 0.18);
            border-radius: 18px;
            padding: 14px;
            margin-top: 12px;
        }
        .tiny-heading {
            color: #b8caf2;
            text-transform: uppercase;
            letter-spacing: 0.08em;
            font-size: 0.75rem;
            margin-bottom: 0.35rem;
        }
        .brief-box {
            background: linear-gradient(180deg, rgba(16, 26, 44, 0.95), rgba(10, 17, 32, 0.92));
            border: 1px solid rgba(120,255,214,0.16);
            border-radius: 22px;
            padding: 20px;
        }
        .footer-note {
            color: var(--muted);
            font-size: 0.86rem;
        }
        [data-testid="stSidebar"] {
            background: linear-gradient(180deg, rgba(9,17,31,0.98), rgba(11,18,33,0.98));
            border-right: 1px solid rgba(255,255,255,0.08);
        }
        div[data-testid="stMetric"] {
            background: transparent;
            border: none;
        }
        .stDownloadButton button, .stButton button {
            border-radius: 14px !important;
            border: 1px solid rgba(255,255,255,0.08) !important;
            background: linear-gradient(135deg, rgba(110,168,254,0.18), rgba(120,255,214,0.13)) !important;
            color: white !important;
            padding: 0.6rem 1rem !important;
        }
        .stTextInput input, .stTextArea textarea, .stMultiSelect div[data-baseweb="select"],
        .stSelectbox div[data-baseweb="select"], .stNumberInput input {
            border-radius: 14px !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def init_state() -> None:
    defaults = {
        "client_name": "Client Name",
        "niche": "B2B SaaS",
        "keywords": "B2B SaaS, vertical SaaS, SMB software, workflow automation",
        "competitors": "Competitor A, Competitor B",
        "custom_feeds": "",
        "hours_back": 72,
        "max_articles": 18,
        "model_name": MODEL_OPTIONS[0],
        "temperature": 0.2,
        "articles": [],
        "last_refresh": None,
        "briefing_markdown": "",
    }
    for key, value in defaults.items():
        st.session_state.setdefault(key, value)


def get_anthropic_client() -> Optional[Anthropic]:
    api_key = ""
    if "ANTHROPIC_API_KEY" in st.secrets:
        api_key = st.secrets["ANTHROPIC_API_KEY"]
    elif st.session_state.get("anthropic_api_key"):
        api_key = st.session_state["anthropic_api_key"]

    return Anthropic(api_key=api_key) if api_key else None


def parse_datetime(entry: Any) -> Optional[datetime]:
    parsed = getattr(entry, "published_parsed", None) or getattr(entry, "updated_parsed", None)
    if parsed:
        return datetime(*parsed[:6], tzinfo=timezone.utc)
    return None


def clean_text(text: str) -> str:
    text = html.unescape(re.sub(r"<[^>]+>", " ", text or ""))
    text = re.sub(r"\s+", " ", text).strip()
    return text


def score_article(text: str, keywords: List[str], competitors: List[str]) -> tuple[int, List[str]]:
    blob = text.lower()
    hits: List[str] = []
    score = 0
    for item in keywords + competitors:
        token = item.strip().lower()
        if token and token in blob:
            hits.append(item.strip())
            score += 2 if item in competitors else 1
    return score, hits[:8]


@st.cache_data(show_spinner=False, ttl=1800)
def fetch_feed_entries(feed_url: str) -> List[dict]:
    parsed = feedparser.parse(feed_url)
    return parsed.entries


@st.cache_data(show_spinner=False, ttl=1800)
def extract_article_content(url: str) -> str:
    downloaded = trafilatura.fetch_url(url)
    if not downloaded:
        return ""
    text = trafilatura.extract(downloaded, include_comments=False, include_tables=False)
    return clean_text(text or "")


def build_feed_urls(niche: str, keywords: List[str], competitors: List[str], custom_feeds: List[str]) -> List[str]:
    query = " OR ".join([niche] + keywords[:4] + competitors[:3]).strip()
    urls = [tpl.format(query=quote_plus(query)) for tpl in DEFAULT_FEEDS]
    urls.extend([u for u in custom_feeds if u])
    # Deduplicate while preserving order
    seen = set()
    output = []
    for url in urls:
        if url not in seen:
            output.append(url)
            seen.add(url)
    return output


def gather_articles() -> List[Article]:
    niche = st.session_state["niche"].strip()
    keywords = [k.strip() for k in st.session_state["keywords"].split(",") if k.strip()]
    competitors = [k.strip() for k in st.session_state["competitors"].split(",") if k.strip()]
    custom_feeds = [f.strip() for f in st.session_state["custom_feeds"].splitlines() if f.strip()]
    feed_urls = build_feed_urls(niche, keywords, competitors, custom_feeds)
    min_time = datetime.now(timezone.utc) - timedelta(hours=int(st.session_state["hours_back"]))

    collected: Dict[str, Article] = {}
    for feed_url in feed_urls:
        for entry in fetch_feed_entries(feed_url):
            link = entry.get("link", "")
            if not link or link in collected:
                continue
            published = parse_datetime(entry)
            if published and published < min_time:
                continue
            title = clean_text(entry.get("title", "Untitled"))
            summary = clean_text(entry.get("summary", entry.get("description", "")))
            source = clean_text(entry.get("source", {}).get("title", "")) or clean_text(getattr(entry, "source", "")) or "News Source"
            score, hits = score_article(f"{title} {summary}", keywords, competitors)
            collected[link] = Article(
                title=title,
                link=link,
                source=source,
                published=published,
                summary=summary,
                niche_score=score,
                keywords_hit=hits,
            )

    articles = sorted(
        collected.values(),
        key=lambda a: ((a.published or datetime(2000, 1, 1, tzinfo=timezone.utc)), a.niche_score),
        reverse=True,
    )
    return articles[: int(st.session_state["max_articles"])]


def call_claude(prompt: str, system: str) -> str:
    client = get_anthropic_client()
    if not client:
        raise RuntimeError("Anthropic API key not found. Add ANTHROPIC_API_KEY to Streamlit secrets or paste it in the sidebar.")

    response = client.messages.create(
        model=st.session_state["model_name"],
        max_tokens=1200,
        temperature=float(st.session_state["temperature"]),
        system=system,
        messages=[{"role": "user", "content": prompt}],
    )
    chunks = []
    for block in response.content:
        if getattr(block, "type", "") == "text":
            chunks.append(block.text)
    return "\n".join(chunks).strip()


def enrich_article_with_ai(article: Article) -> Article:
    article.content = article.content or extract_article_content(article.link) or article.summary
    prompt = f"""
Client name: {st.session_state['client_name']}
Client niche: {st.session_state['niche']}
Priority keywords: {st.session_state['keywords']}
Competitors to watch: {st.session_state['competitors']}

Analyze the article below and return valid JSON with keys:
summary, talking_points, client_angle, importance_score.
- summary: 2 concise sentences
- talking_points: list of 4 short bullet-like strings
- client_angle: one paragraph tailored to the client
- importance_score: integer 1-10

Title: {article.title}
Source: {article.source}
Published: {article.published.isoformat() if article.published else 'Unknown'}
URL: {article.link}
Article text:
{article.content[:12000]}
"""
    system = "You are a senior research strategist creating client-ready news analysis. Be specific, concise, and commercially useful. Return JSON only."
    raw = call_claude(prompt, system)
    parsed = json.loads(raw)
    article.ai_summary = parsed.get("summary", "")
    article.ai_talking_points = parsed.get("talking_points", [])
    article.ai_client_angle = parsed.get("client_angle", "")
    article.niche_score = max(article.niche_score, int(parsed.get("importance_score", article.niche_score or 1)))
    return article


def build_briefing(articles: List[Article]) -> str:
    selected = [a for a in articles if a.ai_summary][:8]
    if not selected:
        raise RuntimeError("Generate AI analysis for at least one article before building the briefing.")

    compact = []
    for a in selected:
        compact.append(
            {
                "title": a.title,
                "source": a.source,
                "published": a.published.isoformat() if a.published else "Unknown",
                "summary": a.ai_summary,
                "talking_points": a.ai_talking_points,
                "client_angle": a.ai_client_angle,
            }
        )

    prompt = f"""
Create a polished client-ready media intelligence briefing in markdown.

Client: {st.session_state['client_name']}
Niche: {st.session_state['niche']}
Competitors: {st.session_state['competitors']}
Articles analyzed:
{json.dumps(compact, indent=2)}

Structure:
# {st.session_state['client_name']} | AI Research Brief
- Executive Summary (4-6 bullets)
- Top Developments table
- Talking Points for leadership / sales / marketing
- Suggested content angles
- Watchlist / what to monitor next

Write in a premium, concise, executive style.
"""
    system = "You are an elite research director preparing a premium client briefing."
    return call_claude(prompt, system)


def render_header() -> None:
    st.markdown(
        f"""
        <div class="hero">
            <h1>NichePulse AI</h1>
            <p>Modern research intelligence for <strong>{html.escape(st.session_state['client_name'])}</strong>. Scan the niche, surface the signal, and turn raw news into client-ready talking points.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_kpis(articles: List[Article]) -> None:
    total = len(articles)
    ai_ready = len([a for a in articles if a.ai_summary])
    avg_score = round(sum(a.niche_score for a in articles) / total, 1) if total else 0
    competitor_hits = sum(1 for a in articles if any(k in [c.strip() for c in st.session_state['competitors'].split(',') if c.strip()] for k in a.keywords_hit))

    cols = st.columns(4)
    stats = [
        ("Articles Found", total, "Relevant stories in the current scan"),
        ("AI Analyzed", ai_ready, "Stories converted into talking points"),
        ("Avg. Priority", avg_score, "Signal strength across the feed"),
        ("Competitor Mentions", competitor_hits, "Stories mentioning tracked competitors"),
    ]
    for col, (label, value, sub) in zip(cols, stats):
        with col:
            st.markdown(
                f"<div class='kpi'><div class='label'>{label}</div><div class='value'>{value}</div><div class='sub'>{sub}</div></div>",
                unsafe_allow_html=True,
            )


def render_dashboard(articles: List[Article]) -> None:
    st.markdown("<div class='section-title'>Research Dashboard</div>", unsafe_allow_html=True)
    left, right = st.columns([1.4, 1])

    with left:
        if not articles:
            st.info("No articles yet. Use the sidebar and click **Refresh Intelligence**.")
        for idx, article in enumerate(articles):
            with st.container():
                chips = "".join([f"<span class='chip'>{html.escape(chip)}</span>" for chip in article.keywords_hit[:6]])
                published = article.published.astimezone().strftime("%d %b %Y • %H:%M") if article.published else "Date unavailable"
                st.markdown(
                    f"""
                    <div class='article-card'>
                        <div class='article-title'><a href='{html.escape(article.link)}' target='_blank'>{html.escape(article.title)}</a></div>
                        <div class='meta'>{html.escape(article.source)} • {published} • Priority {article.niche_score}/10</div>
                        <div class='summary'>{html.escape(article.ai_summary or article.summary or 'No summary available.')}</div>
                        <div>{chips}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
                cols = st.columns([1, 1, 1, 1.4])
                with cols[0]:
                    if st.button("Analyze with AI", key=f"analyze_{idx}"):
                        try:
                            with st.spinner("Claude is preparing the article analysis..."):
                                articles[idx] = enrich_article_with_ai(article)
                                st.session_state["articles"] = articles
                            st.rerun()
                        except Exception as exc:
                            st.error(str(exc))
                with cols[1]:
                    st.link_button("Open source", article.link, use_container_width=True)
                with cols[2]:
                    if article.content:
                        st.download_button(
                            "Download text",
                            data=article.content,
                            file_name=f"article_{idx+1}.txt",
                            use_container_width=True,
                        )
                with cols[3]:
                    if article.ai_talking_points:
                        with st.expander("View AI talking points", expanded=False):
                            st.markdown("<div class='ai-panel'>", unsafe_allow_html=True)
                            st.markdown("<div class='tiny-heading'>Talking Points</div>", unsafe_allow_html=True)
                            for point in article.ai_talking_points:
                                st.markdown(f"- {point}")
                            st.markdown("<div class='tiny-heading' style='margin-top:10px;'>Client Angle</div>", unsafe_allow_html=True)
                            st.write(article.ai_client_angle)
                            st.markdown("</div>", unsafe_allow_html=True)

    with right:
        st.markdown("<div class='glass-card'>", unsafe_allow_html=True)
        st.markdown("<div class='tiny-heading'>Current Briefing Scope</div>", unsafe_allow_html=True)
        st.write(f"**Client:** {st.session_state['client_name']}")
        st.write(f"**Niche:** {st.session_state['niche']}")
        st.write(f"**Keywords:** {st.session_state['keywords']}")
        st.write(f"**Competitors:** {st.session_state['competitors']}")
        if st.session_state["last_refresh"]:
            st.caption(f"Last refresh: {st.session_state['last_refresh']}")
        st.markdown("</div>", unsafe_allow_html=True)

        st.markdown("<div class='glass-card'>", unsafe_allow_html=True)
        st.markdown("<div class='tiny-heading'>Topic Coverage</div>", unsafe_allow_html=True)
        keyword_rows = []
        tracked = [k.strip() for k in st.session_state["keywords"].split(",") if k.strip()]
        for kw in tracked:
            keyword_rows.append({
                "Keyword": kw,
                "Mentions": sum(1 for a in articles if kw in a.keywords_hit),
            })
        if keyword_rows:
            df = pd.DataFrame(keyword_rows).sort_values("Mentions", ascending=False)
            st.dataframe(df, use_container_width=True, hide_index=True)
        else:
            st.write("Add keywords to see coverage stats.")
        st.markdown("</div>", unsafe_allow_html=True)

        st.markdown("<div class='glass-card'>", unsafe_allow_html=True)
        st.markdown("<div class='tiny-heading'>Starter Topics</div>", unsafe_allow_html=True)
        for topic in DEFAULT_TOPICS:
            st.markdown(f"<span class='chip'>{topic}</span>", unsafe_allow_html=True)
        st.markdown("</div>", unsafe_allow_html=True)


def render_article_lab(articles: List[Article]) -> None:
    st.markdown("<div class='section-title'>Article Lab</div>", unsafe_allow_html=True)
    if not articles:
        st.info("No articles available yet.")
        return
    titles = [a.title for a in articles]
    selected_title = st.selectbox("Select an article", titles)
    article = next(a for a in articles if a.title == selected_title)

    c1, c2 = st.columns([1.1, 0.9])
    with c1:
        st.markdown("<div class='brief-box'>", unsafe_allow_html=True)
        st.markdown(f"### {article.title}")
        st.caption(f"{article.source} • {article.published.strftime('%d %b %Y %H:%M UTC') if article.published else 'Date unavailable'}")
        st.write(article.ai_summary or article.summary or "No summary available.")
        if st.button("Run premium AI analysis", key="article_lab_analyze"):
            try:
                with st.spinner("Generating premium analysis..."):
                    updated = enrich_article_with_ai(article)
                    idx = articles.index(article)
                    articles[idx] = updated
                    st.session_state["articles"] = articles
                st.rerun()
            except Exception as exc:
                st.error(str(exc))
        st.markdown("</div>", unsafe_allow_html=True)
    with c2:
        st.markdown("<div class='brief-box'>", unsafe_allow_html=True)
        st.markdown("### Talking Points")
        if article.ai_talking_points:
            for point in article.ai_talking_points:
                st.markdown(f"- {point}")
            st.markdown("### Client Angle")
            st.write(article.ai_client_angle)
        else:
            st.write("Run AI analysis to generate client-ready talking points.")
        st.markdown("</div>", unsafe_allow_html=True)

    with st.expander("View extracted article text"):
        if not article.content:
            if st.button("Extract article text", key="extract_current_article"):
                with st.spinner("Extracting article content..."):
                    article.content = extract_article_content(article.link)
                    idx = articles.index(article)
                    articles[idx] = article
                    st.session_state["articles"] = articles
                st.rerun()
        st.text_area("Article text", value=article.content or "No text extracted yet.", height=300)


def render_briefing_builder(articles: List[Article]) -> None:
    st.markdown("<div class='section-title'>Briefing Builder</div>", unsafe_allow_html=True)
    col1, col2 = st.columns([0.8, 1.2])
    with col1:
        st.markdown("<div class='brief-box'>", unsafe_allow_html=True)
        st.write("Create a polished client-ready report from the articles you analyzed with Claude.")
        st.write("For best results, analyze at least 3–5 of the most important stories first.")
        if st.button("Generate client briefing", key="generate_briefing"):
            try:
                with st.spinner("Building the client briefing..."):
                    st.session_state["briefing_markdown"] = build_briefing(articles)
                st.rerun()
            except Exception as exc:
                st.error(str(exc))
        st.markdown("</div>", unsafe_allow_html=True)

    with col2:
        st.markdown("<div class='brief-box'>", unsafe_allow_html=True)
        content = st.session_state.get("briefing_markdown", "")
        if content:
            st.markdown(content)
            st.download_button(
                "Download markdown brief",
                data=content,
                file_name="client_briefing.md",
                mime="text/markdown",
            )
        else:
            st.write("Your client-ready briefing will appear here.")
        st.markdown("</div>", unsafe_allow_html=True)


def render_settings_page() -> None:
    st.markdown("<div class='section-title'>Workspace Settings</div>", unsafe_allow_html=True)
    st.markdown("<div class='glass-card'>", unsafe_allow_html=True)
    st.write("Use the sidebar to configure this workspace for each client. Streamlit secrets are recommended for production deployment.")
    st.code(
        """# .streamlit/secrets.toml\nANTHROPIC_API_KEY = \"your_key_here\"\n""",
        language="toml",
    )
    st.markdown("</div>", unsafe_allow_html=True)


def render_sidebar() -> None:
    with st.sidebar:
        st.markdown("## Configure Intelligence")
        st.text_input("Client name", key="client_name")
        st.text_input("Client niche", key="niche")
        st.text_area("Keywords to monitor", key="keywords", height=90, help="Comma-separated")
        st.text_area("Competitors / entities to track", key="competitors", height=90, help="Comma-separated")
        st.text_area("Custom RSS feeds (optional)", key="custom_feeds", height=80, help="One feed URL per line")
        st.number_input("Lookback window (hours)", key="hours_back", min_value=12, max_value=336, step=12)
        st.number_input("Max articles", key="max_articles", min_value=6, max_value=50, step=2)
        st.selectbox("Anthropic model", MODEL_OPTIONS, key="model_name")
        st.slider("Creativity", key="temperature", min_value=0.0, max_value=1.0, step=0.1)
        st.text_input("Anthropic API key (optional)", key="anthropic_api_key", type="password", help="Use this only for local testing. For deployment, put it in Streamlit secrets.")

        if st.button("Refresh Intelligence", use_container_width=True):
            with st.spinner("Scanning sources and ranking relevant stories..."):
                st.session_state["articles"] = gather_articles()
                st.session_state["last_refresh"] = datetime.now().strftime("%d %b %Y • %H:%M")
            st.rerun()

        if st.button("Analyze top 5 with AI", use_container_width=True):
            try:
                with st.spinner("Claude is analyzing the top stories..."):
                    articles = st.session_state.get("articles", []) or gather_articles()
                    top_items = articles[:5]
                    updated = []
                    for article in top_items:
                        updated.append(enrich_article_with_ai(article))
                    st.session_state["articles"] = updated + articles[5:]
                    st.session_state["last_refresh"] = datetime.now().strftime("%d %b %Y • %H:%M")
                st.rerun()
            except Exception as exc:
                st.error(str(exc))

        st.markdown("---")
        st.caption("Built for premium niche monitoring, client briefings, and fast executive insight generation.")


def main() -> None:
    inject_css()
    init_state()
    render_sidebar()
    render_header()

    articles = st.session_state.get("articles", [])
    render_kpis(articles)

    tabs = st.tabs(["Dashboard", "Article Lab", "Briefing Builder", "Settings"])
    with tabs[0]:
        render_dashboard(articles)
    with tabs[1]:
        render_article_lab(articles)
    with tabs[2]:
        render_briefing_builder(articles)
    with tabs[3]:
        render_settings_page()

    st.markdown("<div class='footer-note'>Tip: deploy to Streamlit Community Cloud, add <code>ANTHROPIC_API_KEY</code> in Secrets, and you are live.</div>", unsafe_allow_html=True)


if __name__ == "__main__":
    main()
