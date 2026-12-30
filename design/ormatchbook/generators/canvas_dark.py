import json, os, html
OUT = "/home/claude/mb-design/project"
FONT_B = "/_blob/aabcd1dcb3910e23fed7ce41cb67a743"; FONT_BI = "/_blob/658bbe5242899959105f7269c817ae5e"; FONT_P = "/_blob/d0692e89e23f2cadc7e449781238be1f"
DARK = dict(bg="#16131f", panel="#211d2e", line="#443c55", low="#2e283e", text="#fbf7ff", muted="#c4bcd4", link="#c4b4ff", action="#ffb272", onAction="#28182b", chosen="#40335d", alt="#372f4c", warn="#ffc08a", tint="#372937", border="#988dab", loss="#ffabb8", focus="#ffe264", backdrop="rgba(11,8,24,.74)")
LIGHT = dict(bg="#f5efe7", panel="#fffcf7", line="#d8cfc6", low="#ede7e0", text="#201931", muted="#544d64", link="#50369c", action="#8f3612", onAction="#fff8ef", chosen="#e6defb", alt="#eee8ff", warn="#84310e", tint="#ffe9d4", border="#756b80", loss="#952042", focus="#1431ce", backdrop="rgba(32,25,49,.55)")
MARK = ('<svg width="30" height="30" viewBox="0 0 44 44" aria-hidden="true"><g fill="none" stroke="{action}" stroke-width="3.2"><circle cx="25" cy="23" r="15.5" fill="{action}"></circle><path d="M1 34h9M4 26h3M1 18h7M8 10h5"></path><path stroke="{onAction}" d="M16 9q17 19-1 27M34 10q-17 13 0 26" transform="rotate(40 25 23)"></path></g></svg>')
I_EDIT = '<svg aria-hidden="true" viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.8"><path d="M4 16 16 4l4 4L8 20l-5 1z M14 6l4 4"></path></svg>'
I_PLUS = '<svg aria-hidden="true" viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.8"><path d="M12 4v16M4 12h16"></path></svg>'
I_GO = '<svg aria-hidden="true" viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.8"><path d="M9 5l7 7-7 7"></path></svg>'

def head(title, c, w, h, fluid=False):
    root = (f"min-height: {h}px; display: flex; flex-direction: column;" if fluid else f"width: {w}px; height: {h}px; box-sizing: border-box; display: flex; flex-direction: column; position: relative; overflow: hidden;")
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>{html.escape(title)}</title>
<script src="./support.js"></script>
</head>
<body>
<x-dc>
<helmet>
<style>
@font-face {{ font-family: 'Barlow Condensed'; font-weight: 800; src: url('{FONT_B}') format('woff2'); }}
@font-face {{ font-family: 'Barlow Condensed'; font-weight: 800; font-style: italic; src: url('{FONT_BI}') format('woff2'); }}
@font-face {{ font-family: 'IBM Plex Sans'; font-weight: 100 700; src: url('{FONT_P}') format('woff2'); }}
body {{ margin: 0; font-family: 'IBM Plex Sans', system-ui, sans-serif; color: {c['text']}; background: {c['bg']}; font-variant-numeric: tabular-nums; }}
a {{ color: {c['link']}; }} a:hover {{ color: {c['text']}; }}
input, select, button {{ font: inherit; }}
.t {{ width: 100%; border-collapse: separate; border-spacing: 0; overflow: clip; table-layout: fixed; }}
.t th, .t td {{ vertical-align: middle; text-align: left; padding: 0 10px; }}
.fld {{ height: 46px; padding: 0 12px; border: 1px solid {c['border']}; border-radius: 5px; background: {c['bg']}; color: {c['text']}; font-size: 16px; box-sizing: border-box; width: 100%; }}
.lbl {{ font-size: 15px; font-weight: 600; }}
.help {{ font-size: 14px; line-height: 1.4; color: {c['muted']}; }}
sup {{ font-size: 10px; line-height: 0; vertical-align: super; margin-left: 1px; font-weight: 500; color: {c['muted']}; }}
</style>
</helmet>
<div style="{root} background: {c['bg']};">
"""
def tail(w, h):
    return f"""</div>
