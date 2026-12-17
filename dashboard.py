"""Self-contained local status view."""
from datetime import datetime, timezone
from html import escape


def render(report, history, head):
    current = history[0][2]
    timeline = "".join(f'<li><b>#{n}</b> {escape(stamp)} <strong class="{escape(level)}">'
                       f'{escape(level)}</strong></li>' for n, stamp, level in history)
    blocks = []
    for key, title in [("findings", "Permission findings"), ("gaps", "Control gaps"),
                       ("changes", "Changes since last valid inventory"), ("inventory", "Agents")]:
        items = report.get(key, [])
        rows = []
        for item in items:
            details = []
            for field, value in item.items():
                if field == "id":
                    continue
                if isinstance(value, list):
                    value = ", ".join(value) or "none"
                details.append(f'<div><small>{escape(field)}</small> '
                               f'{escape(str(value)) if value is not None else "unknown"}</div>')
            rows.append(f'<li><b>{escape(item["id"])}</b>{"".join(details)}</li>')
        blocks.append(f'<section><h2>{title} · {len(items)}</h2><ul>{"".join(rows)}</ul></section>')
    body = "".join(blocks)
    if "error" in report:
        body = "<section><h2>Visibility lost</h2>Check the source file and its format.</section>"
    checked = datetime.now(timezone.utc).isoformat(timespec="seconds")
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>Sentinel · Inventory watch</title>
<style>
*{{box-sizing:border-box}}body{{background:#09121d;color:#e7f3ff;font:16px/1.55 system-ui;
margin:auto;padding:4vw;max-width:1120px;overflow-wrap:anywhere}}
header,footer,small,p{{color:#a6bcd1}}header,small{{text-transform:uppercase;letter-spacing:.09em}}
h1{{font-size:clamp(30px,6vw,58px);margin:.25em 0}}h2{{font-size:18px;margin:0}}
main{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(360px,100%),1fr));gap:16px}}
section{{background:#111f30;border:1px solid #263b50;border-radius:14px;padding:20px}}
ul{{list-style:none;margin:0;padding:0}}li{{border-top:1px solid #263b50;margin-top:12px;padding-top:12px}}
b,.OK{{color:#69e7c2}}.REVIEW{{color:#ffd572}}.HIGH{{color:#ffac72}}.CRITICAL{{color:#ff8394}}
footer{{margin-top:20px}}strong{{float:right}}code{{display:block}}
</style><header>Sentinel / S002 · Offline</header>
<h1 class="{escape(current)}">{escape(current)}</h1>
<p>Checked {checked} · Self-reported access · Refresh to see the latest check</p>
<main>{body}<section><h2>Recent events</h2><ul>{timeline}</ul></section></main>
<footer>SHA-256 · Latest recorded event<code>{escape(head)}</code></footer></html>"""
