import os, json, textwrap
P = "/home/claude/ormb/project"
def w(path, s):
    full = os.path.join(P, path); os.makedirs(os.path.dirname(full), exist_ok=True)
    open(full, "w").write(s)

# ---------- bundle.css ----------
w("components/bundle.css", """/* Oregon Matchbook component styles. Classes prefixed mb-. Values come from tokens.css. */
.mb-root { font-family: var(--font-sans); color: var(--text); font-variant-numeric: tabular-nums; }
.mb-btn { display: inline-flex; align-items: center; justify-content: center; gap: var(--space-2); min-height: var(--control); padding: 0 var(--space-4); border: 1px solid transparent; border-radius: var(--radius-md); background: none; color: var(--link); font: 600 16px/1.25 var(--font-sans); cursor: pointer; text-decoration: none; }
.mb-btn:hover { background: var(--low); color: var(--text); }
.mb-btn:focus-visible, .mb-input:focus-visible, .mb-select:focus-visible, .mb-tab:focus-visible, .mb-icon:focus-visible { outline: 3px solid var(--focus); outline-offset: 2px; }
.mb-btn-default { background: var(--action); color: var(--on-action); font-weight: 700; }
.mb-btn-default:hover { background: var(--action); color: var(--on-action); text-decoration: underline; }
.mb-btn-secondary { background: var(--low); color: var(--text); }
.mb-btn-outline { border-color: var(--border); color: var(--text); }
.mb-btn-ghost { color: var(--link); }
.mb-btn-link { padding: 0; min-height: 44px; text-decoration: underline; text-underline-offset: .25em; }
.mb-btn-destructive { border-color: var(--loss); color: var(--loss); }
.mb-btn-destructive:hover { background: var(--loss); color: var(--bg); }
.mb-btn-sm { min-height: 38px; padding: 0 var(--space-3); font-size: 14px; }
.mb-btn-lg { min-height: 52px; padding: 0 var(--space-5); font-size: 17px; }
.mb-btn-icon { width: 40px; min-height: 40px; padding: 0; border-radius: var(--radius-sm); color: var(--muted); }
.mb-btn[disabled] { opacity: .5; cursor: default; }
.mb-field { display: flex; flex-direction: column; gap: var(--space-1); }
.mb-label { font: 600 15px/1.3 var(--font-sans); color: var(--text); }
.mb-label .mb-opt { font-weight: 400; color: var(--muted); }
.mb-input, .mb-select { width: 100%; box-sizing: border-box; min-height: var(--control); padding: 0 var(--space-3); border: 1px solid var(--border); border-radius: 5px; background: var(--bg); color: var(--text); font: 400 16px/1.3 var(--font-sans); }
.mb-input::placeholder { color: var(--muted); }
.mb-input[aria-invalid="true"], .mb-select[aria-invalid="true"] { border: 2px solid var(--loss); }
.mb-help { font: 400 14px/1.4 var(--font-sans); color: var(--muted); }
.mb-error { font: 600 14px/1.4 var(--font-sans); color: var(--loss); }
.mb-error:empty { display: none; }
.mb-badge { display: inline-flex; align-items: center; min-height: 24px; padding: 0 var(--space-2); border-radius: var(--radius-full); font: 700 13px/1 var(--font-sans); background: var(--low); color: var(--text); }
.mb-badge-default { background: var(--link); color: var(--bg); }
.mb-badge-warn { background: var(--tint); color: var(--warn); }
.mb-badge-outline { background: none; border: 1px solid var(--border); color: var(--muted); }
.mb-dialog { background: var(--panel); color: var(--text); border: 1px solid var(--border); border-radius: var(--radius-lg); padding: var(--space-4); width: min(31rem, calc(100% - 1.5rem)); box-sizing: border-box; display: flex; flex-direction: column; gap: var(--space-3); }
.mb-dialog::backdrop { background: var(--backdrop); }
.mb-dialog-title { margin: 0; font: 600 24px/1.15 var(--font-sans); letter-spacing: -.03em; }
.mb-dialog-desc { margin: 0; font: 400 16px/1.45 var(--font-sans); color: var(--muted); }
.mb-dialog-footer { display: flex; justify-content: flex-end; gap: var(--space-2); margin-top: var(--space-2); }
.mb-alert { display: flex; gap: var(--space-3); padding: var(--space-3) var(--space-4); border: 1px solid var(--border); border-radius: var(--radius-md); background: var(--panel); font: 400 15px/1.4 var(--font-sans); }
.mb-alert-warn { border-color: var(--warn); background: var(--tint); color: var(--text); }
.mb-alert-loss { border-color: var(--loss); }
.mb-alert b { font-weight: 600; }
.mb-tabs { display: flex; gap: var(--space-1); border-bottom: 1px solid var(--line); }
.mb-tab { min-height: 44px; padding: 0 var(--space-3); border: 0; background: none; color: var(--muted); font: 500 16px/1 var(--font-sans); cursor: pointer; border-bottom: 2px solid transparent; margin-bottom: -1px; }
.mb-tab[aria-selected="true"] { color: var(--text); border-bottom-color: var(--link); font-weight: 600; }
.mb-table { width: 100%; border-collapse: separate; border-spacing: 0; background: var(--panel); border-radius: var(--radius-md); overflow: clip; table-layout: fixed; text-align: center; }
.mb-table thead th { height: 40px; background: var(--low); font: 500 13px/1 var(--font-sans); color: var(--muted); }
.mb-table thead th.mb-name { text-align: left; font: 600 16px/1 var(--font-sans); color: var(--text); }
.mb-table td, .mb-table th { padding: 0; vertical-align: middle; }
.mb-table .mb-pos { width: 32px; font: 400 14px/1.3 var(--font-sans); color: var(--muted); }
.mb-table .mb-set { width: 40px; font: 450 15px/1.3 var(--font-sans); color: var(--muted); }
.mb-table .mb-set.mb-high { font-weight: 650; color: var(--text); }
.mb-table .mb-tool { width: 44px; }
.mb-table .mb-name { text-align: left; font: 450 15px/1.3 var(--font-sans); color: var(--text); }
.mb-table .mb-name.mb-won { font-weight: 650; }
.mb-table .mb-name.mb-lost { color: var(--muted); }
.mb-table .mb-top td, .mb-table .mb-top th { padding-top: var(--space-2); }
.mb-table .mb-bottom td, .mb-table .mb-bottom th { padding-bottom: var(--space-2); border-bottom: 1px solid var(--line); }
.mb-table tbody:last-child .mb-bottom td, .mb-table tbody:last-child .mb-bottom th { border-bottom: 0; }
.mb-table .mb-needs .mb-pos { box-shadow: inset 3px 0 var(--needs); }
.mb-table .mb-blank { color: var(--warn); font-weight: 600; }
.mb-table .mb-needs .mb-btn-icon { color: var(--warn); }
.mb-mark { margin-left: var(--space-1); font: 700 12px/1 var(--font-sans); color: var(--win); }
.mb-mark-l { color: var(--loss); }
.mb-total { display: grid; grid-template-columns: 1fr auto 1fr; gap: var(--space-3); align-items: center; text-align: center; }
.mb-total .mb-team { font: 600 17px/1.15 var(--font-sans); letter-spacing: -.02em; }
.mb-total .mb-team:first-child { text-align: right; } .mb-total .mb-team:last-child { text-align: left; }
.mb-total .mb-num { display: flex; gap: .2em; font: 800 44px/1 var(--font-display); color: var(--muted); }
.mb-total .mb-num .mb-home { color: var(--link); } .mb-total .mb-num .mb-away { color: var(--action); }
.mb-wordmark { display: inline-flex; align-items: center; gap: 6px; font: italic 800 26px/1 var(--font-display); text-transform: uppercase; letter-spacing: .01em; color: var(--text); }
.mb-sr { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
@media (prefers-reduced-motion: reduce) { .mb-root * { transition: none; } }
@media (forced-colors: active) { .mb-btn-default, .mb-needs .mb-pos { outline: 2px solid Highlight; } .mb-btn { border: 1px solid ButtonText; } }
""")

