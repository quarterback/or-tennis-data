/* @ds-bundle: {"format":4,"namespace":"ORMatchbook","components":[{"name":"Button"},{"name":"Input"},{"name":"Select"},{"name":"Dialog"},{"name":"Badge"},{"name":"Alert"},{"name":"Tabs"},{"name":"FlightCard"},{"name":"SectionHead"},{"name":"Abbr"},{"name":"MatchTotal"},{"name":"Wordmark"}]} */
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
  function Abbr(p) { return h("span", { className: cx("mb-abbr", p.large && "mb-abbr-lg") }, p.children); }
  /* FlightCard: one box score card per flight. row: {a, b, win: 'W'|'L'|'', sets: [[home, away]...], tb: {setIndex: loserPoints}, status}. The coach's team is always the top line; games show from each side. */
  function FlightCard(p) {
    var r = p.row, doubles = p.section === "Doubles", missing = !r.a || !r.win, n = Math.max(r.sets.length, 2);
    var status = r.status || (r.win ? "Final" : (r.a ? "In progress" : ""));
    function line(k) {
      var won = r.win === (k ? "L" : "W"), name = k ? r.b : r.a, blank = k ? "Opponent pending" : (doubles ? "Add pair" : "Add player");
      var cells = []; for (var i = 0; i < n; i++) (function (i) {
        var s = r.sets[i]; if (!s) { cells.push(h("td", { key: i, className: "mb-set" })); return; }
        var v = s[k], o = s[1 - k], tb = r.tb && r.tb[i];
        if (v === "UF") { cells.push(h("td", { key: i, className: "mb-set" }, h("span", { className: "mb-uf" }, "UF"))); return; }
        cells.push(h("td", { key: i, className: "mb-set" }, v, tb == null ? null : h("sup", null, v > o ? Math.max(7, tb + 2) : tb)));
      })(i);
      return h("tr", { key: k, className: cx(won && "mb-won", k && "mb-bottom") },
        h("th", { scope: "row", className: "mb-name" }, h("span", null, h("span", { className: "mb-tri", "aria-hidden": "true" }), h(Abbr, null, k ? p.awayAbbr : p.homeAbbr),
          h("span", { className: "mb-nm" }, name || h("span", { className: "mb-slot" }, blank)), won ? h("span", { className: "mb-sr" }, ", winner") : null)), cells);
    }
    var heads = []; for (var i = 0; i < n; i++) heads.push(h("th", { key: i, scope: "col", className: "mb-setno" }, h("span", { className: "mb-sr" }, "Set "), i + 1));
    return h("button", { type: "button", className: cx("mb-flight", missing && "mb-needs"), "aria-label": "No. " + p.position + " " + p.section.toLowerCase(), onClick: function () { if (p.onOpen) p.onOpen(); } },
      h("table", null, h("thead", null,
        h("tr", null, h("th", { scope: "col", colSpan: n + 1, className: "mb-head" }, "No. " + p.position + " " + p.section)),
        h("tr", null, h("th", { scope: "col", className: "mb-status" }, status), heads)),
        h("tbody", null, line(0), line(1))));
  }
  /* MatchTotal: the two schools either side of the auto calculated total. action is the blocker button label (Assign 3 slots) until nothing is missing, then Post result or Approve result. */
  function MatchTotal(p) {
    return h("div", { className: "mb-total-wrap" }, h("h1", { className: "mb-total", style: { margin: 0 } },
      h("span", { className: "mb-side" }, h(Abbr, { large: true }, p.homeAbbr), h("span", { className: "mb-team" }, p.home)),
      h("strong", { className: "mb-num" }, h("span", { className: "mb-home" }, p.a), "–", h("span", { className: "mb-away" }, p.b)),
      h("span", { className: "mb-side" }, h(Abbr, { large: true }, p.awayAbbr), h("span", { className: "mb-team" }, p.away))),
      p.meta ? h("p", { className: "mb-help", style: { margin: "8px 0 0" } }, p.meta) : null,
      p.action ? h("div", { className: "mb-total-action" }, h(Button, { onClick: p.onAction }, p.action)) : null);
  }
  function SectionHead(p) { return h("h2", { className: "mb-section" }, p.children); }
  function Wordmark(p) { return h("span", { className: "mb-wordmark" }, p.mark ? h("img", { src: p.mark, alt: "", width: 17, height: 38 }) : null, "Oregon Matchbook"); }
  window.ORMatchbook = { Button: Button, Input: Input, Select: Select, Dialog: Dialog, DialogHeader: DialogHeader, DialogTitle: DialogTitle, DialogDescription: DialogDescription, DialogFooter: DialogFooter, Badge: Badge, Alert: Alert, Tabs: Tabs, FlightCard: FlightCard, SectionHead: SectionHead, Abbr: Abbr, MatchTotal: MatchTotal, Wordmark: Wordmark, Icon: Icon };
})();
