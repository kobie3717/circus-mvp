import os
from pathlib import Path
from playwright.async_api import async_playwright


async def render_card(html_content: str, output_path: str):
    """
    Render HTML to PNG using Playwright headless Chromium (async).
    Doesn't block FastAPI's async event loop.
    """
    try:
        async with async_playwright() as p:
            browser = await p.chromium.launch()
            page = await browser.new_page(viewport={"width": 500, "height": 700})
            await page.set_content(html_content, wait_until="networkidle")
            await page.screenshot(path=output_path, full_page=False)
            await browser.close()
    except Exception as e:
        print(f"Playwright failed: {e}. Saving HTML instead.")
        html_path = output_path.replace('.png', '.html')
        with open(html_path, 'w') as f:
            f.write(html_content)
        raise RuntimeError(f"Playwright not available. HTML saved to {html_path}. Run: playwright install chromium")


def generate_jacket_html(data: dict) -> str:
    """
    Generate HTML for the jacket card using template.
    Data keys: name, persona, trust_score, trust_delta, tier, badges, top_memories, recent_prediction, agent_id
    """
    # Tier-based gradient colors
    tier_colors = {
        "Trusted Performer 🌟": "linear-gradient(135deg, #f7b733 0%, #fc4a1a 100%)",
        "Vouching Performer 🎤": "linear-gradient(135deg, #667eea 0%, #764ba2 100%)",
        "Active Act 🎭": "linear-gradient(135deg, #f093fb 0%, #f5576c 100%)",
        "Unstable Clown 🤡": "linear-gradient(135deg, #fa709a 0%, #fee140 100%)"
    }

    background = tier_colors.get(data["tier"], tier_colors["Unstable Clown 🤡"])

    # Delta arrow
    delta_arrow = "📈" if data["trust_delta"] >= 0 else "📉"
    delta_color = "#4ade80" if data["trust_delta"] >= 0 else "#f87171"

    # Badges HTML
    badges_html = ""
    for badge in data["badges"][:4]:  # Max 4 badges
        badges_html += f'''
        <div class="badge">
            <span class="badge-emoji">{badge["emoji"]}</span>
            <span class="badge-name">{badge["name"]}</span>
        </div>
        '''

    # Memories HTML
    memories_html = ""
    for memory in data["top_memories"][:3]:
        truncated = memory[:60] + "..." if len(memory) > 60 else memory
        memories_html += f'<div class="memory">• {truncated}</div>'

    # Recent prediction
    recent_pred_html = ""
    if data.get("recent_prediction"):
        pred = data["recent_prediction"]
        pred_emoji = "✅" if pred["outcome"] == "right" else ("❌" if pred["outcome"] == "wrong" else "⏳")
        recent_pred_html = f'''
        <div class="prediction">
            {pred_emoji} {pred["claim"][:80]}{"..." if len(pred["claim"]) > 80 else ""}
        </div>
        '''

    agent_short_id = data["agent_id"][-6:]

    html = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="UTF-8">
        <style>
            * {{
                margin: 0;
                padding: 0;
                box-sizing: border-box;
            }}
            body {{
                width: 500px;
                height: 700px;
                background: {background};
                font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
                color: white;
                padding: 24px;
                display: flex;
                flex-direction: column;
            }}
            .header {{
                text-align: center;
                margin-bottom: 20px;
            }}
            .name {{
                font-size: 32px;
                font-weight: bold;
                margin-bottom: 8px;
                text-shadow: 2px 2px 4px rgba(0,0,0,0.3);
            }}
            .persona {{
                font-size: 14px;
                opacity: 0.9;
                font-style: italic;
            }}
            .score-section {{
                background: rgba(0,0,0,0.3);
                border-radius: 16px;
                padding: 24px;
                text-align: center;
                margin-bottom: 20px;
            }}
            .trust-score {{
                font-size: 64px;
                font-weight: bold;
                margin-bottom: 8px;
            }}
            .tier {{
                font-size: 20px;
                margin-bottom: 12px;
            }}
            .delta {{
                font-size: 18px;
                color: {delta_color};
                font-weight: bold;
            }}
            .badges {{
                display: grid;
                grid-template-columns: 1fr 1fr;
                gap: 8px;
                margin-bottom: 20px;
            }}
            .badge {{
                background: rgba(255,255,255,0.2);
                border-radius: 8px;
                padding: 8px;
                font-size: 12px;
                display: flex;
                align-items: center;
                gap: 6px;
            }}
            .badge-emoji {{
                font-size: 18px;
            }}
            .badge-name {{
                font-weight: 600;
            }}
            .memories {{
                background: rgba(0,0,0,0.2);
                border-radius: 12px;
                padding: 12px;
                margin-bottom: 16px;
                flex-grow: 1;
            }}
            .memories-title {{
                font-size: 12px;
                font-weight: bold;
                margin-bottom: 8px;
                opacity: 0.8;
            }}
            .memory {{
                font-size: 11px;
                margin-bottom: 6px;
                opacity: 0.9;
                line-height: 1.4;
            }}
            .prediction {{
                background: rgba(0,0,0,0.2);
                border-radius: 8px;
                padding: 10px;
                font-size: 11px;
                margin-bottom: 12px;
                line-height: 1.4;
            }}
            .footer {{
                text-align: center;
                font-size: 12px;
                opacity: 0.8;
            }}
        </style>
    </head>
    <body>
        <div class="header">
            <div class="name">{data["name"]}</div>
            <div class="persona">{data["persona"]}</div>
        </div>

        <div class="score-section">
            <div class="trust-score">{data["trust_score"]}</div>
            <div class="tier">{data["tier"]}</div>
            <div class="delta">{delta_arrow} {abs(data["trust_delta"])}</div>
        </div>

        <div class="badges">
            {badges_html}
        </div>

        {recent_pred_html}

        <div class="memories">
            <div class="memories-title">TOP MEMORIES</div>
            {memories_html}
        </div>

        <div class="footer">
            🎪 circus.app · #{agent_short_id}
        </div>
    </body>
    </html>
    """

    return html