# ---------- bundle.js ----------
w("components/bundle.js", r"""/* @ds-bundle: {"format":4,"namespace":"ORMatchbook","components":[{"name":"Button"},{"name":"Input"},{"name":"Select"},{"name":"Dialog"},{"name":"Badge"},{"name":"Alert"},{"name":"Tabs"},{"name":"Scorecard"},{"name":"MatchTotal"},{"name":"Wordmark"}]} */
(function () {
  var R = window.React, h = R.createElement;
  function cx() { return Array.prototype.slice.call(arguments).filter(Boolean).join(" "); }
  function Button(p) {
    var variant = p.variant || "default", size = p.size || "default";
    var cls = cx("mb-btn", "mb-btn-" + variant, size !== "default" && "mb-btn-" + size, p.className);
    var rest = Object.assign({}, p); delete rest.variant; delete rest.size; delete rest.className; delete rest.asChild;
    return h(p.href ? "a" : "button", Object.assign({ className: cls, type: p.href ? undefined : (p.type || "button") }, rest), p.children);
  }
  function Field(p) { return h("div", { className: "mb-field" }, p.children); }
  function Label(p) { return h("label", { className: "mb-label", htmlFor: p.htmlFor }, p.children, p.optional ? h("span", { className: "mb-opt" }, " (optional)") : null); }
  function Input(p) {
    var rest = Object.assign({}, p); delete rest.label; delete rest.help; delete rest.error; delete rest.optional;
    var id = p.id || "in-" + Math.random().toString(36).slice(2, 7);
    return h(Field, null,
      p.label ? h(Label, { htmlFor: id, optional: p.optional }, p.label) : null,
      h("input", Object.assign({ className: cx("mb-input", p.className), id: id, "aria-invalid": p.error ? "true" : undefined, "aria-describedby": p.error ? id + "-err" : (p.help ? id + "-help" : undefined) }, rest)),
      p.help ? h("span", { className: "mb-help", id: id + "-help" }, p.help) : null,
      h("span", { className: "mb-error", id: id + "-err", role: "alert" }, p.error || ""));
  }
  function Select(p) {
    var rest = Object.assign({}, p); delete rest.label; delete rest.help; delete rest.error; delete rest.options; delete rest.optional;
    var id = p.id || "sel-" + Math.random().toString(36).slice(2, 7);
    return h(Field, null,
      p.label ? h(Label, { htmlFor: id, optional: p.optional }, p.label) : null,
      h("select", Object.assign({ className: cx("mb-select", p.className), id: id, "aria-invalid": p.error ? "true" : undefined }, rest),
        (p.options || []).map(function (o, i) { var v = typeof o === "string" ? o : o.value, l = typeof o === "string" ? o : o.label; return h("option", { key: i, value: v }, l); })),
      p.help ? h("span", { className: "mb-help" }, p.help) : null,
      h("span", { className: "mb-error", role: "alert" }, p.error || ""));
  }
  function Dialog(p) { return h("div", { className: "mb-dialog", role: "dialog", "aria-modal": "true", "aria-labelledby": p.titleId }, p.children); }
  function DialogHeader(p) { return h("div", null, p.children); }
  function DialogTitle(p) { return h("h2", { className: "mb-dialog-title", id: p.id }, p.children); }
  function DialogDescription(p) { return h("p", { className: "mb-dialog-desc" }, p.children); }
  function DialogFooter(p) { return h("div", { className: "mb-dialog-footer" }, p.children); }
  function Badge(p) { return h("span", { className: cx("mb-badge", p.variant && p.variant !== "secondary" && "mb-badge-" + p.variant) }, p.children); }
  function Alert(p) { return h("div", { className: cx("mb-alert", p.variant && "mb-alert-" + p.variant), role: p.variant === "loss" ? "alert" : "status" }, p.title ? h("b", null, p.title, " ") : null, p.children); }
  function Tabs(p) {
    var st = R.useState(p.defaultValue || (p.items[0] && p.items[0].value)), cur = st[0], set = st[1];
    return h("div", { className: "mb-tabs", role: "tablist" }, p.items.map(function (it) {
      return h("button", { key: it.value, className: "mb-tab", role: "tab", type: "button", "aria-selected": cur === it.value ? "true" : "false", onClick: function () { set(it.value); if (p.onChange) p.onChange(it.value); } }, it.label);
    }));
  }
  var ICON = { plus: "M12 4v16M4 12h16", edit: "M4 16 16 4l4 4L8 20l-5 1z M14 6l4 4", go: "M9 5l7 7-7 7" };
  function Icon(p) { return h("svg", { "aria-hidden": "true", viewBox: "0 0 24 24", width: 18, height: 18, fill: "none", stroke: "currentColor", strokeLinecap: "round", strokeLinejoin: "round", strokeWidth: 1.8 }, h("path", { d: ICON[p.name] })); }
  /* Scorecard: one table for Singles or Doubles. rows: [{a, b, win: 'W'|'L'|'', sets: [[us, them], …]}]. Our side is always the top line. */
  function Scorecard(p) {
    var doubles = p.section === "Doubles", editable = p.editable !== false;
    return h("table", { className: "mb-table" },
      h("caption", { className: "mb-sr" }, p.section + " scores, " + p.home + " first"),
      h("thead", null, h("tr", null,
        h("th", { scope: "col", className: "mb-pos" }, h("span", { className: "mb-sr" }, "Flight")),
        h("th", { scope: "col", className: "mb-name" }, p.section),
        [1, 2, 3].map(function (n) { return h("th", { scope: "col", className: "mb-set", key: n }, h("span", { className: "mb-sr" }, "Set "), n); }),
        h("th", { scope: "col", className: "mb-tool" }, h("span", { className: "mb-sr" }, "Action")))),
      p.rows.map(function (r, i) {
        var missing = !r.a || !r.win, pos = i + 1;
        function line(k) {
          var won = r.win === (k ? "L" : "W"), name = k ? r.b : r.a;
          var cells = [0, 1, 2].map(function (n) {
            var s = r.sets[n]; if (!s) return h("td", { key: n, className: "mb-set" });
            var v = s[k], o = s[1 - k];
            return h("td", { key: n, className: cx("mb-set", v > o && "mb-high") }, v);
          });
          var blank = k ? "Opponent pending" : (doubles ? "Add pair" : "Add player");
          return h("tr", { className: k ? "mb-bottom" : "mb-top", key: k },
            h("td", { className: "mb-pos" }, k ? "" : pos),
            h("th", { scope: "row", className: cx("mb-name", won && "mb-won", !won && name && k && "mb-lost") },
              h("span", { className: "mb-sr" }, (k ? p.away : p.home) + ", "),
              name || h("span", { className: "mb-blank" }, blank),
              won ? h("span", { className: "mb-mark" }, h("span", { "aria-hidden": "true" }, "W"), h("span", { className: "mb-sr" }, "Winner")) : null),
            cells,
            h("td", { className: "mb-tool" }, k ? null : h("button", { type: "button", className: "mb-btn mb-btn-icon", "aria-label": (missing ? (doubles ? "Add pair" : "Add player") : (editable ? "Edit" : "View")) + " · " + p.section + " No. " + pos, onClick: function () { if (p.onOpen) p.onOpen(i); } }, h(Icon, { name: !editable ? "go" : (missing ? "plus" : "edit") }))));
        }
        return h("tbody", { key: i, className: cx(missing && "mb-needs") }, line(0), line(1));
      }));
  }
  function MatchTotal(p) {
    return h("div", null, h("h1", { className: "mb-total", style: { margin: 0 } },
      h("span", { className: "mb-team" }, p.home), h("strong", { className: "mb-num" }, h("span", { className: "mb-home" }, p.a), "–", h("span", { className: "mb-away" }, p.b)), h("span", { className: "mb-team" }, p.away)),
      p.meta ? h("p", { className: "mb-help", style: { textAlign: "center", margin: "6px 0 0" } }, p.meta) : null);
  }
  function Wordmark(p) { return h("span", { className: "mb-wordmark" }, p.mark ? h("img", { src: p.mark, alt: "", width: 30, height: 30 }) : null, "ORMatchbook"); }
  window.ORMatchbook = { Button: Button, Input: Input, Select: Select, Dialog: Dialog, DialogHeader: DialogHeader, DialogTitle: DialogTitle, DialogDescription: DialogDescription, DialogFooter: DialogFooter, Badge: Badge, Alert: Alert, Tabs: Tabs, Scorecard: Scorecard, MatchTotal: MatchTotal, Wordmark: Wordmark, Icon: Icon };
})();
""")

