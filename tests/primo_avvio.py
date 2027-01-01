import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

root = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(root / 'lib'), str(root / 'dashboard')]
import plugin_api as p

with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {}, clear=False):
    os.environ.pop('COSTELLAZIONE_RADICE', None)
    casa = Path(tmp)
    p._casa = lambda: casa
    with patch.object(Path, 'home', return_value=casa):
        assert p.stato()['configurazione'].get('primo_avvio') is True
        assert p.pagina_integra()['primo_avvio']
        pre = casa / 'astronomy'
        pre.mkdir()
        (pre / 'mia.md').write_text('originale')
        from contextlib import contextmanager
        originale = Path.open

        @contextmanager
        def chiusura_fallita(path, *args, **kwargs):
            with originale(path, *args, **kwargs) as stream:
                yield stream
            if path.suffix == '.toml':
                raise OSError('disco pieno alla chiusura')

        with patch.object(Path, 'open', chiusura_fallita):
            assert not p.prova_demo()['ok']
        assert not p._file_configurazione().exists(), 'TOML residuo dopo errore'
        assert not list(casa.glob('astronomy-*'))
        assert p.pagina_integra()['primo_avvio']
        r = p.prova_demo()
        assert r['ok'], r
        copia = Path(r['cartella'])
        assert copia.parent == casa and copia != pre
        assert len(list(copia.rglob('*.md'))) == 9 and (copia / 'moons/tides.md').is_file()
        assert (pre / 'mia.md').read_text() == 'originale'
        assert not p.stato()['configurazione']['primo_avvio']
        assert p.stato()['configurazione']['collezione'] == 'astronomy'
        assert not p.prova_demo()['ok'] and p._api_nucleo().radice == copia
        assert p.pagina_integra()['ok'] and 'Tides' in p.pagina_integra()['html']
        assert not p.imposta_collezione(p.Collezione(collezione='a b'))['ok']
        assert p.imposta_collezione(p.Collezione(collezione='astro_2'))['ok']
        assert p.stato()['configurazione']['collezione'] == 'astro_2'
        p._file_configurazione().unlink()
        p._NUCLEO_API = None
        (casa / 'second-brain').mkdir()
        assert not p.prova_demo()['ok'] and not p._file_configurazione().exists()
print('OK primo avvio, demo, protezione archivio e raccolta')
