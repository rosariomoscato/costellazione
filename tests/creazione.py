"""Prova su documenti temporanei, mai sul profilo personale."""
from pathlib import Path
import sys, tempfile, zipfile
root = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(root/'lib'), str(root/'dashboard')]
import plugin_api as p
from costellazione_core import pagina

with tempfile.TemporaryDirectory() as tmp:
    casa = Path(tmp)
    p._casa = lambda: casa
    src = casa/'fonti'
    dst = casa/'uscita'
    src.mkdir(); dst.mkdir()
    (src/'Uno.md').write_text('# Musica\nStudio della musica barocca', encoding='utf8')
    (src/'Due.txt').write_text('La musica barocca a Roma.', encoding='utf8')
    (src/'foto.png').write_bytes(b'')
    with zipfile.ZipFile(src/'Tre.docx','w') as z:
        z.writestr('word/document.xml','<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:p><w:r><w:t>Documento di prova</w:t></w:r></w:p></w:document>')
    originale = {f.name:f.read_bytes() for f in src.iterdir()}
    assert hasattr(p,'prepara_brain'), 'manca la preparazione del nuovo archivio'
    def prepara(d=dst): return p.prepara_brain(p.NuovoBrain(fonti=str(src),destinazione=str(d)))
    assert not prepara(src)['ok']
    a = prepara()
    assert a['ok'] and a['numero']==3 and a['esclusi']==1 and not list(dst.iterdir()), a
    def crea(): return p.crea_brain(p.ConfermaBrain(gettone=a['gettone']))
    (src/'Due.txt').write_text('Modificato',encoding='utf8')
    assert not crea()['ok'] and not list(dst.iterdir())
    (src/'Due.txt').write_bytes(originale['Due.txt'])
    a = prepara(); b = crea(); assert b['ok'], b
    base = Path(b['cartella']); assert base.parent == dst and base.name=='Second Brain'
    assert not crea()['ok'], "il gettone di creazione e' monouso"
    dopo = prepara()
    assert dopo['ok'] and dopo['modo'] == 'aggiorna' and dopo['numero'] == 0 and dopo['gettone'] is None, dopo   # nessuna novita
    assert originale == {f.name:f.read_bytes() for f in src.iterdir()}
    assert not (casa/'costellazione.toml').exists()
    dati=pagina.dati(None,base)
    assert len(dati['nodi'])==len(dati['fonti_archi'])==len(dati['fonti'])==3, dati
    assert dati['archi'] and all((base/f['id']).is_file() for f in dati['fonti'])
    assert any('Documento di prova' in n['corpo'] for n in dati['nodi'])
    for nome in ('raw','wiki'):
        assert not p.imposta_cartella(p.Cartella(cartella=str(base/nome)))['ok'], 'scegliere la radice'
    assert not (casa/'costellazione.toml').exists()
    if '--qmd' in sys.argv:
        import os, subprocess
        from costellazione_core import avvio
        qmd = avvio.trova_qmd()
        assert qmd['ok']
        os.environ.update(INDEX_PATH=str(casa/'test.sqlite'), QMD_CONFIG_DIR=str(casa/'config'),
                          XDG_CACHE_HOME=str(casa/'cache'), SB_QMD_AMBIENTE='')
        avvio.trova_qmd = lambda *a, **k: qmd
        assert hasattr(p,'attiva_brain'), 'manca la registrazione QMD su conferma'
        esito = p.attiva_brain(p.ConfermaBrain(gettone=b['gettone']))
        assert esito['ok'] and (casa/'test.sqlite').is_file(), esito
        assert p._api_nucleo().radice==base and p._api_nucleo().opzione('SB_QMD_COLLEZIONE')==esito['collezione']
        out = subprocess.run(qmd['comando']+['search','barocca','-c',esito['collezione'],'--json'],
                             cwd=casa, capture_output=True, timeout=45, check=True)
        assert b'wiki/documenti/' in out.stdout and b'/raw/' not in out.stdout, out.stdout[:200]
        assert not p.attiva_brain(p.ConfermaBrain(gettone=b['gettone']))['ok']
        print('OK QMD: indice locale temporaneo, ricerca barocca, nessun duplicato raw')
    print('OK: anteprima, esclusioni, modifica, collisione, originali, DOCX, fonti e legami')