w("components/index.d.ts", """// Oregon Matchbook component types. Names and props follow shadcn/ui where a match exists.
import type { ReactNode } from "react";
export interface ButtonProps { variant?: "default" | "secondary" | "outline" | "ghost" | "link" | "destructive"; size?: "sm" | "default" | "lg" | "icon"; href?: string; disabled?: boolean; onClick?: () => void; children: ReactNode; }
export interface InputProps { label?: string; optional?: boolean; help?: string; error?: string; type?: string; value?: string; placeholder?: string; id?: string; }
export interface SelectProps { label?: string; optional?: boolean; help?: string; error?: string; options: Array<string | { value: string; label: string }>; value?: string; id?: string; }
export interface DialogProps { titleId: string; children: ReactNode; }
export interface DialogTitleProps { id: string; children: ReactNode; }
export interface BadgeProps { variant?: "default" | "secondary" | "warn" | "outline"; children: ReactNode; }
export interface AlertProps { variant?: "warn" | "loss"; title?: string; children: ReactNode; }
export interface TabsProps { items: Array<{ value: string; label: string }>; defaultValue?: string; onChange?: (value: string) => void; }
export interface FlightRow { a: string; b: string; win: "W" | "L" | ""; sets: Array<[number, number]>; }
export interface ScorecardProps { section: "Singles" | "Doubles"; home: string; away: string; rows: FlightRow[]; editable?: boolean; onOpen?: (index: number) => void; }
export interface MatchTotalProps { home: string; away: string; a: number; b: number; meta?: string; }
export interface WordmarkProps { mark?: string; }
""")

