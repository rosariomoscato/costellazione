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

  function CostellazionePage() {
    const [stato, setStato] = hooks.useState(null);
    const [errore, setErrore] = hooks.useState(null);
    const [domanda, setDomanda] = hooks.useState("");
    const [risposta, setRisposta] = hooks.useState(null);
    const [attesa, setAttesa] = hooks.useState(false);
    const [html, setHtml] = hooks.useState("");
    const [query, setQuery] = hooks.useState("");
    const [ricerca, setRicerca] = hooks.useState(null);
    const [cercaInCorso, setCercaInCorso] = hooks.useState(false);

    function lanciaRicerca() {
      const testo = query.trim();
      if (!testo) return;
      setCercaInCorso(true);
      setRicerca(null);
      api("/cerca", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ domanda: testo }) })
        .then(setRicerca)
        .catch(function (e) { setRicerca({ ok: false, errore: String(e) }); })
        .finally(function () { setCercaInCorso(false); });
    }

    hooks.useEffect(function () {
      api("/stato").then(setStato).catch(function (e) { setErrore(String(e)); });
      // La pagina incorporata la chiede l'interfaccia madre, che e' firmata: un iframe che la
      // chiedesse da solo non porta il gettone di sessione e riceverebbe "Unauthorized".
      SDK.authedFetch(BASE + "/app").then(function (r) { return r.text(); }).then(setHtml)
        .catch(function (e) { setHtml("<p style='padding:12px;color:#f88'>Pagina non caricata: " + String(e) + "</p>"); });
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
      React.createElement("section", { style: Object.assign({}, riquadro, { marginTop: "14px" }) },
        React.createElement("div", { style: etichetta }, "Pagina servita dal backend, dentro la scheda (incognita B)"),
        React.createElement("iframe", {
          title: "Costellazione",
          srcDoc: html || "<p style='padding:12px;font:14px system-ui;color:#8f9cc4'>Carico la pagina…</p>",
          sandbox: "allow-scripts allow-same-origin",
          style: { width: "100%", height: "300px", border: "0", borderRadius: "8px", marginTop: "8px", background: "#070b18" },
        })));
  }

  window.__HERMES_PLUGINS__.register("costellazione", CostellazionePage);
})();
