# SPDX-License-Identifier: MIT
# Copyright (c) 2026 André Habib - Livingplay (https://github.com/iamhab/livingplay)
"""Teste diferencial do cache: em muitas pastas aleatórias, o programa atual precisa achar os mesmos itens,
listar o mesmo inventário e apagar os mesmos arquivos que o 3.5.1 (cópia congelada em _ref_cache.py)."""
import _isolate  # noqa: F401 - isola os dados do usuário; tem de vir antes de importar o programa
import json, os, random, shutil, sys, tempfile, time

S = tempfile.mkdtemp(prefix="tv_")
os.environ["HOME"] = S
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import livingplay as cp
import _ref_cache as ref

ref.bind(cp)
C, OLD = os.path.join(S, "videos"), os.path.join(S, "ChromecastPlayerCache")
cp.CFGS["cache"] = C
VIDS = ["aaaaaaaaaaa", "bbbbbbbbbbb", "Aa-_0123456", "ccccccccccc", "ddddddddddd", "com.ponto", "x [y] z", "eeeeeeeeeee"]
MODES = ("video", "video720", "audio")
SEEDS = int(os.environ.get("LP_SEEDS", "40" if os.name == "nt" else "120"))  # no Windows criar arquivos é lento
R = []
flush = getattr(cp, "flush_registrations", lambda: None)


def ok(n, c, x=""):
    R.append(bool(c))
    print(("OK     " if c else "FALHOU ") + n, x, flush=True)


def put(path, size, age):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(b"x" * size)
    t = 1_700_000_000 - age
    os.utime(path, (t, t))


def control(path, data, age):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(data if isinstance(data, str) else json.dumps(data))
    t = 1_700_000_000 - age
    os.utime(path, (t, t))


def random_file(rnd, d):
    v = rnd.choice(VIDS)
    ext = rnd.choice((".mp4", ".webm", ".mkv", ".m4a", ".opus", ".MP4", ".txt"))
    size = rnd.choice((10, 1024, 1025, 3000))
    age = rnd.randrange(0, 10 ** 6)
    kind = rnd.randrange(8)
    if kind == 0:
        put(os.path.join(d, f"Titulo {rnd.randrange(3)} [{v}]{ext}"), size, age)
    elif kind == 1:
        put(os.path.join(d, v + ext), size, age)
    elif kind == 2:
        put(os.path.join(d, v + rnd.choice((".f137.mp4", ".mp4.part", ".mp4.ytdl", " (2).mp4", ".norm.mp4"))), size, age)
    elif kind == 3:
        put(os.path.join(d, rnd.choice(("local_0123456789ab.mp4", "local_0123456789ab.mp4.part.mp4", "ferias.mp4",
                                        "contrato.pdf", f"T [{v}].f251.webm", f"T [{v}].mp4.part", "sub/" + v + ".mp4"))),
            size, age)
    elif kind == 4:
        put(os.path.join(d, "visuals", rnd.choice(("a" * 16 + ".mp4", "b" * 16 + ".mp4.part.mp4",
                                                   "c" * 16 + ".mp4.scene.png", "minha.mp4"))), size, age)
    else:
        mode = rnd.choice(MODES + ("video1080", "videoX"))
        media = os.path.join(d, rnd.choice((f"Titulo 0 [{v}].mp4", v + ".mp4", v + ".m4a", "sumiu.mp4", ".oculto.mp4")))
        if rnd.random() < .6 and os.path.basename(media) != "sumiu.mp4":
            put(media, size, age)
        data = {"path": media, "ctype": "video/mp4", "title": f"t{rnd.randrange(9)}"}
        roll = rnd.randrange(10)
        if roll == 0:
            data["local"] = True
        elif roll == 1:
            data.pop("ctype")
        elif roll == 2:
            data = "{quebrado"
        elif roll == 3:
            data = [1, 2]
        control(os.path.join(d, f"{v}.{mode}.json"), data, rnd.randrange(0, 10 ** 6))