# ---------- component docs + previews ----------
def preview(group, height, body, script):
    return f"""<!-- @dsCard group="{group}" height={height} -->
<div id="root" class="mb-root" style="padding: 16px;"></div>
<script>
(function(){{ var M = window.ORMatchbook, h = React.createElement;
{script}
}})();
</script>
"""

w("components/Button/README.md", """# Button
One button per job, named for the action. Variant `default` is the single primary action in a view (`Save flight`, `Post result`); `outline` is Cancel and Close; `ghost` is a quiet in-row action; `link` is inline text; `destructive` only for Delete player, and only when a confirmation dialog follows. Size `icon` is the 40px square in scorecard rows and needs `aria-label`. The consumer provides the label in sentence case and the handler.""")
w("components/Button/preview.html", preview("Actions", 120, "", """ReactDOM.createRoot(document.getElementById('root')).render(h('div',{style:{display:'flex',flexWrap:'wrap',gap:'8px',alignItems:'center'}},
 h(M.Button,null,'Save flight'), h(M.Button,{variant:'outline'},'Cancel'), h(M.Button,{variant:'secondary'},'Light theme'),
 h(M.Button,{variant:'ghost'},'Report match'), h(M.Button,{variant:'link'},'Not on file yet? Ask to be added'),
 h(M.Button,{variant:'destructive'},'Delete player'), h(M.Button,{size:'icon','aria-label':'Add player · Singles No. 4'},h(M.Icon,{name:'plus'})),
 h(M.Button,{disabled:true},'Post result')));"""))

