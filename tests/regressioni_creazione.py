"""Attivazione e frontmatter: solo archivio temporaneo e QMD simulato."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

root = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(root/'lib'), str(root/'dashboard')]
import plugin_api as p
from costellazione_core import creazione, pagina


class Attivazione(unittest.TestCase):
    def setUp(self):
        casa = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.base = casa/'Archivio prova'
        creazione.crea(self.base, [('a.txt', b'a', 'a')])
        self.enterContext(patch.object(p, '_casa', return_value=casa))
        self.enterContext(patch.object(p, '_api_nucleo'))
        avvio = self.enterContext(patch.object(p, '_nucleo')).return_value.avvio
        avvio.trova_qmd.return_value = {'ok': True, 'comando': ['node', 'qmd']}
        avvio.ambiente_qmd.return_value = {'INDEX_PATH': str(casa/'indice')}
        self.cmd = self.enterContext(patch.object(subprocess, 'run'))
        self.salva = self.enterContext(patch.object(p, '_salva_radice', return_value={'ok': True}))
        self.enterContext(patch.object(p, '_importazioni', {}))
        self.gettone = p._conserva(('indice', self.base, 1))
        self.scadenza = p._importazioni[self.gettone][0]

    def attiva(self):
        return p.attiva_brain(p.ConfermaBrain(gettone=self.gettone))

    def test_mappa_occupata(self):
        with patch.dict(p._MAPPA, stato='in_corso'):
            self.assertFalse(self.attiva()['ok'])
            self.cmd.assert_not_called()
            self.salva.assert_not_called()
        self.assertTrue(self.attiva()['ok'])

    def verifica_compensazione(self, errore):
        self.salva.side_effect = [errore, {'ok': True}]
        self.assertFalse(self.attiva()['ok'])
        add, remove = self.cmd.call_args_list
        argv = add.args[0]
        self.assertEqual(argv[:4], ['node', 'qmd', 'collection', 'add'])
        nome = argv[argv.index('--name')+1]
        self.assertEqual(remove.args[0], ['node', 'qmd', 'collection', 'remove', nome])
        self.assertEqual(remove.kwargs['env'], add.kwargs['env'])
        self.assertEqual(remove.kwargs['cwd'], add.kwargs['cwd'])
        self.assertTrue(remove.kwargs['check'])
        self.assertEqual(p._importazioni[self.gettone][0], self.scadenza)
        self.assertTrue(self.attiva()['ok'])
        self.assertFalse(self.attiva()['ok'])
        self.assertEqual(self.cmd.call_count, 3)

    def test_salvataggio_rifiutato(self):
        self.verifica_compensazione({'ok': False, 'errore': 'Mappa occupata'})

    def test_salvataggio_eccezione(self):
        self.verifica_compensazione(RuntimeError('scrittura fallita'))

    def test_rimozione_fallita(self):
        self.cmd.side_effect = [None, subprocess.CalledProcessError(1, 'remove')]
        self.salva.side_effect = OSError('scrittura fallita')
        esito = self.attiva()
        self.assertFalse(esito['ok'])
        self.assertIn(self.salva.call_args.args[1], esito['errore'])
        self.assertNotIn(self.gettone, p._importazioni)

    def test_add_fallito_non_rimuove(self):
        self.cmd.side_effect = subprocess.CalledProcessError(1, 'add')
        self.assertFalse(self.attiva()['ok'])
        self.cmd.assert_called_once()
        self.salva.assert_not_called()


class Fonti(unittest.TestCase):
    def test_schede_e_confronto(self):
        nomi = ['caffè\\test "blu"\n---\nfalso: sì.txt', 'due.txt']
        self.verifica_note(nomi)

    def test_separatori_unicode(self):
        for sep in ('\u0085', '\u2028', '\u2029'):
            with self.subTest(separatore=sep):
                self.verifica_note([f'uno{sep}falso: sì.txt', 'due.txt'])

    def verifica_note(self, nomi):
        docs = [(n, b'a', 'a') for n in nomi]
        analisi = ({1: ('a', []), 2: ('b', [])}, [('Tema', 'testo', [1, 2], '')])
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)/'brain'
            # I nomi POSIX non sono necessariamente validi sul disco Windows.
            with patch.object(Path, 'write_bytes'):
                creazione.crea(base, docs, analisi)
            for i, attesi in enumerate([nomi[:1], nomi[1:], nomi], 1):
                nota = (base/'wiki'/'documenti'/f'doc-{i:03}.md').read_text(encoding='utf8')
                fonti = ['raw/'+n for n in attesi]
                with self.subTest(nota=i):
                    self.assertEqual(pagina.separa_frontmatter(nota)[0], {'fonti': fonti})
                    righe = ''.join('  - '+json.dumps(f, ensure_ascii=True)+'\n' for f in fonti)
                    self.assertTrue(nota.startswith('---\nfonti:\n'+righe+'---\n'))

    def test_parser(self):
        nome = 'raw/"blu"\\test.txt'
        testo = '---\nfonti:\n  - '+json.dumps(nome)+'\n  - "raw/vecchio\\q.txt"\n  - raw/libero.txt\n  - \'raw/altro.txt\'\ntags: [a, b]\n---\ncorpo'
        meta, corpo = pagina.separa_frontmatter(testo)
        self.assertEqual(meta['fonti'], [nome, 'raw/vecchio\\q.txt', 'raw/libero.txt', 'raw/altro.txt'])
        self.assertEqual(meta['tags'], ['a', 'b'])
        self.assertEqual(corpo, 'corpo')


if __name__ == '__main__':
    unittest.main()