def build(seed):
    for d in (C, OLD):
        shutil.rmtree(d, ignore_errors=True)
    os.makedirs(C)
    rnd = random.Random(seed)
    for _ in range(rnd.randrange(0, 40)):
        random_file(rnd, C)
    if rnd.random() < .4:
        os.makedirs(OLD)
        for _ in range(rnd.randrange(0, 12)):
            random_file(rnd, OLD)


def tree():
    out = {}
    for d in (C, OLD):
        for base, _, names in os.walk(d):
            for n in names:
                p = os.path.join(base, n)
                with open(p, "rb") as f:
                    out[p] = f.read()
    return out


def restore(before):
    """Desfaz o que a referência gravou durante a consulta."""
    now = tree()
    for p in set(now) - set(before):
        os.remove(p)
    for p, data in before.items():
        if now.get(p) != data:
            with open(p, "wb") as f:
                f.write(data)


def reset():
    for name in ("_LS", "_INDEX", "_PENDING", "_CONTROL"):
        getattr(cp, name, {}).clear()
    ref._LS.clear()


def inventory(mod):
    return {k: sorted(v) for k, v in mod.cache_inventory().items()}


lookups = bad_lookup = bad_inv = bad_state = bad_prune = bad_mut = 0
first = []
for seed in range(SEEDS):
    # 1. cada consulta, isolada, dá o mesmo resultado
    build(seed)
    reset()
    base = tree()
    expected = {}
    for v in VIDS:
        for m in MODES:
            ref._LS.clear()
            expected[v, m] = ref._cached(v, m)
            restore(base)
    build(seed)
    reset()
    for (v, m), want in expected.items():
        getattr(cp, "_PENDING", {}).clear()
        got = cp._cached(v, m)
        lookups += 1
        if got != want:
            bad_lookup += 1
            first.append((seed, v, m, got, want))
        if not hasattr(cp, "flush_registrations"):  # no 3.5.1 a consulta grava: desfaz
            restore(base)
            reset()
    # 2. inventário igual (também na segunda leitura)
    build(seed)
    reset()
    want = inventory(ref)
    bad_inv += inventory(cp) != want or inventory(cp) != want
    # 3. depois de consultar tudo e registrar, a pasta fica igual
    build(seed)
    reset()
    seq = [(v, m) for v in VIDS for m in MODES]
    random.Random(seed).shuffle(seq)
    for v, m in seq:
        ref._LS.clear()  # a referência relê a pasta (o relógio do disco pode não ter andado)
        ref._cached(v, m)
    after_ref = tree()
    build(seed)
    reset()
    for v, m in seq:
        cp._cached(v, m)
    flush()
    bad_state += tree() != after_ref
    # 4. mudanças feitas por fora são percebidas
    build(seed)
    reset()
    for v in VIDS:
        cp._cached(v, "video")
    cp.cache_inventory()
    getattr(cp, "_PENDING", {}).clear()
    if not hasattr(cp, "flush_registrations"):
        build(seed)
        reset()
        for v in VIDS:
            cp._cached(v, "video")
    rnd = random.Random(seed + 10 ** 6)
    time.sleep(.02)
    present = sorted(tree())
    for p in rnd.sample(present, min(3, len(present))):
        rnd.choice((os.remove, lambda x: os.replace(x, x + ".bak")))(p)
    for _ in range(3):
        random_file(rnd, C)
    time.sleep(.12)
    base = tree()
    for v in VIDS:
        for m in MODES:
            ref._LS.clear()
            want = ref._cached(v, m)
            restore(base)
            time.sleep(0)
            if hasattr(cp, "flush_registrations"):
                got = cp._cached(v, m)
            else:
                reset()
                got = cp._cached(v, m)
                restore(base)
            bad_mut += got != want
    bad_mut += inventory(cp) != inventory(ref)
    # 5. o prune apaga exatamente os mesmos arquivos
    results = []
    for mod in (ref, cp):
        build(seed)
        reset()
        total = sum(x[1] for x in ref.cache_inventory()["videos"])
        keep = [x[0] for i, x in enumerate(sorted(ref.cache_inventory()["videos"])) if i % 5 == 0
                    and not x[0].endswith(".json")]  # o programa só protege mídia
        cp.CFGS["max_gb"] = max(1, total // 2) / 1024 ** 3
        mod.prune(keep)
        results.append(sorted(tree()))
    bad_prune += results[0] != results[1]
    cp.CFGS["max_gb"] = 3.0

# 6. com links simbólicos (para fora, para dentro, quebrados): mesmo inventário, mesma limpeza, nada de fora some
OUT = os.path.join(S, "fora")


def add_links(seed):
    rnd = random.Random(seed * 7 + 1)
    shutil.rmtree(OUT, ignore_errors=True)
    put(os.path.join(OUT, "alvo.mp4"), 3000, 5)
    control(os.path.join(OUT, "alvo.json"), {"path": os.path.join(C, "ligado [aaaaaaaaaaa].mp4"), "ctype": "video/mp4"}, 5)
    os.makedirs(os.path.join(OUT, "vis"), exist_ok=True)
    put(os.path.join(OUT, "vis", "d" * 16 + ".mp4"), 3000, 5)
    inside = [p for p in tree() if p.startswith(C + os.sep)]
    targets = [os.path.join(OUT, "alvo.mp4"), os.path.join(OUT, "alvo.json"), os.path.join(OUT, "nao existe")]
    targets += rnd.sample(inside, min(2, len(inside)))
    names = ["ligado [aaaaaaaaaaa].mp4", "bbbbbbbbbbb.mp4", "ccccccccccc.video.json", "local_0123456789ab.mp4",
             "ddddddddddd.mp4.part"]
    for n in rnd.sample(names, 3):
        p = os.path.join(C, n)
        if not os.path.lexists(p):
            os.symlink(rnd.choice(targets), p)
    control(os.path.join(C, "aaaaaaaaaaa.video.json"), {"path": os.path.join(C, "ligado [aaaaaaaaaaa].mp4"),
                                                        "ctype": "video/mp4"}, 9)
    if not os.path.lexists(os.path.join(C, "visuals")):
        os.symlink(os.path.join(OUT, "vis"), os.path.join(C, "visuals"))


def listing():
    return sorted(os.path.join(b, n) for d in (C, OUT) for b, ds, ns in os.walk(d) for n in ds + ns)


try:
    os.symlink("x", os.path.join(S, "teste_link"))
    LINKS = True
except OSError:
    LINKS = False
if LINKS:
    bad_links = 0
    for seed in range(SEEDS):
        results = []
        for mod in (ref, cp):
            build(seed)
            add_links(seed)
            reset()
            inv = inventory(mod)
            cp.CFGS["max_gb"] = 1e-9
            mod.prune()
            results.append((inv, listing()))
        bad_links += results[0] != results[1] or not os.path.isfile(os.path.join(OUT, "alvo.mp4"))
    cp.CFGS["max_gb"] = 3.0
    ok("com links simbólicos: inventário e limpeza iguais, nada de fora apagado", not bad_links, bad_links)
else:
    print("PULADO links simbólicos (sem privilégio)")

ok(f"consultas iguais às do 3.5.1 ({lookups} em {SEEDS} pastas)", not bad_lookup, first[:2])
ok("inventário igual", not bad_inv, bad_inv)
ok("registro dos arquivos soltos igual", not bad_state, bad_state)
ok("mudanças feitas por fora são percebidas", not bad_mut, bad_mut)
ok("prune apaga os mesmos arquivos", not bad_prune, bad_prune)
print("RESULTADO", sum(R), "/", len(R))