w("components/Input/README.md", """# Input
A labelled text field. The label sits above and stays visible; help text sits below in `muted`; an error replaces nothing, it appears below in `loss` and sets `aria-invalid`. Say why we ask in the help text when the reason isn't obvious. The consumer provides the label, any help, and validation that produces a sentence a coach can act on.""")
w("components/Input/preview.html", preview("Forms", 300, "", """ReactDOM.createRoot(document.getElementById('root')).render(h('div',{style:{display:'grid',gap:'16px',maxWidth:'420px'}},
 h(M.Input,{label:'Coach email',type:'email',help:'We use it only to send your sign-in link.'}),
 h(M.Input,{label:'Score, winner first',help:'Example · 4-6, 6-3, 10-8',defaultValue:'6-3, 6-4'}),
 h(M.Input,{label:'Score, winner first',defaultValue:'6-6, 7-5',error:'Enter the winner first. The winner must take two sets, including the last.'})));"""))

w("components/Select/README.md", """# Select
A native select with the same label, help and error treatment as Input. The first option is the prompt ("Choose a player"), never a blank. Where the list is the coach's roster, the last option is "Add a player…", which reveals name and grade fields in place so a new player can be added without leaving the dialog; saving adds them to the roster.""")
w("components/Select/preview.html", preview("Forms", 220, "", """ReactDOM.createRoot(document.getElementById('root')).render(h('div',{style:{display:'grid',gap:'16px',maxWidth:'420px'}},
 h(M.Select,{label:'Catlin Gabel player',options:['Choose a player','Ada Whitfield','Signe Halvorsen','Kira Dahl','Add a player…']}),
 h(M.Select,{label:'Winner',options:['Select a team','Catlin Gabel','Tillamook'],error:'Select the winning team.'})));"""))

