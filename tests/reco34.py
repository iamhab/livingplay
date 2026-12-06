# SPDX-License-Identifier: MIT
# Copyright (c) 2026 André Habib - Livingplay (https://github.com/iamhab/livingplay)
"""Reconexão rápida à última TV ao abrir: usa o endereço guardado com tempo curto e confere o nome; senão busca."""
import _isolate  # noqa: F401 - isola os dados do usuário; tem de vir antes de importar o programa
import json, os, sys, tempfile, threading, time

S = tempfile.mkdtemp(prefix="tv_")
os.environ["HOME"] = S
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import imageio_ffmpeg
import livingplay as cp

ff = imageio_ffmpeg.get_ffmpeg_exe()
cp.ensure_tools = lambda: (ff, "deno")
cp.update_ytdlp = lambda *a, **k: False
cp.lan_ip = lambda *a: "127.0.0.1"
RES = []


def ok(n, c, x=""):
    RES.append(bool(c))
    print(("OK     " if c else "FALHOU ") + n, x, flush=True)


ok("sanitize aceita IP local", cp.sanitize_cfg({"last_host": "192.168.0.20"}).get("last_host") == "192.168.0.20")
for bad in ("8.8.8.8", "evil.com", 5, "224.0.0.1", "192.168.0.1; rm", ""):
    ok(f"sanitize descarta {bad!r}", "last_host" not in cp.sanitize_cfg({"last_host": bad}))


class TV:
    def __init__(self, host, name):
        self.cast_info = type("I", (), {"host": host, "port": 8009})()
        self.name, self.discon = name, False

    def wait(self, timeout=0): pass
    def disconnect(self, timeout=0): self.discon = True


import types
sys.modules.setdefault("pychromecast", types.SimpleNamespace(get_chromecasts=lambda timeout=6: ([], None)))
cp.App.discover = lambda *a, **k: None
app = cp.App()


def scenario(cfg, probe, real_name, mdns_delay=1.5):
    open(S + "/.livingplay.json", "w").write(json.dumps({"lang": "pt", "terms_ok": 2, **cfg}))
    calls = {"mdns": 0, "scan": 0, "connect": []}
    cp.probe_host = lambda h, timeout=0.8: probe
    import types
    fake = types.SimpleNamespace()

    def get_chromecasts(timeout=6):
        calls["mdns"] += 1
        time.sleep(mdns_delay)
        return [TV("10.0.0.9", "Quarto")], None
    fake.get_chromecasts = get_chromecasts
    sys.modules["pychromecast"] = fake
    cp.scan_chromecasts = lambda: (calls.__setitem__("scan", calls["scan"] + 1) or [])
    app.cfg.clear()
    app.cfg.update(cp.load_cfg())
    app.devices = {}
    app.discover = lambda *a, **k: None
    app.direct = lambda h: TV(h, real_name)
    app.connect = lambda name, how="user": calls["connect"].append((name, how, time.time()))
    app.ui = lambda f: None
    app.fill_devices = lambda: None
    app.set_status = lambda *a, **k: None
    app.msg = lambda *a, **k: None
    app.combo = type("C", (), {"set": lambda s, v: None, "get": lambda s: ""})()
    t0 = time.time()
    app.discover_work("auto")
    calls["t"] = (calls["connect"][0][2] - t0) if calls["connect"] else None
    time.sleep(mdns_delay + .5)
    calls["app"] = app
    return calls


def run():
    c = scenario({"last": "Sala", "last_host": "10.0.0.5"}, True, "Sala")
    ok("TV conhecida e com o mesmo nome: conecta sem esperar a busca", c["connect"][0][:2] == ("Sala", "auto") and c["t"] < 1, c["t"])
    ok("a busca completa roda depois, só para completar a lista", c["mdns"] == 1 and "Quarto" in c["app"].devices and "Sala" in c["app"].devices, list(c["app"].devices))
    ok("sem varredura de 254 endereços", c["scan"] == 0)
    c = scenario({"last": "Sala", "last_host": "10.0.0.5"}, True, "Outra")
    ok("nome diferente: ignora o atalho e faz a busca normal", c["mdns"] == 1 and c["connect"][0][0] == "Quarto", c["connect"])
    c = scenario({"last": "Sala", "last_host": "10.0.0.5"}, False, "Sala")
    ok("aparelho não responde: busca normal", c["mdns"] == 1 and c["connect"][0][0] == "Quarto")
    c = scenario({"last": "Sala"}, True, "Sala")
    ok("sem endereço guardado: busca normal (nada muda)", c["mdns"] == 1)
    c = scenario({"last": "Sala", "last_host": "8.8.8.8"}, True, "Sala")
    ok("endereço de fora da rede local é descartado", c["mdns"] == 1 and "last_host" not in c["app"].cfg)
    print("RESULTADO", sum(RES), "/", len(RES), flush=True)
    os._exit(0)


threading.Thread(target=run, daemon=True).start()
app.mainloop()
