# SPDX-License-Identifier: MIT
# Copyright (c) 2026 André Habib - Livingplay (https://github.com/iamhab/livingplay)
"""Estresse do cache: consultar, registrar, limpar, baixar, renomear e apagar ao mesmo tempo."""
import _isolate  # noqa: F401 - isola os dados do usuário; tem de vir antes de importar o programa
import json, os, random, sys, tempfile, threading, time, traceback

D = tempfile.mkdtemp(prefix="tv_")
os.environ["HOME"] = D
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import livingplay as cp

R, errors = [], []
cp.log = lambda m: errors.append(m)


def ok(n, c, x=""):
    R.append(bool(c))
    print(("OK     " if c else "FALHOU ") + n, x, flush=True)


C = cp.CFGS["cache"] = os.path.join(D, "videos")
os.makedirs(C)
IDS = [f"v{i:010d}" for i in range(150)]


def put(p, size=3000):
    with open(p, "wb") as f:
        f.write(b"x" * size)


def download(v, loose=False):
    p = os.path.join(C, f"T [{v}].mp4")
    put(p)
    if not loose:
        tmp = os.path.join(C, v + ".tmpjson")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"path": p, "title": v, "ctype": "video/mp4"}, f)
        os.replace(tmp, os.path.join(C, v + ".video.json"))
    cp.forget_index()


mine = [os.path.join(C, n) for n in ("foto.jpg", "contrato.pdf", "ferias.mp4", "dados.json")]
for p in mine:
    put(p)
keep_ids = IDS[:5]
for v in keep_ids:
    download(v)
kept = [os.path.join(C, f"T [{v}].mp4") for v in keep_ids]
stop = threading.Event()
count = {}


def loop(name, fn):
    rnd = random.Random(name)
    while not stop.is_set():
        try:
            fn(rnd)
            count[name] = count.get(name, 0) + 1
        except Exception:
            errors.append(name + ": " + traceback.format_exc())
            return


def other(rnd):
    return rnd.choice(IDS[5:])


def look(rnd):
    v = rnd.choice(IDS)
    j = cp._cached(v, rnd.choice(("video", "video720", "audio")))
    assert j is None or v in j["path"], j
    if v in keep_ids:
        assert cp._cached(v, "video"), "protegido sumiu: " + v


def add(rnd):
    try:
        download(other(rnd), loose=rnd.random() < .5)
    except PermissionError:  # no Windows não se troca um arquivo que outra tarefa está lendo ou apagando
        pass
    time.sleep(.001)


def remove(rnd):
    try:
        os.remove(os.path.join(C, f"T [{other(rnd)}].mp4"))
    except OSError:
        pass
    time.sleep(.002)


def clean(rnd):
    cp.CFGS["max_gb"] = rnd.choice((40_000, 200_000)) / 1024 ** 3
    cp.prune(lambda: set(kept))


def inventory(rnd):
    inv = cp.cache_inventory()
    assert not {x[0] for k in inv for x in inv[k]} & set(mine), "arquivo do usuário no inventário"


def listing(rnd):
    cp.downloaded_files()
    cp.flush_registrations()
    cp.folders_stamp()


jobs = [("consulta1", look), ("consulta2", look), ("baixa", add), ("apaga", remove), ("limpa1", clean),
        ("limpa2", clean), ("inventario", inventory), ("lista", listing)]
threads = [threading.Thread(target=loop, args=j, daemon=True) for j in jobs]
for t in threads:
    t.start()
time.sleep(float(os.environ.get("LP_STRESS", "30")))
stop.set()
for t in threads:
    t.join(30)
print(count)
ok("nenhuma tarefa travou", not any(t.is_alive() for t in threads))
ok("nenhum erro", not errors, errors[:3])
ok("arquivos protegidos continuam lá", all(os.path.isfile(p) for p in kept))
ok("arquivos do usuário intactos", all(os.path.isfile(p) and os.path.getsize(p) == 3000 for p in mine))
cp.flush_registrations()
now = {(v, m): cp._cached(v, m) for v in IDS for m in ("video", "audio")}
cp.flush_registrations()
cp.forget_index()
cp._CONTROL.clear()
fresh = {(v, m): cp._cached(v, m) for v in IDS for m in ("video", "audio")}
ok("no fim o índice confere com a pasta", now == fresh, [k for k in now if now[k] != fresh[k]][:3])
print("RESULTADO", sum(R), "/", len(R))