w("components/Dialog/README.md", """# Dialog
Every action on a match happens in a dialog over the scorecard: Matches, Report match, a flight, Add player, Archive or Delete player, Post score, Approve result. Parts: `DialogTitle` (the thing, as a question for confirmations: "Archive Ada Whitfield?"), `DialogDescription` (one sentence on the consequence), fields, then `DialogFooter` with Cancel on the left and the one primary action on the right. Focus moves to the first field and returns to the opener on close. The consumer provides open state and the handlers; the bundle draws the surface.""")
w("components/Dialog/preview.html", preview("Overlays", 330, "", """ReactDOM.createRoot(document.getElementById('root')).render(h('div',{style:{display:'flex',gap:'16px',flexWrap:'wrap'}},
 h(M.Dialog,{titleId:'t1'}, h(M.DialogHeader,null,h(M.DialogTitle,{id:'t1'},'Singles No. 4')),
  h(M.Select,{label:'Catlin Gabel player',options:['Choose a player','Signe Halvorsen','Marisol Vega','Add a player…']}),
  h(M.Input,{label:'Score, winner first',help:'Example · 4-6, 6-3, 10-8'}),
  h(M.DialogFooter,null,h(M.Button,{variant:'outline'},'Cancel'),h(M.Button,null,'Save flight'))),
 h(M.Dialog,{titleId:'t2'}, h(M.DialogHeader,null,h(M.DialogTitle,{id:'t2'},'Archive Ada Whitfield?'),h(M.DialogDescription,null,'She has varsity results this season, so her matches stay on the record. She leaves the player list.')),
  h(M.DialogFooter,null,h(M.Button,{variant:'outline'},'Cancel'),h(M.Button,null,'Archive player')))));"""))

w("components/Badge/README.md", """# Badge
A count or a short status. `warn` for things waiting on someone (requests to join, flights needing names); `default` for a neutral count; `outline` for a quiet state word. Never a badge for an action.""")
w("components/Badge/preview.html", preview("Feedback", 80, "", """ReactDOM.createRoot(document.getElementById('root')).render(h('div',{style:{display:'flex',gap:'12px',alignItems:'center'}},
 h(M.Badge,{variant:'warn'},'2'), h(M.Badge,null,'3'), h(M.Badge,{variant:'default'},'Final'), h(M.Badge,{variant:'outline'},'Draft')));"""))

w("components/Alert/README.md", """# Alert
A sentence the coach needs before acting, placed directly above the action it describes. `warn` for a pending state ("Lakeridge isn't on ORMatchbook yet. Your result posts as reported."); `loss` for a failure that needs a different path ("That link has expired. Ask for a new one."). Plain variant for information.""")
w("components/Alert/preview.html", preview("Feedback", 200, "", """ReactDOM.createRoot(document.getElementById('root')).render(h('div',{style:{display:'grid',gap:'12px',maxWidth:'520px'}},
 h(M.Alert,null,'The score posts now. Tillamook can add players and approve the result.'),
 h(M.Alert,{variant:'warn',title:'Lakeridge isn\\u2019t on ORMatchbook yet.'},'Your result posts as reported.'),
 h(M.Alert,{variant:'loss',title:'That link has expired.'},'Ask for a new one from the sign-in page.')));"""))

w("components/Tabs/README.md", """# Tabs
Section switching inside one view, such as Players and Archived on the roster, or This season and All leagues in admin. Two to four tabs. The selected tab is underlined in `link`.""")
w("components/Tabs/preview.html", preview("Navigation", 80, "", """ReactDOM.createRoot(document.getElementById('root')).render(h(M.Tabs,{items:[{value:'p',label:'Players'},{value:'a',label:'Archived'}]}));"""))

w("components/Scorecard/README.md", """# Scorecard
One table per section, Singles or Doubles, with the coach's own team on the top line of every flight and the opponent below. Columns: position, name, set 1, 2, 3, action. Games show from the coach's side; the higher number in each set is bold in `text`, the lower in `muted`. A W mark follows the winner's name. A flight with no name or no result gets the `needs` inset mark, warn colored blank text (Add player, Add pair, Opponent pending) and a plus icon; a complete flight gets a pencil; a final match gets a chevron and `editable: false`. Tapping anywhere on the flight opens its dialog. The consumer provides the rows and the handler; it never passes a score string, only sets.""")
w("components/Scorecard/preview.html", preview("Scorecard", 420, "", """var rows=[{a:'',b:'Park',win:'L',sets:[[3,6],[4,6]]},{a:'Ellingsen',b:'Sato',win:'W',sets:[[6,2],[6,2]]},{a:'Raghunathan',b:'Kowalski',win:'W',sets:[[6,4],[3,6],[10,7]]},{a:'',b:'Nakamura',win:'L',sets:[[1,6],[0,6]]}];
ReactDOM.createRoot(document.getElementById('root')).render(h('div',{style:{maxWidth:'520px'}},h(M.Scorecard,{section:'Singles',home:'Catlin Gabel',away:'Valley Catholic',rows:rows})));"""))

