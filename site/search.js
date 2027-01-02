// Buscador local: todo ocurre en el navegador, no se envía nada.
(function (root) {
  "use strict";

  var URL_PATTERNS = [
    /\/dp\/([A-Z0-9]{10})/i,              // Amazon
    /\/gp\/product\/([A-Z0-9]{10})/i,     // Amazon
    /\/gp\/aw\/d\/([A-Z0-9]{10})/i,       // Amazon móvil
    /\/item\/(\d{8,})/,                   // AliExpress
    /\/itm\/(?:[^\/?#]*\/)?(\d{9,})/,     // eBay
    /goods_id=(\d{6,})/,                  // Temu
    /-g-(\d{6,})\.html/,                  // Temu
    /-p-(\d{6,})\.html/,                  // Shein
    /\/listing\/(\d{6,})/,                // Etsy
    /-(\d{9,})(?:[?#]|$)/,                // Allegro y otros "slug-123456789"
    /\/p\/[^\/]+\/(\d{12,})/              // Bol.com
  ];

  var ALERT_URL = "https://ec.europa.eu/safety-gate-alerts/screen/webReport/alertDetail/";

  function gtin14(s) {
    var d = String(s).replace(/\D/g, "");
    if ([8, 12, 13, 14].indexOf(d.length) === -1) return null;
    while (d.length < 14) d = "0" + d;
    return d;
  }

  function isUrl(q) {
    return /^(https?:\/\/|www\.)/i.test(q) || /^[a-z0-9-]+(\.[a-z0-9-]+)+\//i.test(q);
  }

  // Devuelve los tokens a buscar en `keys` (minúsculas o GTIN-14).
  function tokensOf(q) {
    q = String(q || "").trim();
    if (!q) return [];
    var out = [];
    if (isUrl(q)) {
      // These platforms have distinct listing IDs. Parse the host and path
      // first so generic slug patterns don't mistake a Fruugo variant ID
      // (or a query-string number) for a listing ID.
      var url;
      try { url = new URL(/^https?:\/\//i.test(q) ? q : "https://" + q); }
      catch (e) { return []; }
      var host = url.hostname.toLowerCase(), path = url.pathname, id;
      if (/(^|\.)kaufland\.[a-z]{2,3}$/.test(host)) {
        id = path.match(/^\/product\/(\d{6,})\/?$/);
        return id ? [id[1]] : [];
      }
      if (/(^|\.)fruugo\.[a-z]{2,3}(?:\.[a-z]{2})?$/.test(host)) {
        id = path.match(/\/p-(\d{6,}-\d{6,})\/?$/);
        // Reports contain both the bare product-variant pair and the p- prefix.
        return id ? [id[1], "p-" + id[1]] : [];
      }
      if (/(^|\.)cdiscount\.com$/.test(host)) {
        id = path.match(/\/f-\d+-([a-z0-9]{6,})\.html$/i);
        return id ? [id[1].toLowerCase()] : [];
      }
      URL_PATTERNS.forEach(function (re) {
        var m = q.match(re);
        if (m) out.push(m[1].toLowerCase());
      });
      return dedupe(out);
    }
    q.split(/[\s,;]+/).forEach(function (t) {
      t = t.replace(/^[^A-Za-z0-9]+|[^A-Za-z0-9_-]+$/g, "");
      if (t.length < 6) return;
      var g = /^\d+$/.test(t) ? gtin14(t) : null;
      if (g) out.push(g);
      out.push(t.toLowerCase());
      // AliExpress "producto-variante"
      if (/^\d{10,}-\d+$/.test(t)) out.push(t.split("-")[0]);
    });
    return dedupe(out);
  }

  function dedupe(xs) {
    var seen = {}, out = [];
    xs.forEach(function (x) { if (!seen[x]) { seen[x] = 1; out.push(x); } });
    return out;
  }

  // Búsqueda por texto en marca, nombre, modelo y tipo de producto.
  function textSearch(data, q, limit) {
    var words = String(q).toLowerCase().split(/\s+/).filter(function (w) { return w.length >= 2; });
    if (!words.length) return [];
    var hits = [];
    Object.keys(data.alerts).forEach(function (id) {
      var a = data.alerts[id];
      var hay = [a.b, a.n, a.m, a.pr].join(" ").toLowerCase();
      if (words.every(function (w) { return hay.indexOf(w) !== -1; })) hits.push(id);
    });
    hits.sort(function (x, y) { return (data.alerts[y].d || "").localeCompare(data.alerts[x].d || ""); });
    return hits.slice(0, limit || 50);
  }

  // {mode: "id"|"text"|"none", tokens, ids}
  function search(data, q) {
    var tokens = tokensOf(q), ids = [];
    tokens.forEach(function (t) { (data.keys[t] || []).forEach(function (id) { ids.push(id); }); });
    ids = dedupe(ids);
    if (ids.length) return { mode: "id", tokens: tokens, ids: ids };
    if (!isUrl(q)) {
      var t = textSearch(data, q, 50);
      if (t.length) return { mode: "text", tokens: tokens, ids: t };
    }
    return { mode: "none", tokens: tokens, ids: [] };
  }

  var api = { gtin14: gtin14, tokensOf: tokensOf, search: search, textSearch: textSearch };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.SGL = api;

  // ---- Interfaz (solo en el navegador) ----
  if (typeof document === "undefined") return;

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }

  function card(id, a) {
    var c = el("article", "alert");
    var h = el("h3");
    var link = el("a", null, (a.pr || "Product") + (a.b ? " · " + a.b : ""));
    link.href = a.u || ALERT_URL + id; link.rel = "noopener"; link.target = "_blank";
    h.appendChild(link);
    c.appendChild(h);
    if (a.n) c.appendChild(el("p", "name", a.n + (a.m ? " (model " + a.m + ")" : "")));
    c.appendChild(el("p", "risk", (a.rl || "") + (a.r ? ": " + a.r : "")));
    if (a.dg) c.appendChild(el("p", "danger", a.dg));
    var meta = [a.d, a.co, a.c].filter(Boolean).join(" · ");
    c.appendChild(el("p", "meta", meta));
    if (a.l.length) {
      var ls = a.l.map(function (l) {
        var s = l.p === "Other" ? (l.shop || "web shop") : l.p;
        return l.ids.length ? s + " " + l.ids.join(", ") : s;
      });
      c.appendChild(el("p", "listings", "Sold on: " + ls.join(" / ")));
    }
    if (a.me.length) c.appendChild(el("p", "measures", "Measures: " + a.me.join(", ")));
    if (a.e.length) c.appendChild(el("p", "ean", "Barcode: " + a.e.join(", ")));
    c.appendChild(el("p", "ref", "Safety Gate alert " + id));
    return c;
  }

  function show(data, q) {
    var box = document.getElementById("results");
    box.textContent = "";
    if (!q.trim()) return;
    var r = search(data, q);
    var msg;
    if (r.mode === "id") msg = r.ids.length + " alert(s) match that listing ID or barcode.";
    else if (r.mode === "text") msg = "No listing ID or barcode matched. " + r.ids.length +
      " alert(s) mention those words (brand, name or model), so check that it is really the same product.";
    else msg = "No match in " + Object.keys(data.alerts).length + " alerts (" + data.date_from + " to " +
      data.date_to + "). That does not mean the product is safe: many alerts have no listing ID and clones are sold under other IDs.";
    box.appendChild(el("p", "summary " + r.mode, msg));
    r.ids.forEach(function (id) { box.appendChild(card(id, data.alerts[id])); });
  }

  document.addEventListener("DOMContentLoaded", function () {
    var form = document.getElementById("search"), input = document.getElementById("q");
    var status = document.getElementById("status");
    fetch("data/search.json").then(function (r) { return r.json(); }).then(function (data) {
      status.textContent = "";
      form.addEventListener("submit", function (ev) {
        ev.preventDefault();
        history.replaceState(null, "", "#q=" + encodeURIComponent(input.value));
        show(data, input.value);
      });
      var m = location.hash.match(/^#q=(.*)$/);
      if (m) { input.value = decodeURIComponent(m[1]); show(data, input.value); }
    }).catch(function () { status.textContent = "Could not load the data file."; });
  });
})(this);
