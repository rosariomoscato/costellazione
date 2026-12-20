/* Costellazione: scheda della dashboard di Hermes (Fase 1: ricerca e chat col nucleo, configurazione esplicita).
   Contratto dell'host: uno script che registra una pagina React con
   window.__HERMES_PLUGINS__.register(<nome>, Pagina) usando l'SDK dell'host. */
(function () {
  const SDK = window.__HERMES_PLUGIN_SDK__;
  if (!SDK || !window.__HERMES_PLUGINS__) return;
  const React = SDK.React;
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

  function disegna(g, nodi, archi, pos, dpr, w, h, hoverId, sceltoId, principali) {
    g.setTransform(dpr, 0, 0, dpr, 0, 0);
    g.clearRect(0, 0, w, h);
    g.lineWidth = 1; g.strokeStyle = "rgba(140,160,255,0.38)";
    archi.forEach(function (e) {
      const a = pos[e[0]], b = pos[e[1]];
      if (!a || !b) return;
      g.beginPath(); g.moveTo(a.x, a.y); g.lineTo(b.x, b.y); g.stroke();
    });
    g.font = "11px system-ui, sans-serif"; g.textBaseline = "middle";
    nodi.forEach(function (v) {
      const p = pos[v.id];
      if (!p) return;
      const r = 1.8 + Math.min(7, v.grado * 0.45), c = coloreGruppo(v.gruppo), attivo = v.id === sceltoId || v.id === hoverId;
      g.beginPath(); g.fillStyle = c; g.globalAlpha = attivo ? 1 : 0.9;
      g.shadowColor = c; g.shadowBlur = attivo ? 14 : 4 + v.grado; g.arc(p.x, p.y, r, 0, 6.283); g.fill(); g.shadowBlur = 0;
      g.globalAlpha = 1;
      if (attivo || principali.has(v.id)) {
        const etichetta = v.titolo.length > 30 ? v.titolo.slice(0, 29) + "…" : v.titolo;
        g.lineWidth = 3; g.strokeStyle = "rgba(7,11,24,0.9)"; g.strokeText(etichetta, p.x + r + 4, p.y);   // alone scuro: leggibile sulle linee
        g.fillStyle = attivo ? "#fff" : "rgba(225,232,255,0.92)";
        g.fillText(etichetta, p.x + r + 4, p.y);
      }
    });
  }

  function Cielo(props) {
    const hooks = SDK.hooks, React = SDK.React, api = props.api;
    const [mappa, setMappa] = hooks.useState(null);
    const [nota, setNota] = hooks.useState(null);
    const tela = hooks.useRef(null);
    const interno = hooks.useRef({ pos: null, frame: 0, iter: 0, hoverId: null, sceltoId: null, nodi: [], archi: [], principali: new Set() });

    function sonda() {   // chiede la mappa; finché è in costruzione ripete
      api("/mappa").then(function (m) {
        setMappa(m);
        if (m.ok && m.stato === "in_corso") setTimeout(sonda, 1000);
      }).catch(function (e) { setMappa({ ok: false, stato: "errore", errore: String(e) }); });
    }
    hooks.useEffect(function () { sonda(); }, []);

    hooks.useEffect(function () {   // arrivate le stelle: le dispone in una ventina di fotogrammi, poi quasi ferma
      if (!mappa || !mappa.nodi || !mappa.nodi.length || !tela.current) return;
      const st = interno.current;
      st.nodi = mappa.nodi; st.archi = mappa.archi || []; st.iter = 0;
      st.principali = new Set(mappa.nodi.slice().sort(function (a, b) { return b.grado - a.grado; }).slice(0, 10).map(function (v) { return v.id; }));
      function fotogramma() {
        const c = tela.current;
        if (!c) return;
        const dpr = window.devicePixelRatio || 1, w = c.clientWidth, h = c.clientHeight;
        if (c.width !== Math.round(w * dpr) || c.height !== Math.round(h * dpr)) { c.width = Math.round(w * dpr); c.height = Math.round(h * dpr); }
        st.pos = disponi(st.nodi, st.archi, w, h, st.iter < 240 ? 12 : 1, st.pos);
        st.iter += 12;
        disegna(c.getContext("2d"), st.nodi, st.archi, st.pos, dpr, w, h, st.hoverId, st.sceltoId, st.principali);
        st.frame = requestAnimationFrame(fotogramma);
      }
      cancelAnimationFrame(st.frame);
      st.pos = null;
      st.frame = requestAnimationFrame(fotogramma);
      return function () { cancelAnimationFrame(st.frame); };
    }, [mappa && mappa.firma, mappa && mappa.nodi && mappa.nodi.length]);

    function vicino(e) {   // la stella più vicina al mouse, entro 14 px
      const c = tela.current, st = interno.current;
      if (!st.pos || !c) return null;
      const r = c.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top;
      let meglio = null, dm = 14 * 14;
      st.nodi.forEach(function (v) {
        const p = st.pos[v.id], d = (p.x - x) * (p.x - x) + (p.y - y) * (p.y - y);
        if (d < dm) { dm = d; meglio = v; }
      });
      return meglio;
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
      React.createElement("div", { style: { display: "flex", justifyContent: "space-between", alignItems: "center" } },
        React.createElement("div", { style: props.etichetta }, "La costellazione"),
        mappa && mappa.stato === "pronta" ? React.createElement("button", { style: props.bottone, onClick: ridisegna }, "Ridisegna") : null),
      React.createElement("p", { style: Object.assign({}, etichette, { margin: "6px 0 8px" }) }, testo),
      React.createElement("canvas", {
        ref: tela,
        style: { display: "block", width: "100%", height: "340px", cursor: "pointer", borderRadius: "8px" },
        onMouseMove: function (e) { const v = vicino(e); interno.current.hoverId = v ? v.id : null; },
        onMouseLeave: function () { interno.current.hoverId = null; },
        onClick: function (e) { const v = vicino(e); if (v) apri(v); },
      }),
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

    function carica() {
      api("/impostazioni").then(function (m) {
        setImp(m);
        if (!giaScritti.current) { setCartella(m.cartella || ""); setCollezione(m.collezione || ""); giaScritti.current = true; }
        if (m.indice && m.indice.stato === "in_corso") setTimeout(carica, 1500);
      }).catch(function (e) { setImp({ ok: false, errore: String(e) }); });
    }
    hooks.useEffect(function () { carica(); }, []);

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
      React.createElement("div", { style: { display: "flex", gap: "8px", alignItems: "center", marginTop: "12px" } },
        React.createElement("button", { style: props.bottone, onClick: lanciaIndicizza, disabled: ind.stato === "in_corso" }, ind.stato === "in_corso" ? "Indicizzazione in corso…" : "Indicizza la cartella"),
        React.createElement("button", { style: props.bottone, onClick: function () { giaScritti.current = true; carica(); } }, "Verifica di nuovo"),
        React.createElement("span", { style: secondario }, ind.stato === "pronta" ? "Indice aggiornato." : ind.stato === "errore" ? "Errore: " + (ind.errore || "") : ind.stato === "in_corso" ? (ind.righe && ind.righe.length ? ind.righe[ind.righe.length - 1] : "avvio…") : "Aggiorna l'indice dopo aver cambiato le note. Primo avvio: scarica il modello, pochi minuti.")),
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

  function CostellazionePage() {
    const [stato, setStato] = hooks.useState(null);
    const [errore, setErrore] = hooks.useState(null);
    const [domanda, setDomanda] = hooks.useState("");
    const [risposta, setRisposta] = hooks.useState(null);
    const [attesa, setAttesa] = hooks.useState(false);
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
    }, []);

    function chiedi() {
      const testo = domanda.trim();
      if (!testo) return;
      setAttesa(true);
      setRisposta(null);
      api("/chiedi", {
        method: "POST",
        headers: { "Content-Type": "application/json" },   // senza questa il backend riceve testo e non un oggetto
        body: JSON.stringify({ domanda: testo }),
      })
        .then(setRisposta)
        .catch(function (e) { setRisposta({ ok: false, errore: String(e) }); })
        .finally(function () { setAttesa(false); });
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
      React.createElement("h2", { style: { margin: "0 0 4px", fontSize: "18px" } }, "Costellazione"),
      React.createElement("p", { style: { margin: "0 0 14px", color: "var(--ui-text-secondary, #aab4d8)" } },
        "Il tuo Second Brain per documenti e note: ricerca per significato e chat con citazioni."),
      React.createElement(Cielo, { api: api, riquadro: riquadro, etichetta: etichetta, codice: codice, bottone: bottone, suCerca: lanciaRicerca }),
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
          React.createElement("div", { style: etichetta }, "Chiedi al Second Brain (citazioni, modello di Hermes)"),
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
      React.createElement(Impostazioni, { api: api, riquadro: riquadro, etichetta: etichetta, codice: codice, bottone: bottone }));
  }

  window.__HERMES_PLUGINS__.register("costellazione", CostellazionePage);
})();