w("components/MatchTotal/README.md", """# MatchTotal
The two school names either side of the total in Barlow Condensed, home total in `link`, away in `action`, with one meta line under it (date · status · what's waiting). It sits above the scorecard tables on every match view and is the only place the display face appears inside the app besides the wordmark.""")
w("components/MatchTotal/preview.html", preview("Scorecard", 120, "", """ReactDOM.createRoot(document.getElementById('root')).render(h(M.MatchTotal,{home:'Catlin Gabel',away:'Valley Catholic',a:5,b:3,meta:'March 18 · Review · 3 flights need names'}));"""))

w("components/Wordmark/README.md", """# Wordmark
ORMatchbook in Barlow Condensed 800 italic, uppercase, with the mark at 30px to its left. Top bar only. Pass the mark's path for the current theme.""")
w("components/Wordmark/preview.html", preview("Brand", 80, "", """ReactDOM.createRoot(document.getElementById('root')).render(h(M.Wordmark,{mark:'/_blob/d4c56d62090e28e5521f9aa24d121432'}));"""))

w("assets/Logos/README.md", """# Logos
`ormatchbook-mark.svg` is the mark for the dark theme (ball in action `#ffb272`, seam `#231932`). `ormatchbook-mark-light.svg` is the same mark in the light theme's action `#8f3612` with a `#fff8ef` seam. Use at 30px beside the wordmark, 44px alone. No other sizes, no recoloring.""")

# ---------- cover ----------
w("components/Cover/preview.html", """<!-- @dsCard height=300 -->
<!--
blocks: action 240x300 slab bleeding off the right (space-10 inset), link 160x140, chosen 160x140, tint 96x300 strip; corners radius-md (7px)
arrangement: one tall warm slab with two stacked satellites to its left and a narrow strip between, bleeding off the top and right edges
pattern: a distinctive display numeral (Barlow Condensed 800 "5 – 3", the match total) used as a shape, clipped by the slab; chosen because the total is the one thing a coach reads first on every screen
scales: gaps space-4 (16px), rx radius-md (7px), strip width space-10 (40px) × 2.4
-->
<style>
.cv{position:relative;width:960px;height:300px;overflow:hidden;background:var(--bg);font-family:var(--font-sans)}
.cv svg{position:absolute;inset:0}
.cv .action{fill:var(--action)} .cv .link{fill:var(--link)} .cv .chosen{fill:var(--chosen)} .cv .tint{fill:var(--tint)}
.cv .tile{rx:var(--radius-md)}
.cv .num{font:800 230px/1 var(--font-display);fill:var(--on-action)}
.cv h1{position:absolute;left:40px;bottom:46px;margin:0;max-width:440px;font:800 96px/.95 var(--font-display);color:var(--text);letter-spacing:-.01em}
.cv p{position:absolute;left:42px;bottom:22px;margin:0;max-width:440px;font:500 14px/1.3 var(--font-sans);color:var(--muted)}
</style>
<div class="cv">
<svg viewBox="0 0 960 300" width="960" height="300" aria-hidden="true">
  <rect class="chosen tile" x="496" y="-16" width="160" height="140"/>
  <rect class="link tile" x="496" y="140" width="160" height="176"/>
  <rect class="tint tile" x="672" y="-16" width="40" height="332"/>
  <clipPath id="slab"><rect x="728" y="-16" width="248" height="332" rx="7"/></clipPath>
  <rect class="action tile" x="728" y="-16" width="248" height="332"/>
  <g clip-path="url(#slab)"><text class="num" x="746" y="238">5–3</text></g>
</svg>
<h1>Oregon Matchbook</h1>
<p>Report a dual, approve the other side, post the score.</p>
</div>
""")
print("written")
