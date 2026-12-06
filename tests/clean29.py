# SPDX-License-Identifier: MIT
# Copyright (c) 2026 André Habib - Livingplay (https://github.com/iamhab/livingplay)
"""Limpeza da pasta: fora da trava de reprodução, pedidos seguidos viram um, e o que está protegido é
conferido de novo na hora de apagar."""
import _isolate  # noqa: F401 - isola os dados do usuário; tem de vir antes de importar o programa
import json, os, sys, tempfile, threading, time, types

D = tempfile.mkdtemp(prefix="tv_")
os.environ["HOME"] = D
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import livingplay as cp

R = []


def ok(n, c, x=""):
    R.append(bool(c))
    print(("OK     " if c else "FALHOU ") + n, x, flush=True)


C = cp.CFGS["cache"] = os.path.join(D, "videos")
os.makedirs(C)


def video(v, age, size=400_000):
    p = os.path.join(C, f"V [{v}].mp4")
    with open(p, "wb") as f:
        f.write(b"x" * size)
    with open(os.path.join(C, f"{v}.video.json"), "w", encoding="utf-8") as f:
        json.dump({"path": p, "title": v, "ctype": "video/mp4"}, f)
    t = time.time() - age
    os.utime(p, (t, t))
    return p


def converted(name, age):
    p = os.path.join(C, name)
    with open(p, "wb") as f:
        f.write(b"x" * 5000)
    t = time.time() - age
    os.utime(p, (t, t))
    return p


a, b, c = video("aaaaaaaaaaa", 3000), video("bbbbbbbbbbb", 2000), video("ccccccccccc", 1000)
cp.CFGS["max_gb"] = 500_000 / 1024 ** 3  # cabe um só
protected = set()
calls = []


def keep():  # o segundo vídeo passa a ser protegido só depois que a limpeza começou
    calls.append(1)
    if len(calls) > 1:
        protected.add(b)
    return protected


inv = cp.prune(keep)
ok("apaga o mais antigo", not os.path.exists(a))
ok("o protegido depois do começo não é apagado", os.path.exists(b))
ok("segue apagando o que não é protegido", not os.path.exists(c))
ok("o inventário devolvido confere com a pasta",
   inv is not None and all(os.path.exists(x[0]) for k in inv for x in inv[k])
   and sorted(x[0] for x in inv["videos"]) == sorted(x[0] for x in cp.cache_inventory()["videos"]))
ok("controles órfãos foram apagados", sorted(n for n in os.listdir(C) if n.endswith(".json")) == ["bbbbbbbbbbb.video.json"])

old_playing = converted("local_0123456789ab.mp4", 3 * 86400)
old_other = converted("local_ba9876543210.mp4", 3 * 86400)
cp.CFGS["max_gb"] = 3.0
cp.prune({old_playing})
ok("vídeo convertido antigo que está em uso não é apagado como sobra", os.path.exists(old_playing))
ok("sobra antiga sem uso continua sendo apagada", not os.path.exists(old_other))


# a limpeza pedida pela reprodução roda fora da trava e junta pedidos
def app():
    s = types.SimpleNamespace(play_lock=threading.Lock(), _clean_lock=threading.Lock(), _clean_busy=False,
                              _clean_again=False, closing=False, cur_path=b, cur_screen="", next_path="",
                              cache={}, tracks=[{"title": "x", "path": old_playing}], usage=[])
    s.refresh_usage = lambda inv=None: s.usage.append(inv)
    for n in ("protected_files", "request_cleanup"):
        setattr(s, n, types.MethodType(getattr(cp.App, n), s))
    return s


real, runs, gate = cp.prune, [], threading.Event()


def slow(keep=()):
    runs.append(set(keep()))
    gate.wait(5)
    return real(keep)


cp.prune = slow
s = app()
with s.play_lock:
    t0 = time.time()
    for _ in range(20):
        s.request_cleanup()
    ok("pedir a limpeza não espera por ela", time.time() - t0 < .5, round(time.time() - t0, 3))
gate.set()
for _ in range(300):
    if not s._clean_busy:
        break
    time.sleep(.02)
cp.prune = real
ok("20 pedidos seguidos viram no máximo 2 limpezas", 1 <= len(runs) <= 2, len(runs))
ok("protege o que toca e a fila", {b, old_playing} <= runs[0], runs[0])
ok("o espaço usado é recalculado com o mesmo inventário", s.usage and s.usage[-1] is not None)
print("RESULTADO", sum(R), "/", len(R))
