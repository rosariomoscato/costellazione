"""Compilazione: solo documenti sintetici, client isolato."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import sys, json
root = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(root/'lib'), str(root/'dashboard')]
import plugin_api as p
from costellazione_core.clienti import ClienteHermes
from costellazione_core.pagina import dati

with TemporaryDirectory() as tmp, patch.object(ClienteHermes,'completa') as llm:
    casa = Path(tmp)
    p._casa = lambda: casa
    src, dst = casa/'privata', casa/'archivi'
    src.mkdir(); dst.mkdir()
    for i, ora in enumerate(['15','16']):
        (src/f'riservato{i}.txt').write_text(f'Il concerto inizia alle {ora}.',encoding='utf8')
    def prepara(): return p.prepara_brain(p.NuovoBrain(fonti=str(src),destinazione=str(dst)))
    a = prepara()
    assert 'stima' in a, 'manca la stima preventiva'
    assert a['stima']['disponibile'] and a['stima']['token_input']>0 and not llm.called
    def crea(): return p.crea_brain(p.ConfermaBrain(gettone=a['gettone'],intelligente=True))
    with patch.object(p._modulo_installato('creazione'),'estrai',return_value='Testo estratto diverso'):
        assert not crea()['ok'] and not llm.called, 'consenso vincolato al testo effettivo'
    a=prepara()
    llm.return_value = ('non json',{})
    assert not crea()['ok'] and not list(dst.iterdir())
    assert not crea()['ok'] and llm.call_count==1
    assert 'riservato' not in str(llm.call_args) and 'privata' not in str(llm.call_args)
    a=prepara()
    llm.side_effect=RuntimeError('segreto-da-non-mostrare')
    e=crea(); assert not e['ok'] and 'segreto' not in str(e) and not list(dst.iterdir())
    llm.side_effect=None
    a=prepara()
    risposta={'schede':[{'id':i,'sintesi':f'Concerto alle {14+i}.','concetti':['musica']} for i in [1,2]],
              'temi':[{'titolo':'Concerto','testo':'Le fonti indicano orari diversi.', 'fonti':[1,9], 'divergenza':'15 oppure 16'}]}
    llm.return_value=(json.dumps(risposta),{'modello':'test'})
    assert not crea()['ok'] and not list(dst.iterdir())
    a=prepara(); risposta['temi'][0]['fonti']=[1,2]
    llm.return_value=(json.dumps(risposta),{'modello':'test'})
    esito=crea(); assert esito['ok'],esito
    base=Path(esito['cartella']); vista=dati(None,base)
    assert len(vista['nodi'])==3 and len(vista['fonti_archi'])==4 and len(vista['archi'])>=2
    assert '15 oppure 16' in (base/'wiki/documenti/doc-003.md').read_text(encoding='utf8')
    assert not (casa/'costellazione.toml').exists()
    (src/'lungo.md').write_text('A'*30000); dst=casa/'altri'; dst.mkdir(); a=prepara()
    assert not a['stima']['disponibile'] and not crea()['ok'] and not list(dst.iterdir())
    print('OK stima, consenso, errori, fonti, concetti, confronto e limiti')
