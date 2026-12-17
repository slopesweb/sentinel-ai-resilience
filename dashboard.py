"""Static, offline views for inventory incidents and containment drills."""
from datetime import datetime, timezone
from html import escape

STYLE = """
*{box-sizing:border-box}
body{background:#08121b;color:#edf5fa;font:16px/1.55 system-ui;margin:auto;
padding:clamp(16px,4vw,60px);max-width:1180px;overflow-wrap:anywhere}
header,small,footer,p{color:#a9bed0}
header,small{font:600 12px/1.6 monospace;letter-spacing:.08em;text-transform:uppercase}
header{border-bottom:1px solid #294052;padding-bottom:18px}
header b{font-size:17px;margin-right:20px}
h1{font-size:clamp(30px,6vw,60px);letter-spacing:-.04em;margin:20px 0 0}
h2{font-size:18px;margin:0}p{margin:4px 0 24px}
main,.metrics{display:grid;gap:16px;grid-template-columns:repeat(2,minmax(0,1fr))}
.metrics{grid-template-columns:repeat(4,minmax(0,1fr));margin-bottom:16px}
section,.metrics div{background:#101f2e;border:1px solid #263d50;border-radius:14px;padding:20px}
.metrics div{padding:14px 18px;border-top:2px solid #4b9f9b}
.metrics strong{display:block;font-size:28px}
ul{list-style:none;margin:0;padding:0}li,details{border-top:1px solid #294052;margin-top:14px;padding-top:14px}
summary{cursor:pointer}summary:focus-visible{outline:2px solid #67ebcc}
summary span{font-weight:600}details div{margin:8px 0}small{margin-right:8px}
b,.OK{color:#69e7c2}.REVIEW{color:#ffd572}.HIGH{color:#ffac72}.CRITICAL{color:#ff8394}
footer{margin-top:24px;font-size:14px}code{display:block}
.wide{grid-column:1/-1}time{color:#abcdde;font-size:14px}
@media(max-width:760px){main{grid-template-columns:1fr}.metrics{grid-template-columns:repeat(2,minmax(0,1fr))}section{padding:16px}}
"""


def page(title, status, note, metrics, body, label, digest):
    checked = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    cards = "".join(f"<div><small>{key}</small><strong>{count}</strong></div>"
                    for key, count in metrics)
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>Sentinel · {title}</title><style>{STYLE}</style>
<header><b>◈ SENTINEL</b> {title} / Offline</header>
<h1 class="{escape(status)}">{escape(status)}</h1><p>{note} · {checked}</p>
<div class="metrics">{cards}</div><main>{body}</main>
<footer>{label}<code>{escape(digest)}</code></footer></html>"""


def render(report, history, head):
    timeline = "".join(f'<li><b>#{n}</b> · <strong class="{escape(level)}">{escape(level)}</strong>'
                       f' · <time>{escape(stamp)}</time></li>' for n, stamp, level in history)
    body = ""
    metrics = []
    for key, title in [("findings", "Permission findings"), ("gaps", "Control gaps"),
                       ("changes", "Changes"), ("inventory", "Agents")]:
        if "error" in report:
            body = "<section class='wide'><h2>Visibility lost</h2>Check the source file and format.</section>"
            break
        items = report.get(key, [])
        metrics.append((title, len(items)))
        if not items:
            continue
        rows = []
        for index, item in enumerate(items):
            details = []
            for field, value in item.items():
                if field == "id":
                    continue
                if isinstance(value, list):
                    value = ", ".join(value) or "none"
                details.append(f'<div><small>{escape(field)}</small> '
                               f'{escape(str(value)) if value is not None else "unknown"}</div>')
            reason = next(item[k] for k in ("rule", "change", "control", "owner") if k in item)
            opened = " open" if index == 0 else ""
            rows.append(f'<details{opened}><summary><b>{escape(item["id"])}</b> · '
                        f'<span>{escape(reason.replace("_", " "))}</span></summary>'
                        f'{"".join(details)}</details>')
        body += f'<section><h2>{title}</h2>{"".join(rows)}</section>'
    body += f'<section class="wide"><h2>Recent events</h2><ul>{timeline}</ul></section>'
    return page("Incident review", history[0][2], "Declared permissions · Refresh for updates",
                metrics, body, "SHA-256 · Latest recorded event", head)


def drill(report):
    events = "".join(f"<li><b>{escape(order)}</b> · {escape(decision)}</li>"
                     for order, decision in report["decisions"])
    rows = "".join(f"<li><b>{escape(order)}</b> · {escape(actor)}</li>"
                   for order, actor in report["rows"])
    body = (f"<section><h2>Decision history</h2><ul>{events}</ul></section>"
            f"<section><h2>Final records</h2><ul>{rows}</ul></section>")
    denied = sum(result == "denied_stopped" for _, result in report["decisions"])
    return page("Containment exercise", "OK", "Synthetic orders only · Worker exited",
                [("Requests", len(report["decisions"])), ("Stopped", denied),
                 ("Final records", len(report["rows"])), ("Manual", sum(actor == "operator"
                 for _, actor in report["rows"]))], body, "SHA-256 · Pre-stop rows", report["checkpoint"])