</x-dc>
<script type="text/x-dc" data-dc-script data-props='{{"$preview":{{"width":{w},"height":{h}}}}}'>
class Component extends DCLogic {{
  renderVals() {{ return {{}}; }}
}}
</script>
</body>
</html>
"""
def topbar(c, current="Matches", wide=False):
    pad = "0 32px" if wide else "0 14px"; inner = 'max-width: 1120px; margin: 0 auto; width: 100%;' if wide else ''
    def nav(name, href):
        on = name == current
        return f'<a href="{href}" style="display: inline-flex; align-items: center; min-height: 44px; padding: 0 10px; text-decoration: {"underline" if on else "none"}; text-decoration-color: {c["link"]}; text-underline-offset: 7px; text-decoration-thickness: 2px; color: {c["text"] if on else c["muted"]}; font-size: 16px; font-weight: {600 if on else 500};">{name}</a>'
    return (f'<div style="background: {c["panel"]}; border-bottom: 1px solid {c["line"]}; padding: {pad};"><div style="{inner} min-height: 56px; display: flex; align-items: center; justify-content: space-between; gap: 8px;">'
            f'<a href="Main.dc.html" style="display: flex; align-items: center; gap: 6px; font-family: \'Barlow Condensed\', sans-serif; font-style: italic; font-weight: 800; font-size: 24px; text-transform: uppercase; letter-spacing: .01em; color: {c["text"]}; text-decoration: none;">{MARK.format(**c)}ORMatchbook</a>'
            f'<nav style="display: flex; align-items: center; gap: 2px;">{nav("Matches", "Matches.dc.html")}{nav("Roster", "Roster.dc.html")}{nav("Pilot", "Admin.dc.html") if wide else ""}'
            f'<button type="button" aria-label="Options" style="min-width: 44px; min-height: 44px; border: 0; background: none; color: {c["muted"]}; font-size: 14px; letter-spacing: 2px; cursor: pointer;">•••</button></nav></div></div>')

def abbr(c, s, big=False):
    if big: return f'<span style="display: inline-flex; align-items: center; justify-content: center; width: 44px; height: 44px; border-radius: 4px; background: {c["alt"]}; font-size: 14px; font-weight: 800; letter-spacing: .04em;">{s}</span>'
    return f'<span style="flex: none; min-width: 34px; height: 22px; padding: 0 6px; display: inline-flex; align-items: center; justify-content: center; border-radius: 4px; background: {c["alt"]}; color: {c["text"]}; font-size: 11px; font-weight: 700; letter-spacing: .04em;">{s}</span>'

def total(c, a, b, home, ha, opp, oa, meta, wide=False):
    size = 48 if wide else 38; tsize = 20 if wide else 15
    return (f'<div style="text-align: center; padding: {"20px 0 14px" if wide else "14px 14px 10px"};">'
            f'<h1 style="margin: 0; display: grid; grid-template-columns: 1fr auto 1fr; gap: 14px; align-items: center; font-size: {tsize}px; font-weight: 600; letter-spacing: -.02em; line-height: 1.15;">'
            f'<span style="display: flex; flex-direction: column; align-items: center; gap: 6px;">{abbr(c, ha, True)}<span>{home}</span></span>'
            f'<strong style="font-family: \'Barlow Condensed\', sans-serif; font-weight: 800; font-size: {size}px; line-height: 1; color: {c["muted"]}; display: flex; gap: .2em; align-items: center;"><span style="color: {c["link"]};">{a}</span>–<span style="color: {c["action"]};">{b}</span></strong>'
            f'<span style="display: flex; flex-direction: column; align-items: center; gap: 6px;">{abbr(c, oa, True)}<span>{opp}</span></span></h1>'
            f'<p style="margin: 8px 0 0; font-size: 14px; color: {c["muted"]};">{meta}</p></div>')

def section(c, name, count=None):
    return (f'<h2 style="margin: 0 0 10px; font-family: \'Barlow Condensed\', sans-serif; font-weight: 800; font-size: 22px; line-height: 1; text-transform: uppercase; letter-spacing: .02em;">{name}'
            f'<span style="display: block; width: 48px; height: 3px; margin-top: 6px; background: {c["action"]};"></span></h2>')

def flight(c, section_name, pos, r, ha, oa, editable=True):
    """r: dict(a,b,win,sets,tb,status)"""
    doubles = section_name == "Doubles"
    missing = (not r["a"]) or (not r["win"])
    nsets = max(len(r["sets"]), 2)
    status = r.get("status") or ("Final" if r["win"] else ("In progress" if r["a"] else ""))
    border = c["warn"] if missing else c["line"]
    headbar = f'box-shadow: inset 3px 0 {c["warn"]};' if missing else ''
    setw = 40
    h = (f'<div style="background: {c["panel"]}; border: 1px solid {border}; border-radius: 7px; overflow: clip;"><table class="t" style="table-layout: auto;">'
         f'<thead><tr><th scope="col" colspan="{nsets + 2}" style="height: 34px; background: {c["low"]}; font-size: 13px; font-weight: 600; text-transform: uppercase; letter-spacing: .04em; {headbar}">No. {pos} {section_name}</th></tr>'
         f'<tr><th scope="col" style="height: 30px; border-bottom: 1px solid {c["line"]}; font-size: 14px; font-weight: 600;">{status or "<br>"}</th>'
         + ''.join(f'<th scope="col" style="width: {setw}px; min-width: {setw}px; text-align: center; border-bottom: 1px solid {c["line"]}; font-size: 13px; font-weight: 500; color: {c["muted"]}; padding: 0;">{n+1}</th>' for n in range(nsets))
         + f'<th scope="col" style="width: 44px; min-width: 44px; border-bottom: 1px solid {c["line"]}; padding: 0;"><br></th></tr></thead><tbody>')
    for k in (0, 1):
        won = r["win"] == ("L" if k else "W")
        name = r["b"] if k else r["a"]
        blank = "Opponent pending" if k else ("Add pair" if doubles else "Add player")
        nm = html.escape(name) if name else f'<span style="color: {c["warn"]}; font-weight: 600;">{blank}</span>'
        bg = f'background: {c["chosen"]};' if won else ''
        top = f'border-top: 1px solid {c["line"]};' if k else ''
        tri = f'<span aria-hidden="true" style="flex: none; width: 0; height: 0; border-top: 5px solid transparent; border-bottom: 5px solid transparent; border-left: 6px solid {c["link"] if won else "transparent"};"></span>'
        cells = ''
        for n in range(nsets):
            s = r["sets"][n] if n < len(r["sets"]) else None
            if not s: cells += f'<td style="width: {setw}px; min-width: {setw}px; text-align: center; height: 42px; {bg} {top} padding: 0;"><br></td>'; continue
            v, o = s[k], s[1 - k]
            tb = r.get("tb", {}).get(n)
            if v == "UF": txt = f'<span style="font-size: 12px; font-weight: 600; color: {c["muted"]};">UF</span>'
            else:
                sup = '' if tb is None else f'<sup>{max(7, tb + 2) if v > o else tb}</sup>'
                txt = f'{v}{sup}'
            cells += f'<td style="width: {setw}px; min-width: {setw}px; text-align: center; height: 42px; font-size: 15px; font-weight: {650 if won else 450}; {bg} {top} padding: 0;">{txt}</td>'
        icon = (I_PLUS if missing else I_EDIT) if editable else I_GO
        tool = (f'<td style="width: 44px; height: 42px; {bg} {top} padding: 0 2px 0 0; text-align: right;"><button type="button" aria-label="{"Add" if missing else ("Edit" if editable else "View")} No. {pos} {section_name.lower()}" style="width: 36px; height: 36px; border: 0; border-radius: 4px; background: none; color: {c["warn"] if missing else c["muted"]}; cursor: pointer;">{icon}</button></td>' if k == 0 else f'<td style="width: 44px; {bg} {top} padding: 0;"><br></td>')
        h += (f'<tr><th scope="row" style="height: 42px; font-size: 15px; font-weight: {650 if won else 450}; {bg} {top}"><span style="display: flex; align-items: center; gap: 8px; min-width: 0;">{tri}{abbr(c, oa if k else ha)}<span style="overflow: hidden; text-overflow: ellipsis; white-space: nowrap;">{nm}</span></span></th>{cells}{tool}</tr>')
    return h + '</tbody></table></div>'

def tabs(c, active):
    def t(n, cnt, on, href):
        return f'<a href="{href}" role="tab" aria-selected="{"true" if on else "false"}" style="min-height: 44px; padding: 0 12px; display: inline-flex; align-items: center; gap: 6px; text-decoration: none; color: {c["text"] if on else c["muted"]}; font-size: 16px; font-weight: {600 if on else 500}; border-bottom: 2px solid {c["link"] if on else "transparent"}; margin-bottom: -1px;">{n}<span style="font-size: 13px; color: {c["muted"]};">{cnt}</span></a>'
    return f'<div role="tablist" style="display: flex; gap: 4px; border-bottom: 1px solid {c["line"]}; margin: 0 14px 12px;">{t("Singles", 4, active == "Singles", "Main.dc.html")}{t("Doubles", 4, active == "Doubles", "Doubles.dc.html")}</div>'

S = lambda *x: [list(p) for p in x]
REV_S = [dict(a="", b="Park", win="L", sets=S((3,6),(4,6)), status="Final"),
         dict(a="Ellingsen", b="Sato", win="W", sets=S((6,2),(6,2)), status="Final"),
         dict(a="Raghunathan", b="Kowalski", win="W", sets=S((6,4),(3,6),(10,7)), status="Final"),
         dict(a="", b="Nakamura", win="L", sets=S((6,7),(0,6)), tb={0: 4}, status="Final")]
REV_D = [dict(a="Dahl / Bergström", b="Tran / Brooks", win="W", sets=S((6,2),(7,6)), tb={1: 3}, status="Final"),
         dict(a="", b="Sato / Adeyemi", win="L", sets=S((6,4),(3,6),(8,10)), status="Final"),
         dict(a="Vega / Kastellanos", b="Reed / Chen", win="W", sets=S((6,4),(6,4)), status="Final"),
         dict(a="Ahlgren / Bell", b="Ruiz / Singh", win="W", sets=S((6,3),(7,6)), tb={1: 5}, status="Final")]
DR_S = [dict(a="Whitfield", b="", win="W", sets=S((6,4),(6,2)), status="Final"),
        dict(a="Ellingsen", b="", win="W", sets=S((7,5),(6,2)), status="Final"),
        dict(a="Raghunathan", b="", win="L", sets=S((4,6),(3,6)), status="Final"),
        dict(a="Halvorsen", b="", win="", sets=S((7,6),(2,3)), tb={0: 4}, status="Unfinished")]

def btn(c, label, href=None, kind="primary"):
    if kind == "primary": st = f"background: {c['action']}; color: {c['onAction']}; border: 0; font-weight: 700;"
    elif kind == "outline": st = f"background: none; color: {c['text']}; border: 1px solid {c['border']}; font-weight: 600;"
    elif kind == "danger": st = f"background: none; color: {c['loss']}; border: 1px solid {c['loss']}; font-weight: 600;"
    else: st = f"background: none; color: {c['link']}; border: 0; font-weight: 600;"
    base = f"display: inline-flex; align-items: center; justify-content: center; min-height: 46px; padding: 0 16px; border-radius: 7px; font-size: 16px; text-decoration: none; cursor: pointer; {st}"
    return f'<a href="{href}" style="{base}">{label}</a>' if href else f'<button type="button" style="{base}">{label}</button>'

def dialog(c, inner, top=120):
    return (f'<div style="position: absolute; inset: 0; background: {c["backdrop"]};"></div>'
            f'<div role="dialog" style="position: absolute; left: 16px; right: 16px; top: {top}px; background: {c["panel"]}; color: {c["text"]}; border: 1px solid {c["border"]}; border-radius: 12px; padding: 16px; display: flex; flex-direction: column; gap: 12px;">{inner}</div>')
def field(c, label, control, help=None, optional=False):
    opt = f' <span style="font-weight: 400; color: {c["muted"]};">(optional)</span>' if optional else ''
    return f'<label style="display: flex; flex-direction: column; gap: 5px;"><span class="lbl">{label}{opt}</span>{control}{"<span class=\"help\">" + help + "</span>" if help else ""}</label>'
def sel(opts, selected=None):
    return '<select class="fld">' + ''.join(f'<option{" selected" if o == selected else ""}>{o}</option>' for o in opts) + '</select>'
def inp(kind="text", value="", ph=""):
    return f'<input type="{kind}" value="{value}" placeholder="{ph}" class="fld">'

def phone_card(c, state="review", tab="Singles"):
    if state == "review":
        hd = total(c, 5, 3, "Catlin Gabel", "CG", "Valley Catholic", "VC", "March 18 · at Valley Catholic · Review · 3 flights need names")
        rows = REV_S if tab == "Singles" else REV_D
    else:
        hd = total(c, 3, 1, "Catlin Gabel", "CG", "Tillamook", "TIL", "March 10 · Home · Draft")
        rows = DR_S
    cards = ''.join(flight(c, tab, i + 1, r, "CG", "VC" if state == "review" else "TIL") for i, r in enumerate(rows))
    return topbar(c) + hd + tabs(c, tab) + f'<div style="padding: 0 14px; display: flex; flex-direction: column; gap: 12px;">{cards}</div>'

def write(n, s): open(os.path.join(OUT, n), "w").write(s)
c = DARK; PH = 390; PHH = 900
write("Main.dc.html", head("ORMatchbook scorecard, singles", c, PH, PHH) + phone_card(c) + tail(PH, PHH))
write("Doubles.dc.html", head("ORMatchbook scorecard, doubles", c, PH, PHH) + phone_card(c, "review", "Doubles") + tail(PH, PHH))
write("Draft.dc.html", head("ORMatchbook scorecard, draft", c, PH, PHH) + phone_card(c, "draft") + tail(PH, PHH))
# flight dialog, review: choose player
inner = (f'<h2 style="margin: 0; font-size: 24px; letter-spacing: -.03em; line-height: 1.15;">No. 1 singles</h2>'
         f'<p style="margin: 0; font-size: 16px; color: {c["muted"]};">Park (VC) won 6-3, 6-4</p>'
         + field(c, "Catlin Gabel player", sel(["Choose a player", "Ada Whitfield", "Signe Halvorsen", "Kira Dahl", "Add a player…"]))
         + f'<details><summary style="min-height: 44px; display: flex; align-items: center; color: {c["link"]}; font-weight: 600; font-size: 16px; cursor: pointer;">The score is wrong</summary></details>'
         f'<div style="display: flex; justify-content: flex-end; gap: 8px; margin-top: 4px;">{btn(c, "Cancel", "Main.dc.html", "ghost")}{btn(c, "Save flight", "Main.dc.html")}</div>')
write("Flight-review.dc.html", head("ORMatchbook flight, review", c, PH, PHH) + phone_card(c) + dialog(c, inner, 200) + tail(PH, PHH))
# flight dialog with inline add player
inner = (f'<h2 style="margin: 0; font-size: 24px; letter-spacing: -.03em; line-height: 1.15;">No. 1 singles</h2>'
         f'<p style="margin: 0; font-size: 16px; color: {c["muted"]};">Park (VC) won 6-3, 6-4</p>'
         + field(c, "Catlin Gabel player", sel(["Choose a player", "Ada Whitfield", "Signe Halvorsen", "Kira Dahl", "Add a player…"], "Add a player…"))
         + f'<div style="display: flex; flex-direction: column; gap: 10px; padding: 12px; border: 1px solid {c["line"]}; border-radius: 7px; background: {c["bg"]};">'
         f'<p style="margin: 0; font-size: 14px; color: {c["muted"]};">New player. She joins your roster when you save.</p>'
         f'<div style="display: flex; gap: 10px;">{field(c, "First name", inp())}{field(c, "Last name", inp())}</div>'
         + field(c, "Grade", sel(["9", "10", "11", "12"])) + '</div>'
         f'<div style="display: flex; justify-content: flex-end; gap: 8px; margin-top: 4px;">{btn(c, "Cancel", "Main.dc.html", "ghost")}{btn(c, "Save flight", "Main.dc.html")}</div>')
write("Flight-addplayer.dc.html", head("ORMatchbook flight, add a player in place", c, PH, PHH) + phone_card(c) + dialog(c, inner, 90) + tail(PH, PHH))
# flight dialog draft
inner = (f'<h2 style="margin: 0; font-size: 24px; letter-spacing: -.03em; line-height: 1.15;">No. 4 singles</h2>'
         + field(c, "Catlin Gabel player", sel(["Choose a player", "Signe Halvorsen", "Marisol Vega", "Heidi Bell", "Add a player…"]))
         + field(c, "Tillamook player", inp(), "Their coach can add this when they review.", optional=True)
         + field(c, "Winner", sel(["Select a team", "Catlin Gabel", "Tillamook"]))
         + field(c, "Score, winner first", inp(ph="6-4, 6-2"), "Example · 4-6, 6-3, 10-8")
         + field(c, "How it ended", sel(["Completed", "Retired", "Default", "Unfinished"]))
         + f'<div style="display: flex; justify-content: flex-end; gap: 8px; margin-top: 4px;">{btn(c, "Cancel", "Draft.dc.html", "ghost")}{btn(c, "Save flight", "Draft.dc.html")}</div>')
write("Flight-draft.dc.html", head("ORMatchbook flight, draft", c, PH, PHH) + phone_card(c, "draft") + dialog(c, inner, 60) + tail(PH, PHH))
# matches dialog
items = [("March 18", "at Valley Catholic", "Review", True), ("March 14", "vs. Tillamook", "Check change", False), ("March 10", "vs. Tillamook", "Resume draft", False), ("March 8", "at Lakeridge", "W 6–2", False), ("March 6", "at Valley Catholic", "L 3–5", False), ("March 4", "vs. Riverdale", "W 5–3", False), ("March 2", "vs. Oregon Episcopal", "W 5–3", False)]
rows = ''.join(f'<a href="Main.dc.html" style="display: grid; grid-template-columns: 70px 1fr auto; gap: 6px; align-items: center; min-height: 48px; padding: 4px 8px; border-radius: 4px; text-decoration: none; color: {c["text"]}; font-size: 15px; background: {c["chosen"] if cur else "none"}; box-shadow: {"inset 3px 0 " + c["link"] if cur else "none"};"><span style="color: {c["muted"]};">{d}</span><b style="font-weight: 600;">{o}</b><span style="color: {c["link"]}; font-weight: 600; text-align: right;">{s}</span></a>' for d, o, s, cur in items)
inner = (f'<div style="display: flex; align-items: center; justify-content: space-between; gap: 8px;"><h2 style="margin: 0; font-size: 24px; letter-spacing: -.03em;">Matches</h2>{btn(c, "Report match", "Report.dc.html")}</div>'
         f'<p style="margin: 0; font-size: 14px; color: {c["muted"]};">Catlin Gabel girls · 4-1 · 2-0 league</p><div style="display: flex; flex-direction: column; gap: 2px;">{rows}</div>'
         f'<div style="display: flex; justify-content: flex-end;">{btn(c, "Close", "Main.dc.html", "outline")}</div>')
write("Matches.dc.html", head("ORMatchbook matches", c, PH, PHH) + phone_card(c) + dialog(c, inner, 90) + tail(PH, PHH))
# report match dialog
inner = (f'<h2 style="margin: 0; font-size: 24px; letter-spacing: -.03em;">Report match</h2>'
         + field(c, "Opponent", inp(ph="Start typing a school")) + field(c, "Date", inp("date", "2027-03-21"))
         + field(c, "Played at", sel(["Home", "Away", "Neutral site"])) + field(c, "Status", sel(["Played", "Postponed", "Cancelled"]))
         + f'<p class="help" style="margin: 0;">You get a blank scorecard to fill in flight by flight. Nothing posts until you choose Post result.</p>'
         f'<div style="display: flex; justify-content: flex-end; gap: 8px; margin-top: 4px;">{btn(c, "Cancel", "Matches.dc.html", "ghost")}{btn(c, "Start scorecard", "Draft.dc.html")}</div>')
write("Report.dc.html", head("ORMatchbook report match", c, PH, PHH) + phone_card(c) + dialog(c, inner, 90) + tail(PH, PHH))
# roster
people = [("Beatrix Ahlgren", 10, True), ("Heidi Bell", 11, True), ("Talia Bergström", 12, True), ("Kira Dahl", 10, True), ("Nora Ellingsen", 11, True), ("Signe Halvorsen", 12, True), ("Juno Kastellanos", 11, True), ("Cleo Mbeki", 12, True), ("Wren Okonkwo", 10, True), ("Priya Raghunathan", 12, True), ("Marisol Vega", 11, True), ("Ada Whitfield", 12, True), ("Ingrid Solberg", 9, False)]
def act(c, has):
    lbl = "Archive" if has else "Delete"
    return f'<a href="{"Roster-archive.dc.html" if has else "Roster-delete.dc.html"}" style="display: inline-flex; align-items: center; min-height: 40px; padding: 0 6px; color: {c["muted"]}; font-size: 14px; font-weight: 500;">{lbl}</a>'
trs = ''.join(f'<tr><th scope="row" style="height: 46px; padding: 0 4px; font-size: 15px; font-weight: 500; border-bottom: 1px solid {c["line"]};">{n}</th><td style="text-align: center; font-size: 15px; border-bottom: 1px solid {c["line"]}; padding: 0;">{g}</td><td style="text-align: right; border-bottom: 1px solid {c["line"]}; padding: 0;">{act(c, has)}</td></tr>' for n, g, has in people)
def rtabs(active):
    def t(n, cnt, on, href): return f'<a href="{href}" role="tab" aria-selected="{"true" if on else "false"}" style="min-height: 44px; padding: 0 12px; display: inline-flex; align-items: center; gap: 6px; text-decoration: none; color: {c["text"] if on else c["muted"]}; font-size: 16px; font-weight: {600 if on else 500}; border-bottom: 2px solid {c["link"] if on else "transparent"}; margin-bottom: -1px;">{n}<span style="font-size: 13px; color: {c["muted"]};">{cnt}</span></a>'
    return f'<div role="tablist" style="display: flex; gap: 4px; border-bottom: 1px solid {c["line"]}; margin-bottom: 4px;">{t("Players", 13, active == "Players", "Roster.dc.html")}{t("Archived", 1, active == "Archived", "Roster-archived.dc.html")}</div>'
roster_body = (topbar(c, "Roster") + f'<div style="padding: 16px 14px 0;"><div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 10px;"><h1 style="margin: 0; font-size: 22px;">Catlin Gabel girls</h1>{btn(c, "Add player", "Roster-add.dc.html")}</div>{rtabs("Players")}'
        f'<table class="t"><thead><tr><th scope="col" style="width: 62%; height: 32px; padding: 0 4px; font-size: 13px; color: {c["muted"]}; border-bottom: 1px solid {c["line"]};">Player</th><th scope="col" style="width: 16%; text-align: center; font-size: 13px; color: {c["muted"]}; border-bottom: 1px solid {c["line"]}; padding: 0;">Grade</th><th scope="col" style="width: 22%; border-bottom: 1px solid {c["line"]}; padding: 0;"><br></th></tr></thead><tbody>{trs}</tbody></table>'
        f'<p class="help" style="margin: 12px 0 0;">A player with varsity results can be archived, never deleted, so the record stays whole. Delete appears only for a player who hasn\'t played.</p></div>')
write("Roster.dc.html", head("ORMatchbook roster", c, PH, 960) + roster_body + tail(PH, 960))
arch_body = (topbar(c, "Roster") + f'<div style="padding: 16px 14px 0;"><div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 10px;"><h1 style="margin: 0; font-size: 22px;">Catlin Gabel girls</h1>{btn(c, "Add player", "Roster-add.dc.html")}</div>{rtabs("Archived")}'
        f'<table class="t"><thead><tr><th scope="col" style="width: 62%; height: 32px; padding: 0 4px; font-size: 13px; color: {c["muted"]}; border-bottom: 1px solid {c["line"]};">Player</th><th scope="col" style="width: 16%; text-align: center; font-size: 13px; color: {c["muted"]}; border-bottom: 1px solid {c["line"]}; padding: 0;">Grade</th><th scope="col" style="width: 22%; border-bottom: 1px solid {c["line"]}; padding: 0;"><br></th></tr></thead><tbody>'
        f'<tr><th scope="row" style="height: 46px; padding: 0 4px; font-size: 15px; font-weight: 500; border-bottom: 1px solid {c["line"]};">Hazel Ortiz</th><td style="text-align: center; font-size: 15px; border-bottom: 1px solid {c["line"]}; padding: 0;">11</td><td style="text-align: right; border-bottom: 1px solid {c["line"]}; padding: 0;"><a href="Roster.dc.html" style="display: inline-flex; align-items: center; min-height: 40px; padding: 0 6px; color: {c["link"]}; font-size: 14px; font-weight: 600;">Restore</a></td></tr></tbody></table>'
        f'<p class="help" style="margin: 12px 0 0;">Archived players keep every result on the record. They don\'t appear when you choose a player for a flight.</p></div>')
write("Roster-archived.dc.html", head("ORMatchbook roster, archived", c, PH, 960) + arch_body + tail(PH, 960))
inner = (f'<h2 style="margin: 0; font-size: 24px; letter-spacing: -.03em;">Archive Ada Whitfield?</h2><p style="margin: 0; font-size: 16px; line-height: 1.45; color: {c["muted"]};">She has 9 varsity results this season, so her matches stay on the record. She leaves the player list and you can restore her from Archived.</p>'
         f'<div style="display: flex; justify-content: flex-end; gap: 8px; margin-top: 4px;">{btn(c, "Cancel", "Roster.dc.html", "ghost")}{btn(c, "Archive player", "Roster-archived.dc.html")}</div>')
write("Roster-archive.dc.html", head("ORMatchbook archive a player", c, PH, 960) + roster_body + dialog(c, inner, 200) + tail(PH, 960))
inner = (f'<h2 style="margin: 0; font-size: 24px; letter-spacing: -.03em;">Delete Ingrid Solberg?</h2><p style="margin: 0; font-size: 16px; line-height: 1.45; color: {c["muted"]};">She has no results, so nothing else changes. This can\'t be undone.</p>'
         f'<div style="display: flex; justify-content: flex-end; gap: 8px; margin-top: 4px;">{btn(c, "Cancel", "Roster.dc.html", "ghost")}{btn(c, "Delete player", "Roster.dc.html", "danger")}</div>')
write("Roster-delete.dc.html", head("ORMatchbook delete a player", c, PH, 960) + roster_body + dialog(c, inner, 200) + tail(PH, 960))
inner = (f'<h2 style="margin: 0; font-size: 24px; letter-spacing: -.03em;">Add player</h2>'
         f'<div style="display: flex; gap: 10px;">{field(c, "First name", inp())}{field(c, "Last name", inp())}</div>' + field(c, "Grade", sel(["9", "10", "11", "12"]))
         + f'<div style="display: flex; justify-content: flex-end; gap: 8px; margin-top: 4px;">{btn(c, "Cancel", "Roster.dc.html", "ghost")}{btn(c, "Add player", "Roster.dc.html")}</div>')
write("Roster-add.dc.html", head("ORMatchbook add player", c, PH, 960) + roster_body + dialog(c, inner, 180) + tail(PH, 960))
# sign in
bar = f'<div style="background: {c["panel"]}; border-bottom: 1px solid {c["line"]}; padding: 0 14px; min-height: 56px; display: flex; align-items: center; gap: 6px; font-family: \'Barlow Condensed\', sans-serif; font-style: italic; font-weight: 800; font-size: 24px; text-transform: uppercase; letter-spacing: .01em;">{MARK.format(**c)}ORMatchbook</div>'
body = (bar + f'<div style="padding: 32px 22px 0; display: flex; flex-direction: column; gap: 18px; flex: 1;"><h1 style="margin: 0; font-size: 28px; letter-spacing: -.03em;">Sign in</h1>'
        + field(c, "Coach email", inp("email"), "We use it only to send your sign-in link. The link works once and expires in 30 minutes.")
        + btn(c, "Email me a sign-in link") + f'<a href="Request.dc.html" style="font-size: 16px; font-weight: 600; min-height: 44px; display: inline-flex; align-items: center;">Not on file yet? Ask to be added</a></div>'
        f'<p style="margin: 0; padding: 0 22px 26px; font-size: 14px; color: {c["muted"]};">Oregon Matchbook posts results to the scoreboard on oregontennis.org.</p>')
write("Signin.dc.html", head("ORMatchbook sign in", c, PH, 844) + body + tail(PH, 844))
body = (f'<div style="background: {c["panel"]}; border-bottom: 1px solid {c["line"]}; padding: 0 14px; min-height: 56px; display: flex; align-items: center; justify-content: space-between;"><a href="Signin.dc.html" style="font-size: 16px; font-weight: 600; text-decoration: none; min-height: 44px; display: inline-flex; align-items: center;">Sign in</a><span style="font-family: \'Barlow Condensed\', sans-serif; font-style: italic; font-weight: 800; font-size: 24px; text-transform: uppercase;">ORMatchbook</span></div>'
        f'<div style="padding: 24px 22px 0; display: flex; flex-direction: column; gap: 14px; flex: 1;"><h1 style="margin: 0 0 2px; font-size: 28px; letter-spacing: -.03em;">Ask to be added</h1><p style="margin: 0; font-size: 15px; line-height: 1.45; color: {c["muted"]};">Takes a minute. The site administrator links you to your team, usually the same day, and emails your sign-in link.</p>'
        + field(c, "School", sel(["Choose your school", "Catlin Gabel", "Oregon Episcopal", "Riverdale", "Valley Catholic"])) + field(c, "Team", sel(["Girls", "Boys"])) + field(c, "Your name", inp()) + field(c, "Email", inp("email"), "So we can send your sign-in link.")
        + f'<div style="margin-top: 4px;">{btn(c, "Send request")}</div></div>')
write("Request.dc.html", head("ORMatchbook ask to be added", c, PH, 844) + body + tail(PH, 844))
write("Light.dc.html", head("ORMatchbook scorecard, light theme", LIGHT, PH, PHH) + phone_card(LIGHT) + tail(PH, PHH))
# desktop scorecard
grid = lambda name, rows, oa: section(c, name) + '<div style="display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px;">' + ''.join(flight(c, name, i + 1, r, "CG", oa) for i, r in enumerate(rows)) + '</div>'
body = (topbar(c, "Matches", wide=True) + f'<div style="max-width: 1120px; width: 100%; margin: 0 auto; box-sizing: border-box; padding: 0 32px 40px;">'
        + total(c, 5, 3, "Catlin Gabel", "CG", "Valley Catholic", "VC", "March 18 · at Valley Catholic · Review · 3 flights need names", wide=True)
        + f'<div style="display: flex; flex-direction: column; gap: 24px;">{grid("Singles", REV_S, "VC")}{grid("Doubles", REV_D, "VC")}</div></div>')
write("Desktop.dc.html", head("ORMatchbook scorecard, desktop", c, 1280, 1020, fluid=True) + body + tail(1280, 1020))
# admin (unchanged layout, new wordmark)
side = ''.join(f'<a href="#{k}" style="display: flex; justify-content: space-between; align-items: center; min-height: 44px; padding: 0 12px; border-radius: 6px; text-decoration: none; color: {c["text"]}; font-size: 16px; background: {c["chosen"] if on else "none"}; font-weight: {700 if on else 500};"><span>{k}</span>{b}</a>' for k, on, b in [("Leagues", True, ""), ("Requests", False, f'<span style="min-width: 26px; height: 24px; padding: 0 8px; display: inline-flex; align-items: center; justify-content: center; border-radius: 12px; background: {c["tint"]}; color: {c["warn"]}; font-size: 14px; font-weight: 700;">2</span>'), ("Waiting on a coach", False, f'<span style="min-width: 26px; height: 24px; padding: 0 8px; display: inline-flex; align-items: center; justify-content: center; border-radius: 12px; background: {c["low"]}; color: {c["muted"]}; font-size: 14px; font-weight: 700;">3</span>'), ("Results", False, ""), ("Change log", False, ""), ("Setup", False, f'<span style="width: 10px; height: 10px; border-radius: 5px; background: {c["action"]};"></span>')])
lg = [("4A/3A/2A/1A Special District 1, girls", 9, 7, 11, True), ("4A/3A/2A/1A Special District 1, boys", 9, 5, 3, True), ("6A Three Rivers League, girls", 8, 2, 0, True), ("6A Three Rivers League, boys", 8, 0, 0, False), ("5A Midwestern League, girls", 8, 0, 0, False), ("5A Midwestern League, boys", 8, 0, 0, False)]
bar_ = lambda n, t: f'<div style="display: flex; align-items: center; gap: 10px;"><span style="width: 72px;">{n} of {t}</span><span style="width: 80px; height: 6px; border-radius: 3px; background: {c["low"]}; overflow: hidden; display: inline-block;"><span style="display: block; width: {int(100*n/t)}%; height: 6px; background: {c["link"]};"></span></span></div>'
ON = f'<span style="display: inline-flex; align-items: center; gap: 6px; font-size: 15px; font-weight: 600; color: {c["link"]};">✓ On</span>'
cell = f'padding: 12px 12px 12px 0; border-bottom: 1px solid {c["line"]}; font-size: 15px;'
trs = ''.join(f'<tr><td style="{cell}">{n}</td><td style="{cell}">{t}</td><td style="{cell}">{bar_(s, t)}</td><td style="{cell}">{r}</td><td style="padding: 8px 0; border-bottom: 1px solid {c["line"]};">{ON if on else btn(c, "Turn on", None, "outline")}</td></tr>' for n, t, s, r, on in lg)
th = f'padding: 0 12px 10px 0; font-size: 13px; color: {c["muted"]}; border-bottom: 2px solid {c["border"]};'
body = (topbar(c, "Pilot", wide=True) + f'<div style="max-width: 1120px; width: 100%; margin: 0 auto; box-sizing: border-box; padding: 28px 32px 40px; display: flex; flex-wrap: wrap; gap: 36px;">'
        f'<nav style="flex: 0 1 220px; display: flex; flex-direction: column; gap: 2px;">{side}</nav><div style="flex: 999 1 560px; min-width: 0; display: flex; flex-direction: column; gap: 16px;">'
        f'<div style="display: flex; align-items: flex-end; justify-content: space-between; flex-wrap: wrap; gap: 12px;"><h1 style="margin: 0; font-size: 26px; letter-spacing: -.03em;">Leagues</h1><label style="display: flex; align-items: center; gap: 8px; font-size: 15px; color: {c["muted"]};">Show<select class="fld" style="width: auto; height: 40px;"><option>On this season</option><option>All 56 leagues</option></select></label></div>'
        f'<div style="overflow-x: auto;"><table class="t" style="table-layout: auto;"><thead><tr><th scope="col" style="width: 40%; {th}">League</th><th scope="col" style="width: 10%; {th}">Teams</th><th scope="col" style="width: 22%; {th}">Coaches signed in</th><th scope="col" style="width: 12%; {th}">Results</th><th scope="col" style="width: 16%; padding: 0 0 10px; font-size: 13px; color: {c["muted"]}; border-bottom: 2px solid {c["border"]};">Reporting</th></tr></thead><tbody>{trs}</tbody></table></div>'
        f'<p class="help" style="margin: 0;">Coaches in leagues with reporting on can save results. Everyone else can view them.</p></div></div>')
write("Admin.dc.html", head("ORMatchbook pilot admin", c, 1280, 620, fluid=True) + body + tail(1280, 620))

order = ["Main.dc.html", "Doubles.dc.html", "Draft.dc.html", "Flight-review.dc.html", "Flight-addplayer.dc.html", "Flight-draft.dc.html", "Matches.dc.html", "Report.dc.html",
         "Roster.dc.html", "Roster-archived.dc.html", "Roster-archive.dc.html", "Roster-delete.dc.html", "Roster-add.dc.html", "Signin.dc.html", "Request.dc.html", "Light.dc.html", "Desktop.dc.html", "Admin.dc.html"]
titles = {"Main.dc.html": "Scorecard, singles (review)", "Doubles.dc.html": "Scorecard, doubles (review)", "Draft.dc.html": "Scorecard, draft", "Flight-review.dc.html": "Flight: choose player", "Flight-addplayer.dc.html": "Flight: add a player in place", "Flight-draft.dc.html": "Flight: enter a result", "Matches.dc.html": "Matches", "Report.dc.html": "Report match",
          "Roster.dc.html": "Roster", "Roster-archived.dc.html": "Roster: archived", "Roster-archive.dc.html": "Archive a player", "Roster-delete.dc.html": "Delete a player", "Roster-add.dc.html": "Add player", "Signin.dc.html": "Sign in", "Request.dc.html": "Ask to be added", "Light.dc.html": "Light theme", "Desktop.dc.html": "Scorecard, desktop", "Admin.dc.html": "Pilot admin, desktop"}
boards = {}
r1 = order[:8]; r2 = order[8:16]
for i, f in enumerate(r1): boards[f] = dict(x=i*470, y=0, w=390, h=PHH, title=titles[f])
for i, f in enumerate(r2): boards[f] = dict(x=i*470, y=1300, w=390, h=(960 if f.startswith("Roster") else (844 if f in ("Signin.dc.html", "Request.dc.html") else PHH)), title=titles[f])
boards["Desktop.dc.html"] = dict(x=0, y=2660, w=1280, h=1020, title=titles["Desktop.dc.html"], expand="fill")
boards["Admin.dc.html"] = dict(x=1360, y=2660, w=1280, h=620, title=titles["Admin.dc.html"], expand="fill")
canvas = {"v": 3, "createdOnFiles": {"v": 1, "at": "2026-12-30T00:40:00Z"}, "title": "Matchbook redesign", "launch": {"view": "canvas"}, "pages": [], "boards": boards, "order": order,
          "notes": {"t1": {"x": 0, "y": -300, "text": "Scorecard and dialogs, box score pattern", "kind": "title1", "maxW": 3680},
                    "t2": {"x": 0, "y": 1000, "text": "Roster, sign in, light theme", "kind": "title1", "maxW": 3680},
                    "t3": {"x": 0, "y": 2360, "text": "Desktop", "kind": "title1", "maxW": 2640}},
          "designSystems": []}
json.dump(canvas, open(os.path.join(OUT, "canvas.json"), "w"), indent=2)
print("ok", len(order))
