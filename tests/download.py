"""Scarico Desktop via HTTP ASGI, con una radice di prova e senza dati personali."""
import base64
import hashlib
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "dashboard"))
import plugin_api as api

app = FastAPI()
app.include_router(api.router, prefix="/api/plugins/costellazione")
url = "/api/plugins/costellazione/pagina/file"
with tempfile.TemporaryDirectory() as tmp, TestClient(app) as client:
    root = Path(tmp) / "note"
    (root / "raw").mkdir(parents=True)
    api._api_nucleo = lambda: SimpleNamespace(radice=root)

    def scarica(nome):
        resp = client.post(url + "-json", json={"percorso": nome})
        assert resp.status_code == 200, resp.text
        return resp.json()

    nome = "raw/è + # %20.pdf"
    dati = b"%PDF-1.7\n" + bytes(range(256))
    (root / nome).write_bytes(dati)
    risposta = scarica(nome)
    assert risposta["ok"] and risposta["dimensione"] == len(dati)
    assert base64.b64decode(risposta["base64"], validate=True) == dati
    assert risposta["sha256"] == hashlib.sha256(dati).hexdigest()
    print("OK PDF binario e percorso Unicode")

    (root.parent / "fuori").write_bytes(dati)
    for vietato in ["../fuori", "..\\fuori", "raw", "assente", str(root / nome), "raw/../" + nome, "raw/zero\x00"]:
        assert scarica(vietato) == {"ok": False, "errore": "file"}, vietato
    assert client.get(url, params={"percorso": "../fuori"}).json()["ok"] is False
    # Le junction non richiedono il privilegio di creare symlink su Windows.
    esterna = root.parent / "esterna"
    esterna.mkdir()
    (esterna / "fuori").write_bytes(dati)
    link = root / "link"
    if os.name == "nt":
        subprocess.run(["cmd.exe", "/d", "/c", "mklink", "/J", r"note\link", "esterna"],
                       cwd=tmp, check=True, capture_output=True)
    else:
        link.symlink_to(esterna, target_is_directory=True)
    assert (link / "fuori").read_bytes() == dati
    assert scarica("link/fuori")["ok"] is False
    assert client.get(url, params={"percorso": "link/fuori"}).json()["ok"] is False
    limite = 4 * 1024 * 1024
    (root / "foto.png").write_bytes(b"\x89PNG" + b"\xff" * (limite - 4))
    assert scarica("foto.png")["dimensione"] == limite
    with (root / "foto.png").open("ab") as f:
        f.write(b"!")
    assert scarica("foto.png") == {"ok": False, "errore": "dimensione"}
    assert client.get(url, params={"percorso": "foto.png"}).content == (root / "foto.png").read_bytes()
    print("OK confini, limite Desktop e rotta web binaria")