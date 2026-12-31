/* Costellazione: scheda della dashboard di Hermes (Fase 1: ricerca e chat col nucleo, configurazione esplicita).
   Contratto dell'host: uno script che registra una pagina React con
   window.__HERMES_PLUGINS__.register(<nome>, Pagina) usando l'SDK dell'host. */
(function () {
  const SDK = window.__HERMES_PLUGIN_SDK__;
  if (!SDK || !window.__HERMES_PLUGINS__) return;
  const React = SDK.React;
  const ARCO = "data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSI5NiIgaGVpZ2h0PSI5NiIgdmlld0JveD0iMCAwIDk2IDk2Ij48cmVjdCB3aWR0aD0iOTYiIGhlaWdodD0iOTYiIHJ4PSIyMSIgZmlsbD0iIzEwMUYzMyIvPjxwYXRoIGQ9Ik03MCAyNiA0NCAxNyAyMCAzNiAyMiA2MyA0OCA3OSA3NCA2NiIgZmlsbD0ibm9uZSIgc3Ryb2tlPSIjOEZENkZBIiBzdHJva2Utd2lkdGg9IjEwIiBzdHJva2UtbGluZWpvaW49InJvdW5kIiBzdHJva2UtbGluZWNhcD0icm91bmQiLz48Y2lyY2xlIGN4PSI0NCIgY3k9IjE3IiByPSI4IiBmaWxsPSIjRjhGNUVCIi8+PGNpcmNsZSBjeD0iMjAiIGN5PSIzNiIgcj0iNyIgZmlsbD0iI0Y4RjVFQiIvPjxjaXJjbGUgY3g9IjIyIiBjeT0iNjMiIHI9IjciIGZpbGw9IiNGOEY1RUIiLz48Y2lyY2xlIGN4PSI0OCIgY3k9Ijc5IiByPSI4IiBmaWxsPSIjRjhGNUVCIi8+PGNpcmNsZSBjeD0iNzQiIGN5PSI2NiIgcj0iOCIgZmlsbD0iI0Y4RjVFQiIvPjxwYXRoIHRyYW5zZm9ybT0idHJhbnNsYXRlKDcwIDI2KSBzY2FsZSgwLjk1KSIgZmlsbD0iI0ZGQkE3NyIgZD0iTTAgLTIxIFEzIC00IDIwIDAgUTMgNCAwIDIxIFEtMyA0IC0yMCAwIFEtMyAtNCAwIC0yMVoiLz48L3N2Zz4=";
  const hooks = SDK.hooks;
  const BASE = "/api/plugins/costellazione";

  function api(path, options) {
    // fetchJSON dell'SDK: gestisce l'autenticazione in entrambe le modalita' della dashboard
    return SDK.fetchJSON(BASE + path, options);
  }

  // ----- la costellazione: stelle (le note) e legami (link e somiglianze) su un canvas -----

  const PALETTE = ["#7aa2ff", "#ff8fa3", "#8be9b3", "#ffd479", "#c792ea", "#7fe0e6", "#f0a35e", "#9ad0ff"];
  function coloreGruppo(g) {
    let h = 0;
    for (let i = 0; i < g.length; i++) h = (h * 31 + g.charCodeAt(i)) >>> 0;
    return PALETTE[h % PALETTE.length];
  }

  // Disposizione: repulsione tra tutte le stelle, molle sui legami, gravita' verso il centro; si raffredda.
  function disponi(nodi, archi, w, h, iterazioni, pos) {
    const n = nodi.length;
    if (!pos) {
      pos = {};
      nodi.forEach(function (v, i) {
        const a = i * 2.399963, r = Math.min(w, h) * 0.36 * Math.sqrt((i + 0.5) / n);
        pos[v.id] = { x: w / 2 + Math.cos(a) * r, y: h / 2 + Math.sin(a) * r, vx: 0, vy: 0 };
      });
    }
    const k = Math.sqrt((w * h) / Math.max(n, 1)) * 0.55;
    for (let it = 0; it < iterazioni; it++) {
      const t = 0.9 * (1 - it / Math.max(iterazioni, 1)) + 0.02;
      for (let i = 0; i < n; i++) {
        for (let j = i + 1; j < n; j++) {
          const a = pos[nodi[i].id], b = pos[nodi[j].id];
          let dx = a.x - b.x, dy = a.y - b.y, d2 = dx * dx + dy * dy;
          if (d2 < 1) { dx = ((i * 7 + j * 3) % 11) - 5; dy = ((i * 5 + j * 7) % 11) - 5; d2 = dx * dx + dy * dy + 1; }
          const d = Math.sqrt(d2), f = (k * k) / d2 * t, fx = dx / d * f, fy = dy / d * f;
          a.vx += fx; a.vy += fy; b.vx -= fx; b.vy -= fy;
        }
      }
      archi.forEach(function (e) {
        const a = pos[e[0]], b = pos[e[1]];
        if (!a || !b) return;
        const dx = b.x - a.x, dy = b.y - a.y, d = Math.sqrt(dx * dx + dy * dy) || 1, f = (d - k) * 0.03 * t;
        a.vx += dx / d * f; a.vy += dy / d * f; b.vx -= dx / d * f; b.vy -= dy / d * f;
      });
      nodi.forEach(function (v) {
        const p = pos[v.id];
        p.vx += (w / 2 - p.x) * 0.003 * t; p.vy += (h / 2 - p.y) * 0.003 * t; p.vx *= 0.5; p.vy *= 0.5; p.x += p.vx; p.y += p.vy;
      });
    }
    return pos;
  }

  // La vista: zoom (scala) e spostamento (ox, oy) applicati al disegno e ai clic. Trasforma una coordinata
  // della mappa in una coordinata del canvas.
  function proietta(vista, w, h, x, y) {
    return [w / 2 + (x - w / 2) * vista.scala + vista.ox, h / 2 + (y - h / 2) * vista.scala + vista.oy];
  }
  function deproietta(vista, w, h, x, y) {
    return [(x - vista.ox - w / 2) / vista.scala + w / 2, (y - vista.oy - h / 2) / vista.scala + h / 2];
  }

  function disegna(g, nodi, archi, pos, dpr, w, h, hoverId, sceltoId, principali, vista) {
    vista = vista || { scala: 1, ox: 0, oy: 0 };
    g.setTransform(dpr, 0, 0, dpr, 0, 0);
    g.clearRect(0, 0, w, h);
    g.lineWidth = 1; g.strokeStyle = "rgba(140,160,255,0.38)";
    archi.forEach(function (e) {
      const a = pos[e[0]], b = pos[e[1]];
      if (!a || !b) return;
      const pa = proietta(vista, w, h, a.x, a.y), pb = proietta(vista, w, h, b.x, b.y);
      g.beginPath(); g.moveTo(pa[0], pa[1]); g.lineTo(pb[0], pb[1]); g.stroke();
    });
    g.font = "11px system-ui, sans-serif"; g.textBaseline = "middle";
    // Le stelle: prima le altre, cosi' quella sotto il mouse resta sopra.
    const ordine = nodi.slice().sort(function (a, b) { return (a.id === sceltoId || a.id === hoverId ? 1 : 0) - (b.id === sceltoId || b.id === hoverId ? 1 : 0); });
    const raggio = function (v) { return (1.8 + Math.min(7, v.grado * 0.45)) * Math.sqrt(vista.scala); };
    ordine.forEach(function (v) {
      const p = pos[v.id];
      if (!p) return;
      const q = proietta(vista, w, h, p.x, p.y), r = raggio(v), c = coloreGruppo(v.gruppo), attivo = v.id === sceltoId || v.id === hoverId;
      g.beginPath(); g.fillStyle = c; g.globalAlpha = attivo ? 1 : 0.9;
      g.shadowColor = c; g.shadowBlur = attivo ? 14 : 4 + v.grado; g.arc(q[0], q[1], r, 0, 6.283); g.fill(); g.shadowBlur = 0;
      g.globalAlpha = 1;
    });
    // Le etichette: mai due che si accavallano. Sempre quella della stella attiva; poi le piu' collegate;
    // quando si ingrandisce entrano anche le altre (piu' spazio, piu' nomi).
    const occupate = [];
    const candidati = nodi.slice().sort(function (a, b) {
      const pa = a.id === sceltoId ? 3 : a.id === hoverId ? 2 : 0, pb = b.id === sceltoId ? 3 : b.id === hoverId ? 2 : 0;
      return pb - pa || b.grado - a.grado;
    });
    candidati.forEach(function (v) {
      const attivo = v.id === sceltoId || v.id === hoverId;
      const voluta = attivo || principali.has(v.id) || vista.scala >= 1.6;
      if (!voluta) return;
      const p = pos[v.id];
      if (!p) return;
      const q = proietta(vista, w, h, p.x, p.y), r = raggio(v);
      if (q[0] < -40 || q[0] > w + 40 || q[1] < -20 || q[1] > h + 20) return;
      const testo = v.titolo.length > 34 ? v.titolo.slice(0, 33) + "…" : v.titolo;
      const x = q[0] + r + 4, y = q[1], lw = g.measureText(testo).width, lh = 12;
      const riquadro = [x - 2, y - lh / 2, x + lw + 2, y + lh / 2];
      if (!attivo && occupate.some(function (o) { return riquadro[0] < o[2] && riquadro[2] > o[0] && riquadro[1] < o[3] && riquadro[3] > o[1]; })) return;
      occupate.push(riquadro);
      g.lineWidth = 3; g.strokeStyle = "rgba(7,11,24,0.9)"; g.strokeText(testo, x, y);   // alone scuro: leggibile sulle linee
      g.fillStyle = attivo ? "#fff" : "rgba(225,232,255,0.92)";
      g.fillText(testo, x, y);
    });
  }

  function Cielo(props) {
    const hooks = SDK.hooks, React = SDK.React, api = props.api;
    const [mappa, setMappa] = hooks.useState(null);
    const [nota, setNota] = hooks.useState(null);
    const tela = hooks.useRef(null);
    const interno = hooks.useRef({ pos: null, frame: 0, iter: 0, hoverId: null, sceltoId: null, nodi: [], archi: [], principali: new Set(),
                                    vista: { scala: 1, ox: 0, oy: 0 }, trascina: null, spostato: 0, ridisegna: null });

    function sonda() {   // chiede la mappa; finché è in costruzione ripete
      api("/mappa").then(function (m) {
        setMappa(m);
        if (m.ok && m.stato === "in_corso") setTimeout(sonda, 1000);
      }).catch(function (e) { setMappa({ ok: false, stato: "errore", errore: String(e) }); });
    }
    hooks.useEffect(function () { sonda(); }, []);

    hooks.useEffect(function () {   // arrivate le stelle: le dispone in una ventina di fotogrammi, poi quasi ferma
      if (!mappa || !mappa.nodi || !mappa.nodi.length || !tela.current) return;
      const st = interno.current, c = tela.current;   // c: il canvas, usato anche dal listener della rotella qui sotto
      st.nodi = mappa.nodi; st.archi = mappa.archi || []; st.iter = 0;
      st.principali = new Set(mappa.nodi.slice().sort(function (a, b) { return b.grado - a.grado; }).slice(0, 10).map(function (v) { return v.id; }));
      function misure() {
        const c = tela.current;
        const dpr = window.devicePixelRatio || 1, w = c.clientWidth, h = c.clientHeight;
        if (c.width !== Math.round(w * dpr) || c.height !== Math.round(h * dpr)) { c.width = Math.round(w * dpr); c.height = Math.round(h * dpr); }
        return [dpr, w, h];
      }
      function ridisegnaOra() {   // un solo fotogramma, quando serve (mouse, zoom, trascinamento, ridimensionamento)
        if (!tela.current || !st.pos) return;
        const m = misure();
        disegna(tela.current.getContext("2d"), st.nodi, st.archi, st.pos, m[0], m[1], m[2], st.hoverId, st.sceltoId, st.principali, st.vista);
      }
      st.ridisegna = ridisegnaOra;
      function fotogramma() {   // la disposizione gira per una trentina di fotogrammi, poi si ferma: niente CPU a vuoto
        const c = tela.current;
        if (!c) return;
        const m = misure();
        st.pos = disponi(st.nodi, st.archi, m[1], m[2], 12, st.pos);
        st.iter += 12;
        ridisegnaOra();
        if (st.iter < 288) st.frame = requestAnimationFrame(fotogramma); else st.frame = 0;
      }
      cancelAnimationFrame(st.frame);
      st.pos = null;
      st.iter = 0;
      st.vista = { scala: 1, ox: 0, oy: 0 };
      st.frame = requestAnimationFrame(fotogramma);
      const alRidimensionamento = function () { ridisegnaOra(); };
      window.addEventListener("resize", alRidimensionamento);
      // Lo zoom con la rotella: listener nativo (React registra wheel come passivo, e la pagina scorrerebbe).
      const allaRotella = function (ev) {
        ev.preventDefault();
        const m = misure(), v = st.vista, r = c.getBoundingClientRect();
        const px = ev.clientX - r.left, py = ev.clientY - r.top;
        const nuova = Math.min(4, Math.max(0.5, v.scala * (ev.deltaY < 0 ? 1.12 : 0.89)));
        if (nuova === v.scala) return;
        // il punto sotto il mouse resta fermo
        const k = nuova / v.scala;
        v.ox = px - m[1] / 2 - (px - m[1] / 2 - v.ox) * k;
        v.oy = py - m[2] / 2 - (py - m[2] / 2 - v.oy) * k;
        v.scala = nuova;
        ridisegnaOra();
      };
      c.addEventListener("wheel", allaRotella, { passive: false });
      return function () { cancelAnimationFrame(st.frame); window.removeEventListener("resize", alRidimensionamento); c.removeEventListener("wheel", allaRotella); };
    }, [mappa && mappa.firma, mappa && mappa.nodi && mappa.nodi.length]);

    function vicino(e) {   // la stella più vicina al mouse (nello schermo), entro 14 px
      const c = tela.current, st = interno.current;
      if (!st.pos || !c) return null;
      const r = c.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top;
      let meglio = null, dm = 14 * 14;
      st.nodi.forEach(function (v) {
        const p = st.pos[v.id], q = proietta(st.vista, c.clientWidth, c.clientHeight, p.x, p.y);
        const d = (q[0] - x) * (q[0] - x) + (q[1] - y) * (q[1] - y);
        if (d < dm) { dm = d; meglio = v; }
      });
      return meglio;
    }
    function muovi(e) {
      const st = interno.current;
      const v = vicino(e);
      st.hoverId = v ? v.id : null;
      if (st.trascina) {
        st.vista.ox = st.trascina.ox + (e.clientX - st.trascina.x);
        st.vista.oy = st.trascina.oy + (e.clientY - st.trascina.y);
        st.spostato += Math.abs(e.movementX || 0) + Math.abs(e.movementY || 0);
      }
      if (st.ridisegna) st.ridisegna();
    }
    function apri(v) {
      interno.current.sceltoId = v.id;
      setNota({ titolo: v.titolo, percorso: v.percorso, testo: "…" });
      api("/nota?percorso=" + encodeURIComponent(v.percorso)).then(function (n) {
        let testo = n.testo || "";
        if (testo.startsWith("---")) {   // il frontmatter (tags, date) non serve nell'anteprima
          const fine = testo.indexOf("\n---", 3);
          if (fine > 0) testo = testo.slice(fine + 4).replace(/^\s+/, "");
        }
        setNota(Object.assign({ titolo: v.titolo }, n, { testo: testo }));
      }).catch(function (e) { setNota({ ok: false, errore: String(e) }); });
    }
    function ridisegna() {
      setMappa({ ok: true, stato: "in_corso", fatto: 0, totale: mappa.totale });
      api("/mappa/riavvia", { method: "POST" }).then(function () { setTimeout(sonda, 800); }).catch(function (e) { setMappa({ ok: false, stato: "errore", errore: String(e) }); });
    }

    const testo = !mappa ? "…"
      : !mappa.ok ? "Errore: " + mappa.errore
      : mappa.stato === "in_corso" ? "Sto disegnando la costellazione… " + mappa.fatto + "/" + mappa.totale + " note"
      : mappa.stato === "errore" ? "Errore: " + mappa.errore
      : mappa.nodi.length + " stelle · " + mappa.archi.length + " legami (" + mappa.espliciti + " dai link tra le note, " + mappa.semantici + " per somiglianza) · aggiornata alle " + mappa.aggiornato.slice(-5);
    const etichette = { fontSize: "12px", color: "var(--ui-text-secondary, #aab4d8)" };
    return React.createElement("section", { style: props.riquadro },
      React.createElement("div", { style: { display: "flex", justifyContent: "space-between", alignItems: "center", gap: "8px" } },
        React.createElement("div", { style: props.etichetta }, "La costellazione"),
        React.createElement("div", { style: { display: "flex", gap: "6px" } },
          React.createElement("button", { style: props.bottone, onClick: props.suGrande,
            title: "La costellazione a tutto schermo: ricerca, lettura delle note e chat" }, "Apri grande"),
          mappa && mappa.stato === "pronta" ? React.createElement("button", { style: props.bottone, onClick: function () { const st = interno.current; st.vista = { scala: 1, ox: 0, oy: 0 }; if (st.ridisegna) st.ridisegna(); } }, "Reimposta la vista") : null,
          mappa && mappa.stato === "pronta" ? React.createElement("button", { style: props.bottone, onClick: ridisegna }, "Ridisegna") : null)),
      React.createElement("p", { style: Object.assign({}, etichette, { margin: "6px 0 8px" }) }, testo),
      React.createElement("canvas", {
        ref: tela,
        style: { display: "block", width: "100%", height: "340px", cursor: "grab", borderRadius: "8px", touchAction: "none" },
        onMouseDown: function (e) { const st = interno.current; st.trascina = { x: e.clientX, y: e.clientY, ox: st.vista.ox, oy: st.vista.oy }; st.spostato = 0; },
        onMouseMove: muovi,
        onMouseUp: function () { interno.current.trascina = null; },
        onMouseLeave: function () { const st = interno.current; st.hoverId = null; st.trascina = null; if (st.ridisegna) st.ridisegna(); },
        onClick: function (e) { const st = interno.current; if (st.spostato > 4) return; const v = vicino(e); if (v) apri(v); },
      }),
      React.createElement("p", { style: Object.assign({}, etichette, { margin: "6px 0 0" }) }, "Rotella per ingrandire, trascina per spostarti, clic su una stella per leggerla. Ingrandendo compaiono più nomi."),
      nota ? React.createElement("div", { style: { marginTop: "10px" } },
        React.createElement("div", { style: { display: "flex", gap: "8px", alignItems: "center", flexWrap: "wrap" } },
          React.createElement("strong", null, nota.titolo || nota.percorso),
          React.createElement("span", { style: etichette }, nota.percorso || ""),
          React.createElement("button", { style: props.bottone, onClick: function () { props.suCerca(nota.titolo); } }, "Cerca questa nota"),
          React.createElement("button", { style: props.bottone, onClick: function () { setNota(null); interno.current.sceltoId = null; } }, "Chiudi")),
        React.createElement("pre", { style: Object.assign({}, props.codice, { maxHeight: "260px", overflow: "auto" }) },
          nota.testo || nota.errore || "")) : null);
  }

  // ----- configurazione e installazione guidata: controlli, comandi, cartella, indicizzazione -----

  function Impostazioni(props) {
    const hooks = SDK.hooks, React = SDK.React, api = props.api;
    const [imp, setImp] = hooks.useState(null);
    const [cartella, setCartella] = hooks.useState("");
    const [collezione, setCollezione] = hooks.useState("");
    const [messaggio, setMessaggio] = hooks.useState(null);
    const [copiato, setCopiato] = hooks.useState("");
    const giaScritti = hooks.useRef(false);
    const [diag, setDiag] = hooks.useState(null);            // CPU o GPU, documenti da ricalcolare, stima del tempo
    const [inCorsoDa, setInCorsoDa] = hooks.useState(null);  // quando e' partita l'indicizzazione (per i minuti trascorsi)
    const [adesso, setAdesso] = hooks.useState(Date.now());

    hooks.useEffect(function () {   // qmd doctor impiega qualche secondo: si chiede a parte, una volta
      api("/diagnosi").then(function (d) { setDiag(d && d.ok && d.diagnosi ? d.diagnosi : { ok: false }); })
        .catch(function () { setDiag({ ok: false }); });
    }, []);

    function carica() {
      api("/impostazioni").then(function (m) {
        setImp(m);
        if (!giaScritti.current) { setCartella(m.cartella || ""); setCollezione(m.collezione || ""); giaScritti.current = true; }
        setInCorsoDa(function (v) { return m.indice && m.indice.stato === "in_corso" ? (v || Date.now()) : null; });
        if (m.indice && m.indice.stato === "in_corso") setTimeout(carica, 1500);
      }).catch(function (e) { setImp({ ok: false, errore: String(e) }); });
    }
    hooks.useEffect(function () { carica(); }, []);
    hooks.useEffect(function () {   // l'orologio dei minuti trascorsi corre solo mentre indicizza
      if (!inCorsoDa) return;
      const t = setInterval(function () { setAdesso(Date.now()); }, 5000);
      return function () { clearInterval(t); };
    }, [!!inCorsoDa]);

    function salva(quale) {
      const corpo = quale === "cartella" ? { cartella: cartella } : { collezione: collezione };
      api("/impostazioni/" + quale, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(corpo) })
        .then(function (r) {
          setMessaggio(r.ok ? { ok: true, testo: "Salvato in " + r.file + ". La scheda usa subito il nuovo valore." } : { ok: false, testo: r.errore });
          carica();
        })
        .catch(function (e) { setMessaggio({ ok: false, testo: String(e) }); });
    }
    function lanciaIndicizza() {
      api("/indicizza", { method: "POST" }).then(function () {
        setInCorsoDa(Date.now());
        setImp(Object.assign({}, imp, { indice: { stato: "in_corso", righe: [], errore: null } }));
        setTimeout(carica, 1200);
      }).catch(function (e) { setMessaggio({ ok: false, testo: String(e) }); });
    }
    function copia(testo, chiave) {
      navigator.clipboard.writeText(testo).then(function () { setCopiato(chiave); setTimeout(function () { setCopiato(""); }, 1500); })
        .catch(function () { setCopiato(""); });
    }

    if (!imp) return React.createElement("section", { style: props.riquadro }, React.createElement("div", { style: props.etichetta }, "Configurazione e installazione"), React.createElement("p", { style: { fontSize: "13px" } }, "…"));
    if (!imp.ok) return React.createElement("section", { style: props.riquadro }, React.createElement("div", { style: props.etichetta }, "Configurazione e installazione"), React.createElement("p", { style: { color: "#f88" } }, "Errore: " + imp.errore));
    const secondario = { fontSize: "12px", color: "var(--ui-text-secondary, #aab4d8)" };
    const riga = { display: "flex", alignItems: "center", gap: "10px", padding: "5px 0", borderBottom: "1px solid var(--ui-stroke-secondary, #2a3350)" };
    const voce = { display: "flex", gap: "8px", alignItems: "center", margin: "6px 0" };
    const segno = function (ok) { return React.createElement("span", { style: { color: ok ? "#8be9b3" : "#ff8fa3", fontWeight: "700", width: "18px" } }, ok ? "✓" : "✗"); };
    const ind = imp.indice || { stato: "ferma", righe: [] };
    return React.createElement("section", { style: Object.assign({}, props.riquadro, { marginTop: "14px" }) },
      React.createElement("div", { style: props.etichetta }, "Configurazione e installazione"),
      React.createElement("div", { style: { marginTop: "8px" } },
        React.createElement("div", { style: riga }, segno(imp.node.ok), React.createElement("span", null, "Node 22 o superiore"), React.createElement("span", { style: secondario }, imp.node.versione || "non trovato")),
        React.createElement("div", { style: riga }, segno(imp.qmd.ok), React.createElement("span", null, "QMD (il motore di ricerca)"), React.createElement("span", { style: secondario }, imp.qmd.versione || "non trovato")),
        React.createElement("div", { style: riga }, segno(imp.motore.ok), React.createElement("span", null, "Motore in esecuzione"), React.createElement("span", { style: secondario }, imp.motore.ok ? imp.motore.url + (imp.motore.tempo ? " · " + imp.motore.tempo + " s" : "") : "non risponde: " + (imp.motore.errore || ""))),
        React.createElement("div", { style: riga }, segno(!diag || !diag.ok ? true : diag.dispositivo !== "cpu"), React.createElement("span", null, "Velocità del calcolo dei vettori"),
          React.createElement("span", { style: diag && diag.ok && diag.dispositivo === "cpu" ? Object.assign({}, secondario, { color: "#f2b35c" }) : secondario, title: diag && diag.suggerimento ? diag.suggerimento : "" },
            !diag ? "… (controllo in corso: può metterci un paio di minuti)" : !diag.ok ? "non determinata" : diag.dispositivo === "cpu" ? "CPU" + (diag.core ? " (" + diag.core + " core matematici): lenta senza GPU" : " (lenta senza GPU)") : diag.dispositivo === "gpu" ? "GPU: pochi minuti anche per archivi grandi" : "dispositivo sconosciuto")),
        React.createElement("div", { style: riga }, segno(imp.note > 0), React.createElement("span", null, "Cartella delle note"), React.createElement("span", { style: secondario }, imp.cartella + " · " + imp.note + " file Markdown · collezione \"" + imp.collezione + "\" · configurazione: " + imp.sorgente + (imp.sorgente === "file" ? " (" + imp.file_configurazione + ")" : "")))),
      React.createElement("div", { style: { display: "grid", gridTemplateColumns: "1fr 1fr", gap: "12px", marginTop: "10px" } },
        React.createElement("div", null,
          React.createElement("div", { style: secondario }, "Cartella delle note (percorso completo)"),
          React.createElement("div", { style: voce },
            React.createElement("input", { value: cartella, placeholder: "C:/Users/te/note", style: { flex: "1", padding: "6px 8px", borderRadius: "7px", border: "1px solid var(--ui-stroke-secondary, #2a3350)", background: "transparent", color: "inherit", fontSize: "13px" }, onChange: function (e) { setCartella(e.target.value); } }),
            React.createElement("button", { style: props.bottone, onClick: function () { salva("cartella"); } }, "Salva la cartella"))),
        React.createElement("div", null,
          React.createElement("div", { style: secondario }, "Collezione QMD (il nome con cui il motore conosce la cartella)"),
          React.createElement("div", { style: voce },
            React.createElement("input", { value: collezione, style: { flex: "1", padding: "6px 8px", borderRadius: "7px", border: "1px solid var(--ui-stroke-secondary, #2a3350)", background: "transparent", color: "inherit", fontSize: "13px" }, onChange: function (e) { setCollezione(e.target.value); } }),
            React.createElement("button", { style: props.bottone, onClick: function () { salva("collezione"); } }, "Salva la collezione")))),
      messaggio ? React.createElement("p", { style: { fontSize: "13px", color: messaggio.ok ? "#8be9b3" : "#ff8fa3", margin: "8px 0 0" } }, messaggio.testo) : null,
      diag && diag.ok && ind.stato !== "in_corso" ? React.createElement("p", { style: { fontSize: "12px", margin: "10px 0 0", color: "var(--ui-text-secondary, #aab4d8)" } },
        "Prima di indicizzare: " + diag.stima.testo + (diag.documenti ? " · " + diag.documenti + " documenti con il vettore aggiornato" : "") + ". QMD ricalcola solo i documenti cambiati.") : null,
      React.createElement("div", { style: { display: "flex", gap: "8px", alignItems: "center", marginTop: "12px" } },
        React.createElement("button", { style: props.bottone, onClick: lanciaIndicizza, disabled: ind.stato === "in_corso" }, ind.stato === "in_corso" ? "Indicizzazione in corso…" : "Indicizza la cartella"),
        React.createElement("button", { style: props.bottone, onClick: function () { giaScritti.current = true; carica(); } }, "Verifica di nuovo"),
        React.createElement("span", { style: secondario }, ind.stato === "pronta" ? "Indice aggiornato." + (ind.secondi && ind.secondi.embed ? " Vettori calcolati in " + Math.round(ind.secondi.embed / 60) + " min." : "") : ind.stato === "errore" ? "Errore: " + (ind.errore || "") : ind.stato === "in_corso" ? (inCorsoDa ? "in corso da " + Math.max(0, Math.round((adesso - inCorsoDa) / 60000)) + " min · " : "") + (ind.righe && ind.righe.length ? ind.righe[ind.righe.length - 1] : "avvio…") : "Aggiorna l'indice dopo aver cambiato le note. Primo avvio: scarica il modello, pochi minuti.")),
      ind.righe && ind.righe.length ? React.createElement("pre", { style: Object.assign({}, props.codice, { maxHeight: "140px", overflow: "auto", marginTop: "8px" }) }, ind.righe.join("\n")) : null,
      React.createElement("details", { style: { marginTop: "10px" } },
        React.createElement("summary", { style: Object.assign({}, secondario, { cursor: "pointer" }) }, "Comandi da copiare, se preferisci fare a mano"),
        (imp.comandi || []).map(function (c, i) {
          return React.createElement("div", { key: i, style: { margin: "8px 0" } },
            React.createElement("div", { style: secondario }, c.titolo),
            React.createElement("div", { style: voce },
              React.createElement("code", { style: Object.assign({}, props.codice, { flex: "1", padding: "6px 8px", borderRadius: "6px", border: "1px solid var(--ui-stroke-secondary, #2a3350)" }) }, c.comando),
              React.createElement("button", { style: props.bottone, onClick: function () { copia(c.comando, String(i)); } }, copiato === String(i) ? "Copiato" : "Copia")));
        })));
  }

  // ----- la pagina grande: il modello della costellazione del second brain, incorporato nella scheda -----
  function PaginaGrande(props) {
    // La velatura viene attaccata direttamente al body della dashboard: dentro la scheda resterebbe nel livello
    // grafico del contenuto e la barra laterale di Hermes le starebbe sopra, qualunque z-index si scelga.
    hooks.useEffect(function () {
      const velatura = document.createElement("div");
      velatura.setAttribute("data-costellazione", "grande");
      Object.assign(velatura.style, { position: "fixed", inset: 0, zIndex: 2147483000, background: "#070b18", display: "flex",
                                      flexDirection: "column", fontFamily: "system-ui, sans-serif", color: "#dfe6ff", fontSize: "13px" });
      const bara = document.createElement("div");
      Object.assign(bara.style, { display: "flex", alignItems: "center", justifyContent: "space-between", gap: "12px", padding: "8px 14px",
                                  flex: "0 0 auto", borderBottom: "1px solid #1d2748", background: "#070b18" });
      const titolo = document.createElement("span"); titolo.textContent = "Costellazione · a tutto schermo";
      const suggerimento = document.createElement("span"); suggerimento.textContent = "Esc per tornare alla scheda"; suggerimento.style.color = "#8f9cc4";
      const chiudi = document.createElement("button"); chiudi.textContent = "✕ Torna alla scheda";
      Object.assign(chiudi.style, { fontSize: "12px", padding: "4px 10px", cursor: "pointer", background: "transparent", color: "#dfe6ff",
                                    border: "1px solid #2a3350", borderRadius: "6px" });
      chiudi.addEventListener("click", props.chiudi);
      const logo = document.createElement("img");
      logo.src = ARCO; logo.alt = ""; logo.width = logo.height = 22;
      titolo.prepend(logo);
      logo.style.cssText = "vertical-align:middle;margin-right:8px";
      bara.append(titolo, suggerimento, chiudi);
      const errore = document.createElement("div");
      Object.assign(errore.style, { padding: "18px", color: "#f88", display: "none" });
      const cornice = document.createElement("iframe");
      cornice.title = "Costellazione";
      // allow-forms: senza, il browser blocca l'invio del form della chat (il clic su "Chiedi" non faceva nulla);
      // allow-popups: i link alle fonti e ai siti si aprono in una finestra nuova.
      cornice.setAttribute("sandbox", "allow-scripts allow-same-origin allow-forms allow-popups allow-popups-to-escape-sandbox");
      Object.assign(cornice.style, { flex: "1 1 auto", width: "100%", border: 0, background: "#070b18", opacity: 0 });
      velatura.append(bara, errore, cornice);
      document.body.appendChild(velatura);
      function tasto(ev) { if (ev.key === "Escape") props.chiudi(); }
      document.addEventListener("keydown", tasto);
      let vivo = true;
      // La pagina si scarica con la sessione della dashboard (un iframe non ha il gettone) e si mette in srcdoc;
      // dentro, il suo adattatore usa window.parent.__HERMES_PLUGIN_SDK__.authedFetch per le chiamate.
      SDK.authedFetch("/api/plugins/costellazione/pagina")
        .then(function (r) { if (!r.ok) throw new Error("HTTP " + r.status); return r.text(); })
        .then(function (t) { if (vivo) { cornice.srcdoc = t; cornice.style.opacity = 1; } })
        .catch(function (e) { if (vivo) { errore.style.display = "block"; errore.textContent = "Errore: " + e; } });
      return function () { vivo = false; document.removeEventListener("keydown", tasto); velatura.remove(); };
    }, []);
    return null;
  }

  function InterruttoreRisposta(props) {
    // Due posizioni: "Veloce" (ragionamento spento) e "Ragionata" (l'impostazione di Hermes). Si salva nella configurazione.
    const veloce = props.valore === "none";
    const inAttesa = props.valore === null;
    const base = {
      padding: "3px 10px", fontSize: "12px", borderRadius: "0", border: "0", lineHeight: "1.5",
      background: "transparent", color: "inherit", opacity: ".8", cursor: inAttesa ? "wait" : "pointer",
    };
    const attivo = Object.assign({}, base, {
      background: "var(--ui-text, #dfe6ff)", color: "var(--ui-bg, #0d1226)", fontWeight: "600", opacity: "1",
    });
    return React.createElement("div", {
      title: "Veloce: il modello risponde subito, senza ragionare prima. Ragionata: pensa prima di rispondere, con " +
             "l'impostazione di Hermes. La scelta resta salvata nella configurazione del plugin.",
      style: {
        display: "inline-flex", flexShrink: "0", border: "1px solid var(--ui-stroke-secondary, #2a3350)",
        borderRadius: "7px", overflow: "hidden", opacity: inAttesa ? ".45" : "1",
      },
    },
      React.createElement("button", { type: "button", style: veloce ? attivo : base, onClick: function () { props.onScegli(true); } }, "Veloce"),
      React.createElement("button", { type: "button", style: veloce ? base : attivo, onClick: function () { props.onScegli(false); } }, "Ragionata"));
  }

  function CostellazionePage() {
    const [stato, setStato] = hooks.useState(null);
    const [errore, setErrore] = hooks.useState(null);
    const [grande, setGrande] = hooks.useState(false);
    const [domanda, setDomanda] = hooks.useState("");
    const [risposta, setRisposta] = hooks.useState(null);
    const [attesa, setAttesa] = hooks.useState(false);
    const [ragionamento, setRagionamento] = hooks.useState(null);   // "none" = Veloce, "" = Ragionata, null = non ancora letta
    const [query, setQuery] = hooks.useState("");
    const [ricerca, setRicerca] = hooks.useState(null);
    const [cercaInCorso, setCercaInCorso] = hooks.useState(false);

    function lanciaRicerca(testoOpzionale) {
      const testo = String(testoOpzionale || query || "").trim();
      if (!testo) return;
      if (testoOpzionale) setQuery(testo);
      setCercaInCorso(true);
      setRicerca(null);
      api("/cerca", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ domanda: testo }) })
        .then(setRicerca)
        .catch(function (e) { setRicerca({ ok: false, errore: String(e) }); })
        .finally(function () { setCercaInCorso(false); });
    }

    hooks.useEffect(function () {
      api("/stato").then(setStato).catch(function (e) { setErrore(String(e)); });
      // la prima domanda di un processo nuovo paga l'avvio a freddo del modello: lo scalda subito, in background
      api("/pagina/riscalda", { method: "POST" }).catch(function () {});
      api("/preferenze").then(function (p) { if (p && p.ok) setRagionamento(p.ragionamento || ""); }).catch(function () {});
    }, []);

    function scegliRisposta(veloce) {
      if (ragionamento === null) return;             // preferenza non ancora letta
      if (veloce === (ragionamento === "none")) return;   // gia' in quella posizione: non si riscrive il file
      setRagionamento(null);                         // in attesa della risposta del backend
      api("/preferenze/ragionamento", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ragionamento: veloce ? "none" : "" }),
      })
        .then(function (r) { setRagionamento(r && r.ok ? (r.ragionamento || "") : "?"); })
        .catch(function () { setRagionamento("?"); });
    }

    async function chiedi() {
      const testo = domanda.trim();
      if (!testo || attesa) return;
      setAttesa(true);
      setRisposta({ok: true, risposta: "Cerco i passaggi…"});
      const dati = {ok: true, risposta: "", fonti: []};
      let fine = false, lettore;
      function evento(blocco) {
        const tipo = /^event: *([^\r\n]+)/m.exec(blocco);
        const corpo = /^data: *([^\r\n]+)/m.exec(blocco);
        if (!tipo || !corpo) return;
        const d = JSON.parse(corpo[1]);
        switch (tipo[1]) {
          case "passaggi": dati.fonti = d.citazioni; dati.tempo_recupero = d.tempo_recupero; break;
          case "attesa": dati.secondi = d.s; break;
          case "pezzo": dati.risposta += d.t; break;
          case "senza_contesto": dati.risposta = d.risposta; break;
          case "errore": throw new Error(d.errore);
          case "fine": dati.modello = d.modello; dati.provider = d.provider; fine = true; break;
          default: return;
        }
        setRisposta({...dati, risposta: dati.risposta || (fine ? "Nessun testo ricevuto" :
          "Preparo la risposta…" + (dati.secondi ? " " + dati.secondi + " s" : ""))});
      }
      try {
        const rispostaHttp = await SDK.authedFetch(BASE + "/pagina/chiedi", {
          method: "POST", headers: {"Content-Type":"application/json"}, body: JSON.stringify({domanda: testo}),
        });
        if (!rispostaHttp.ok || !rispostaHttp.body) throw new Error("Chat non disponibile: " + rispostaHttp.status);
        lettore = rispostaHttp.body.getReader();
        const decoder = new TextDecoder();
        let residuo = "";
        while (!fine) {
          const {value, done} = await lettore.read();
          residuo += decoder.decode(value, {stream: !done});
          const blocchi = residuo.split(/\r?\n\r?\n/);
          residuo = blocchi.pop();
          for (const blocco of blocchi) evento(blocco);
          if (done && !fine) throw new Error("Risposta interrotta prima della conclusione");
        }
      } catch (e) {
        setRisposta({ok: false, errore: String(e.message || e)});
      } finally {
        if (lettore) lettore.cancel().catch(function () {});
        setAttesa(false);
      }
    }

    const griglia = { display: "grid", gridTemplateColumns: "1fr 1fr", gap: "14px", marginTop: "14px" };
    const riquadro = {
      border: "1px solid var(--ui-stroke-secondary, #2a3350)",
      borderRadius: "10px",
      padding: "14px",
      background: "var(--ui-bg-secondary, transparent)",
    };
    const etichetta = { fontSize: "12px", textTransform: "uppercase", letterSpacing: ".06em", color: "var(--ui-text-tertiary, #8f9cc4)" };
    const codice = { fontSize: "13px", overflowX: "auto", whiteSpace: "pre-wrap" };
    const bottone = {
      marginTop: "8px", fontSize: "12px", padding: "4px 10px", cursor: "pointer",
      background: "var(--ui-bg-secondary, transparent)", color: "var(--ui-text, inherit)",
      border: "1px solid var(--ui-stroke-secondary, #2a3350)", borderRadius: "6px",
    };

    return React.createElement("div", { style: { padding: "18px", fontSize: "14px" } },
      React.createElement("h2", { style: { margin: "0 0 4px", fontSize: "18px" } },
        React.createElement("img", { src: ARCO, alt: "", width: 26, height: 26, style: { display: "inline-block", verticalAlign: "middle", marginRight: 8 } }), "Costellazione"),
      React.createElement("p", { style: { margin: "0 0 14px", color: "var(--ui-text-secondary, #aab4d8)" } },
        "Il tuo Second Brain per documenti e note: ricerca per significato e chat con citazioni."),
      React.createElement(Cielo, { api: api, riquadro: riquadro, etichetta: etichetta, codice: codice, bottone: bottone, suCerca: lanciaRicerca,
                                   suGrande: function () { setGrande(true); } }),
      React.createElement("div", { style: griglia },
        React.createElement("section", { style: riquadro },
          React.createElement("div", { style: etichetta }, "Stato del backend"),
          React.createElement("pre", { style: codice }, errore ? "Errore: " + errore : stato ? JSON.stringify(stato, null, 2) : "…"),
          React.createElement("button", {
            style: bottone, onClick: function () {
              api("/ricarica", { method: "POST" }).then(setStato).catch(function (e) { setErrore(String(e)); });
            },
          }, "Rileggi la configurazione")),
        React.createElement("section", { style: riquadro },
          React.createElement("div", { style: { display: "flex", justifyContent: "space-between", alignItems: "center", gap: "8px" } },
            React.createElement("div", { style: etichetta }, "Chiedi al Second Brain (citazioni, modello di Hermes)"),
            React.createElement(InterruttoreRisposta, { valore: ragionamento, onScegli: scegliRisposta })),
          React.createElement("div", { style: { display: "flex", gap: "8px", marginTop: "8px" } },
            React.createElement("input", {
              value: domanda,
              placeholder: "Fammi una domanda",
              style: { flex: "1", padding: "7px 9px", borderRadius: "7px", border: "1px solid var(--ui-stroke-secondary, #2a3350)", background: "transparent", color: "inherit" },
              onChange: function (e) { setDomanda(e.target.value); },
              onKeyDown: function (e) { if (e.key === "Enter") chiedi(); },
            }),
            React.createElement("button", { onClick: chiedi, disabled: attesa, style: { padding: "7px 12px", borderRadius: "7px" } }, attesa ? "…" : "Chiedi")),
          React.createElement("div", { style: codice }, risposta ? (risposta.ok
            ? React.createElement("div", null,
                React.createElement("div", { style: { whiteSpace: "pre-wrap" } }, risposta.risposta),
                (risposta.fonti || []).length ? React.createElement("ol", { style: { margin: "8px 0 0", padding: "0 0 0 18px", fontSize: "12px" } },
                  risposta.fonti.map(function (f) { return React.createElement("li", { key: f.n }, f.titolo + (f.id ? "  (" + f.id + ")" : "")); })) : null,
                React.createElement("div", { style: { marginTop: "8px", fontSize: "12px", color: "var(--ui-text-tertiary, #8f9cc4)" } },
                  [risposta.modello, risposta.provider].filter(Boolean).join(" · ") + (risposta.tempo_recupero ? " · recupero " + risposta.tempo_recupero + " s" : "")))
            : React.createElement("div", { style: { color: "#f88" } }, "Errore: " + risposta.errore)) : null))),
      React.createElement("section", { style: Object.assign({}, riquadro, { marginTop: "14px" }) },
        React.createElement("div", { style: etichetta }, "Ricerca semantica con il nucleo di Costellazione"),
        React.createElement("div", { style: { display: "flex", gap: "8px", marginTop: "8px" } },
          React.createElement("input", {
            value: query,
            placeholder: "Cerca negli articoli (per significato)",
            style: { flex: "1", padding: "7px 9px", borderRadius: "7px", border: "1px solid var(--ui-stroke-secondary, #2a3350)", background: "transparent", color: "inherit" },
            onChange: function (e) { setQuery(e.target.value); },
            onKeyDown: function (e) { if (e.key === "Enter") lanciaRicerca(); },
          }),
          React.createElement("button", { onClick: lanciaRicerca, disabled: cercaInCorso, style: { padding: "7px 12px", borderRadius: "7px" } }, cercaInCorso ? "…" : "Cerca")),
        React.createElement("ul", { style: { margin: "10px 0 0", padding: "0 0 0 18px" } },
          (ricerca && ricerca.ok ? ricerca.articoli : []).map(function (a) {
            return React.createElement("li", { key: a.id, style: { marginBottom: "6px" } },
              a.titolo,
              React.createElement("span", { style: { display: "block", fontSize: "12px", color: "var(--ui-text-tertiary, #8f9cc4)" } },
                (a.snippets || "").slice(0, 160) + (ricerca.tempo ? "  (" + ricerca.tempo + " s)" : "")));
          }),
          ricerca && !ricerca.ok ? React.createElement("li", { style: { color: "#f88" } }, "Errore: " + ricerca.errore) : null)),
      React.createElement(Impostazioni, { api: api, riquadro: riquadro, etichetta: etichetta, codice: codice, bottone: bottone }),
      grande ? React.createElement(PaginaGrande, { chiudi: function () { setGrande(false); }, bottone: bottone }) : null);
  }

  window.__HERMES_PLUGINS__.register("costellazione", CostellazionePage);
})();