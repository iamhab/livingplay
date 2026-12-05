# SPDX-License-Identifier: MIT
# Copyright (c) 2026 André Habib - Livingplay (https://github.com/iamhab/livingplay)
"""Consultar o cache não pode alterar nada: nem a data dos vídeos, nem a pasta. O registro dos vídeos soltos é
uma etapa à parte, em lote, e a data de uso só muda quando o vídeo toca."""
import _isolate  # noqa: F401 - isola os dados do usuário; tem de vir antes de importar o programa
import json, os, sys, tempfile, threading, time, types

D = tempfile.mkdtemp(prefix="tv_")
os.environ["HOME"] = D
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import livingplay as cp

R = []
flush = getattr(cp, "flush_registrations", lambda: None)


def ok(n, c, x=""):
    R.append(bool(c))
    print(("OK     " if c else "FALHOU ") + n, x, flush=True)


C = cp.CFGS["cache"] = os.path.join(D, "videos")
os.makedirs(C)
OLD = 1_600_000_000


def media(name, size=5000):
    p = os.path.join(C, name)
    with open(p, "wb") as f:
        f.write(b"x" * size)
    os.utime(p, (OLD, OLD))
    return p


def control(name, path, **more):
    with open(os.path.join(C, name), "w", encoding="utf-8") as f:
        json.dump(dict({"path": path, "title": "t", "ctype": "video/mp4"}, **more), f)


def state():
    os.utime(C, (OLD, OLD)) if not state.done else None
    state.done = True
    return os.stat(C).st_mtime, sorted(os.listdir(C))


state.done = False
A, B = "aaaaaaaaaaa", "bbbbbbbbbbb"
a = media(f"Com controle [{A}].mp4")
control(f"{A}.video.json", a)
b = media(f"Solto [{B}].mp4")
before = state()
ia, ib = cp._cached(A, "video"), cp._cached(B, "video")
cp._cached("zzzzzzzzzzz", "video")
ok("acha o que tem controle e o solto", ia and ia["path"] == a and ib and ib["path"] == b)
ok("consulta não muda a data do vídeo com controle", os.path.getmtime(a) == OLD, os.path.getmtime(a))
ok("consulta não muda a data do vídeo solto", os.path.getmtime(b) == OLD, os.path.getmtime(b))
ok("consulta não grava nada na pasta", state() == before, state())
flush()
jb = os.path.join(C, f"{B}.video.json")
ok("o registro em lote grava o controle do solto", os.path.isfile(jb) and json.load(open(jb, encoding="utf-8"))["path"] == b)
ok("sem sobras temporárias", not [n for n in os.listdir(C) if n.endswith(".tmp")])
ok("registrar não muda a data do vídeo", os.path.getmtime(b) == OLD)

E = "eeeeeeeeeee"
e = media(f"Outro [{E}].mp4")
cp._cached(E, "video")
control(f"{E}.video.json", e, title="do download")
flush()
ok("registro não passa por cima de um controle melhor",
   json.load(open(os.path.join(C, f"{E}.video.json"), encoding="utf-8"))["title"] == "do download")
F = "fffffffffff"
f_ = media(f"Some [{F}].mp4")
cp._cached(F, "video")
os.remove(f_)
flush()
ok("vídeo apagado antes do registro não ganha controle", not os.path.exists(os.path.join(C, f"{F}.video.json")))
G = "ggggggggggg"
g = media(f"Inventario [{G}].mp4")
cp._cached(G, "video")
ok("o inventário enxerga o solto consultado", g in [x[0] for x in cp.cache_inventory()["videos"]])
H = "hhhhhhhhhhh"
h = media(f"Lista [{H}].mp4")
cp._cached(H, "video")
ok("a lista de baixados traz o controle do solto", [x["json"] for x in cp.downloaded_files() if x["path"] == h] != [None])
ok("a lista de baixados não muda datas", all(os.path.getmtime(p) == OLD for p in (a, b, e, g, h)))


# tocar marca o uso; arquivo do usuário não é alterado
class MC:
    status = None

    def play_media(self, *a, **k):
        pass

    def block_until_active(self, **k):
        pass


def play(info, track):
    dev = types.SimpleNamespace(media_controller=MC(), cast_info=types.SimpleNamespace(host="127.0.0.1"))
    app = types.SimpleNamespace(
        play_lock=threading.Lock(), cast=dev, closing=False, tracks=[track], cache={}, failed=set(), latency=1.0,
        claim=lambda d: None, msg=lambda *a: None, source_for=lambda t: info, offline_info=lambda t: info,
        server=types.SimpleNamespace(url_for=lambda p, h: "http://127.0.0.1/x"), subs_for=lambda t: None,
        ui=lambda fn: None, request_cleanup=lambda: None, pause_dl=types.SimpleNamespace(paused=lambda: False),
        visual_for=lambda *a, **k: None)
    cp.App.play_index(app, 0)
    return app


cp.CFGS["max_gb"] = 3.0
app = play(dict(ia), {"id": A, "title": "t", "url": "u"})
ok("tocar marca o uso do vídeo baixado", app.armed and os.path.getmtime(a) > OLD)
mine = os.path.join(D, "meu.mp4")
with open(mine, "wb") as f:
    f.write(b"x" * 5000)
os.utime(mine, (OLD, OLD))
app = play({"path": mine, "title": "meu", "ctype": "video/mp4", "local": True}, {"title": "meu", "path": mine})
ok("tocar arquivo do usuário não muda a data dele", app.armed and os.path.getmtime(mine) == OLD)

# total da fila: percorre uma vez e só de novo quando a fila ou as pastas mudam
def queue_app(tracks):
    q = types.SimpleNamespace(cache={}, tools=None, tracks=tracks, calls=0)

    def info(t):
        q.calls += 1
        return cp.App.offline_info(q, t)
    q.offline_info = info
    return q


Q1, Q2 = "qqqqqqqqqq1", "qqqqqqqqqq2"
q1 = media(f"Fila [{Q1}].mp4", 400_000)
track = lambda v: {"id": v, "title": v, "url": "https://youtu.be/" + v}
q = queue_app([track(Q1), track(Q2)])
cp.CFGS["max_gb"] = 600_000 / 1024 ** 3
ok("fila abaixo do limite", cp.App.over_limit(q) is False)
cp.App.over_limit(q)
n = q.calls
cp.App.over_limit(q)
ok("sem mudança, não percorre a fila de novo", q.calls == n, (n, q.calls))
time.sleep(.1)
q2 = media(f"Fila [{Q2}].mp4", 400_000)  # chegou por fora
ok("vídeo novo na pasta entra no total", cp.App.over_limit(q) is True)
os.remove(q2)
ok("vídeo apagado sai do total", cp.App.over_limit(q) is False)
q.tracks.append(track(Q1))  # mesmo vídeo duas vezes na fila conta duas, como antes
ok("mudança na fila refaz a conta", cp.App.over_limit(q) is True)
print("RESULTADO", sum(R), "/", len(R))
