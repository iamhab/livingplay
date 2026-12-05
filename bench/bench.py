# SPDX-License-Identifier: MIT
# Copyright (c) 2026 André Habib - Livingplay (https://github.com/iamhab/livingplay)
"""Medições do Livingplay com dados sintéticos e TV simulada. Nada usa a rede nem os dados reais.
Uso: python bench/bench.py GRUPO SAIDA [--rapido]   (grupos: micro fila config abrir gui tocar cenario:NOME capa importar)"""
import os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(REPO, "tests"))
import _isolate  # noqa: F401,E402 - isola os dados do usuário; tem de vir antes de importar o programa

import cProfile, ctypes, io, json, pstats, re, shutil, statistics, subprocess, tempfile, threading, time, types  # noqa: E402

sys.path[:0] = [REPO, HERE]
import dados  # noqa: E402

QUICK = "--rapido" in sys.argv
S = tempfile.mkdtemp(prefix="lp_bench_")
RES = []


def program():
    import livingplay as cp
    assert os.path.normcase(cp.HOME) not in _isolate.REAL_HOMES
    cp.update_ytdlp=lambda *a, **k: False  # sem rede e sem mexer no ambiente
    cp.App.discover = lambda s, how="auto": None
    cp.CFGS["cache"] = os.path.join(S, "vazio")
    cp.CFGS["max_gb"] = 1000.0
    return cp


def pct(v, q):
    v = sorted(v)
    k = (len(v) - 1) * q
    lo = int(k)
    return v[lo] + (v[min(lo + 1, len(v) - 1)] - v[lo]) * (k - lo)


def add(name, values, unit="ms", note=""):
    r = {"metrica": name, "unidade": unit, "n": len(values), "mediana": round(statistics.median(values), 3),
         "p95": round(pct(values, 0.95), 3), "min": round(min(values), 3), "max": round(max(values), 3), "obs": note}
    RES.append(r)
    print(f"{name}: mediana {r['mediana']} {unit}, p95 {r['p95']} (n={r['n']}) {note}", flush=True)


def ms(fn):
    t = time.perf_counter()
    fn()
    return (time.perf_counter() - t) * 1000


def measure(name, fn, before=None, note=""):
    """20 repetições nas rápidas, 10 nas médias, 5 nas lentas."""
    v, n = [], 3 if QUICK else 20
    while len(v) < n:
        if before:
            before()
        v.append(ms(fn))
        if len(v) == 1 and not QUICK:
            n = 20 if v[0] < 500 else 10 if v[0] < 2000 else 5
    add(name, v, note=note)


def profile(outdir, name, fn):
    pr = cProfile.Profile()
    pr.enable()
    fn()
    pr.disable()
    out = io.StringIO()
    st = pstats.Stats(pr, stream=out).strip_dirs()
    st.sort_stats("tottime").print_stats(12)
    st.sort_stats("cumulative").print_stats(12)
    with open(os.path.join(outdir, f"perfil-{name}.txt"), "w", encoding="utf-8") as f:
        f.write(out.getvalue())


# ---------- cache ----------
def micro(outdir):
    cp = program()
    for n in ((200,) if QUICK else (200, 1000, 3000)):
        d = dados.make_cache(os.path.join(S, f"c{n}"), n)
        cp.CFGS["cache"] = d
        measure(f"cache_inventory [{n}]", cp.cache_inventory)
        measure(f"downloaded_files [{n}]", cp.downloaded_files)
        measure(f"prune sem apagar [{n}]", cp.prune)
        measure(f"200 buscas de ausentes [{n}]", lambda: [cp._cached(dados.missing(i), "video") for i in range(200)])
        measure(f"200 buscas de presentes [{n}]", lambda: [cp._cached(dados.vid(i), "video") for i in range(200)])
        if n in (200, 3000):
            profile(outdir, f"cache_inventory-{n}", cp.cache_inventory)
            profile(outdir, f"prune-{n}", cp.prune)
            profile(outdir, f"downloaded_files-{n}", cp.downloaded_files)
        d2, v = os.path.join(S, f"p{n}"), []
        for _ in range(2 if QUICK else 5):
            shutil.rmtree(d2, ignore_errors=True)
            dados.make_cache(d2, n)
            cp.CFGS["cache"], cp.CFGS["max_gb"] = d2, n * dados.SIZE * 0.9 / 1024 ** 3
            v.append(ms(cp.prune))
            assert len(os.listdir(d2)) < 2 * n
            cp.CFGS["max_gb"] = 1000.0
        add(f"prune apagando 10% [{n}]", v)


def fake_app(cp, tracks):
    a = types.SimpleNamespace(cache={}, tools=None, tracks=tracks, closing=False, done=threading.Event(),
                              _dl_lock=threading.Lock(), _dl_busy=False, _dl_again=False,
                              dl_lbl=types.SimpleNamespace(config=lambda **k: None))
    a.ui = lambda fn: (fn(), a.done.set())
    for n in ("offline_info", "update_dl", "over_limit"):
        setattr(a, n, types.MethodType(getattr(cp.App, n), a))
    return a


def fila(outdir):
    cp = program()
    size = 200 if QUICK else 3000
    cp.CFGS["cache"] = dados.make_cache(os.path.join(S, "fila"), size)
    for n in ((100,) if QUICK else (100, 500, 2000)):
        for frac in (0, 0.5, 1):
            a = fake_app(cp, dados.make_queue(n, frac))
            tag = f"[fila {n}, {int(frac * 100)}% baixada, cache {size}]"

            def count():
                a.done.clear()
                a.update_dl()
                assert a.done.wait(900)

            def reset():
                a.cache.clear()
                [getattr(cp, n, {}).clear() for n in ("_LS", "_INDEX", "_CONTROL", "_PENDING")]
            measure(f"update_dl 1ª vez {tag}", count, before=reset)
            measure(f"update_dl repetido {tag}", count)
            measure(f"over_limit {tag}", a.over_limit)
            if n >= 500 and frac == 0.5 or QUICK and frac == 0.5:
                profile(outdir, f"over_limit-{n}", a.over_limit)


# ---------- configuração ----------
def config(outdir):
    cp = program()
    for tag, d in (("pequena (sessão 100)", dados.big_cfg(100, 0)), ("grande (sessão 2000 + 50 listas de 200)", dados.big_cfg())):
        measure(f"save_cfg {tag}", lambda: cp.save_cfg(d))
        measure(f"load_cfg {tag}", cp.load_cfg)
        size = os.path.getsize(cp.CFG)
        add(f"tamanho da configuração {tag}", [size / 1024], "KB")
        add(f"gravação da sessão por hora tocando {tag}", [size * 240 / 1024 ** 2], "MB/h",
            "CALCULADO: tamanho x 240 (uma gravação a cada 15 s)")


# ---------- abertura ----------
def child_open():
    cp = program()
    from app_info import TERMS_VERSION
    t_imp = time.time()
    cache = os.environ.get("LP_BENCH_CACHE") or os.path.join(S, "vazio")
    cp.save_cfg({"lang": "pt", "terms_ok": TERMS_VERSION, "cache": cache, "max_gb": 1000})
    t0, marks = float(os.environ["LP_T0"]), {"importar": t_imp}
    orig = cp.App._show_now

    def shown(self):
        orig(self)
        marks.setdefault("janela", time.time())
    cp.App._show_now = shown
    app = cp.App()

    def check():
        if app.tools:
            marks.setdefault("ferramentas", time.time())
        if {"janela", "ferramentas"} <= set(marks):
            print("JSON" + json.dumps({k: (v - t0) * 1000 for k, v in marks.items()}), flush=True)
            os._exit(0)
        app.after(10, check)
    app.after(10, check)
    app.mainloop()


def abrir(outdir):
    for n in ((0,) if QUICK else (0, 3000)):
        cache = dados.make_cache(os.path.join(S, "abrir"), n) if n else ""
        got = []
        for i in range(2 if QUICK else 11):
            env = dict(os.environ, LP_T0=repr(time.time()), LP_BENCH_CACHE=cache, PYTHONIOENCODING="utf-8")
            p = subprocess.run([sys.executable, os.path.abspath(__file__), "_abrir", outdir], env=env,
                               capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
            line = next((x for x in p.stdout.splitlines() if x.startswith("JSON")), None)
            if not line:
                raise RuntimeError("abertura falhou: " + p.stderr[-1500:])
            if i:  # a primeira só aquece o disco e o __pycache__
                got.append(json.loads(line[4:]))
        for k, label in (("importar", "até importar o programa"), ("janela", "até a janela visível"),
                         ("ferramentas", "até as ferramentas prontas")):
            add(f"abertura: {label} [cache {n}]", [g[k] for g in got], note="desde a criação do processo")


# ---------- interface ----------
def start_app(cp, extra=None):
    from app_info import TERMS_VERSION
    d = {"lang": "pt", "terms_ok": TERMS_VERSION, "cache": cp.CFGS["cache"], "max_gb": 1000, "tv_screens": False,
         "yt_mode": "download"}
    d.update(extra or {})
    cp.save_cfg(d)
    return cp.App()


def drive(app, steps):
    """Roda `steps(onmain)` numa thread enquanto a janela funciona normalmente."""
    failed = []

    def onmain(fn, wait=900):
        box, ev = {}, threading.Event()

        def run():
            try:
                box["v"] = fn()
            except Exception as e:
                box["e"] = e
            ev.set()
        app.after(0, run)
        if not ev.wait(wait):
            raise TimeoutError("a interface não respondeu")
        if "e" in box:
            raise box["e"]
        return box.get("v")

    def go():
        try:
            end = time.time() + 120
            while not app.tools:
                if time.time() > end:
                    raise TimeoutError("ferramentas não ficaram prontas")
                time.sleep(.1)
            time.sleep(2)
            steps(onmain)
        except Exception:
            import traceback
            failed.append(traceback.format_exc())
        app.ui(lambda: (setattr(app, "closing", True), app.destroy()))
    threading.Thread(target=go, daemon=True).start()
    app.mainloop()
    if failed:
        raise RuntimeError(failed[0])


def gui(outdir):
    cp = program()
    size = 200 if QUICK else 3000
    cp.CFGS["cache"] = dados.make_cache(os.path.join(S, "gui"), size)
    app = start_app(cp)
    reps = 3 if QUICK else 10
    app.update_dl = lambda: None          # medidos à parte (grupo fila)
    app.refresh_usage = lambda: None      # idem (cache_inventory)

    def timed(onmain, fn):
        def run():
            t = time.perf_counter()
            fn()
            app.update_idletasks()
            return (time.perf_counter() - t) * 1000
        return onmain(run)

    def steps(onmain):
        for n in ((100,) if QUICK else (100, 500, 2000)):
            onmain(lambda: setattr(app, "tracks", dados.make_queue(n, 0.5)))
            add(f"preencher a fila na tela [{n}]", [timed(onmain, app.fill_list) for _ in range(reps)])
            themes = list(cp.PALETTES)[:2]

            def theme(i):
                app.theme = themes[i % 2]
                app.pal = cp.PALETTES[app.theme]
                app.rebuild()
            add(f"trocar tema [fila {n}]", [timed(onmain, lambda i=i: theme(i + 1)) for i in range(reps)])
            time.sleep(.5)

            def lang(i):
                cp.set_lang(("en", "pt")[i % 2])
                app.rebuild()
            add(f"trocar idioma [fila {n}]", [timed(onmain, lambda i=i: lang(i)) for i in range(reps)])
            time.sleep(.5)
        onmain(lambda: setattr(app, "tracks", []))
        done = threading.Event()
        orig = app._fill_files

        def filled(data):
            orig(data)
            app.update_idletasks()
            done.set()
        app._fill_files = filled
        v = []
        for _ in range(reps):
            onmain(lambda: app.show_page("play"))
            time.sleep(.4)
            done.clear()
            app.files_sig, app.files_busy = None, False
            t = time.perf_counter()
            onmain(lambda: app.show_page("files"))
            assert done.wait(600)
            v.append((time.perf_counter() - t) * 1000)
        add(f"abrir Arquivados até a lista aparecer [cache {size}]", v)
        onmain(lambda: app.show_page("play"))

        def make():
            s = cp.Slider(app, app.pal, app.k)
            s.place(x=0, y=0, width=600, height=26)
            cp.tk.Misc.tkraise(s)
            app.update()
            return s
        s = onmain(make)
        count = 20 if QUICK else 200
        add("barra deslizante: quadro com valor novo", [timed(onmain, lambda i=i: s.set((i % 97) + i / 1000)) for i in range(count)])
        add("barra deslizante: quadro com o mesmo valor", [timed(onmain, lambda: s.set(50)) for _ in range(count)])
    drive(app, steps)


# ---------- TV simulada ----------
class Status:
    def __init__(self):
        self.player_state, self.duration, self.volume_level, self.content_id = "IDLE", 36000, 0.4, "sintetico"
        self.start, self.media_session_id, self.idle_reason = time.time(), 1, None

    @property
    def adjusted_current_time(self):
        return time.time() - self.start if self.player_state == "PLAYING" else 0


class MC:
    def __init__(self):
        self.status, self.called = Status(), None

    def register_status_listener(self, listener): pass
    def block_until_active(self, timeout=0): pass
    def update_status(self): pass
    def stop(self): self.status.player_state = "IDLE"

    def play_media(self, url, ctype, **kw):
        self.called = time.perf_counter()
        self.status.player_state, self.status.start = "PLAYING", time.time()


class TV:
    name = "Simulada"
    app_id = None

    def __init__(self):
        self.cast_info = types.SimpleNamespace(host="127.0.0.1", port=8009)
        self.socket_client = types.SimpleNamespace(is_connected=True)
        self.media_controller, self.status = MC(), Status()

    def wait(self, timeout=None): pass
    def set_volume(self, v): pass
    def quit_app(self): pass
    def disconnect(self, timeout=0): pass


def tocar(outdir):
    cp = program()
    size = 200 if QUICK else 3000
    cp.CFGS["cache"] = dados.make_cache(os.path.join(S, "tocar"), size)
    app = start_app(cp)

    def steps(onmain):
        for n in ((100,) if QUICK else (100, 2000)):
            tv = TV()
            onmain(lambda: (setattr(app, "cast", tv), setattr(app, "chromecast", tv),
                            setattr(app, "tracks", dados.make_queue(n, 1.0) if n <= size else dados.make_queue(size, 1.0)),
                            app.cache.clear(), app.fill_list()))
            time.sleep(3)
            before, total = [], []
            for i in range(4 if QUICK else 21):
                t = time.perf_counter()
                app.play_index(i)
                end = time.perf_counter()
                assert tv.media_controller.called and tv.media_controller.called >= t
                before.append((tv.media_controller.called - t) * 1000)
                total.append((end - t) * 1000)
                time.sleep(.5)
            tag = f"[fila {n} baixada, cache {size}, TV simulada sem atraso]"
            add(f"Tocar agora: pedido -> comando à TV {tag}", before[1:])
            add(f"Tocar agora: pedido -> trava liberada {tag}", total[1:], note="inclui prune dentro de play_lock")
            onmain(lambda: (setattr(app, "armed", False), setattr(app, "cast", None)))
    drive(app, steps)


# ---------- CPU, memória e disco ----------
def usage():
    """(bytes gravados pelo processo, memória residente em MB)"""
    if os.name == "nt":
        from ctypes import wintypes

        class IO(ctypes.Structure):
            _fields_ = [(n, ctypes.c_ulonglong) for n in ("ro", "wo", "oo", "rb", "wb", "ob")]

        class MEM(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("faults", wintypes.DWORD)] + [(f"s{i}", ctypes.c_size_t) for i in range(8)]
        k, ps = ctypes.WinDLL("kernel32"), ctypes.WinDLL("psapi")
        k.GetCurrentProcess.restype = wintypes.HANDLE
        k.GetProcessIoCounters.argtypes = [wintypes.HANDLE, ctypes.POINTER(IO)]
        ps.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(MEM), wintypes.DWORD]
        h, io_, mem = k.GetCurrentProcess(), IO(), MEM()
        mem.cb = ctypes.sizeof(MEM)
        k.GetProcessIoCounters(h, ctypes.byref(io_))
        ps.GetProcessMemoryInfo(h, ctypes.byref(mem), mem.cb)
        return io_.wb, mem.s1 / 1024 ** 2  # s1 = WorkingSetSize
    with open("/proc/self/io") as f:
        written = int(re.search(r"^wchar: (\d+)", f.read(), re.M).group(1))
    with open("/proc/self/statm") as f:
        return written, int(f.read().split()[1]) * os.sysconf("SC_PAGE_SIZE") / 1024 ** 2


def cenario(outdir, name):
    cp = program()
    size = 200 if QUICK else 3000
    cp.CFGS["cache"] = dados.make_cache(os.path.join(S, "cen"), size)
    app = start_app(cp, dados.big_cfg() if name in ("tocando", "lote") else dados.big_cfg(100, 0))
    window, n = (16, 2) if QUICK else (60, 5)

    def steps(onmain):
        if name.startswith("tocando"):
            tv = TV()
            tv.media_controller.status = Status()
            tv.media_controller.status.player_state = "PLAYING"
            tracks = dados.make_queue(100, 1.0)
            onmain(lambda: (setattr(app, "tracks", tracks), app.fill_list(), setattr(app, "cast", tv)))
        elif name == "lote":
            ready = cp._cached(dados.vid(0), "video")

            def fake_fetch(*a, **k):  # no lugar do download: nada de rede
                time.sleep(1)
                return dict(ready)
            cp.fetch_video = fake_fetch
            q = dados.make_queue(200 if QUICK else 2000, 0.5)
            onmain(lambda: (setattr(app, "tracks", q), app.fill_list(), app.toggle_bulk()))
        saved = [0]
        original = cp.save_cfg

        def counted(d):  # bytes de configuração regravados (medida direta, igual em qualquer sistema)
            original(d)
            saved[0] += os.path.getsize(cp.CFG)
        cp.save_cfg = counted
        time.sleep(2 if QUICK else 20)
        cpu, written, mem, config_mb = [], [], [], []
        for _ in range(n):
            w0, c0, t0, s0 = usage()[0], time.process_time(), time.time(), saved[0]
            time.sleep(window)
            c1, t1 = time.process_time(), time.time()
            w1, m = usage()
            cpu.append((c1 - c0) * 100 / (t1 - t0))
            written.append((w1 - w0) / 1024 ** 2 * 3600 / (t1 - t0))
            mem.append(m)
            config_mb.append((saved[0] - s0) / 1024 ** 2 * 3600 / (t1 - t0))
        label = {"parado": "parado, sem TV", "tocando": "tocando, configuração grande",
                 "tocando_pequena": "tocando, configuração pequena", "lote": "Baixar a fila toda (download simulado)"}[name]
        add(f"CPU {label}", cpu, "% de 1 núcleo", f"janelas de {window} s")
        add(f"disco gravado {label}", written, "MB/h", "EXTRAPOLADO das janelas")
        add(f"memória {label}", mem, "MB")
        add(f"configuração regravada {label}", config_mb, "MB/h", "EXTRAPOLADO das janelas")
        if name == "lote":
            add("Baixar a fila toda: ainda ativo no fim da medição", [1 if app.bulk else 0], "1=sim")
    drive(app, steps)


# ---------- Capa ----------
def capa(outdir):
    cp = program()
    import visuals
    ff = cp.ensure_tools()[0]
    for secs, reps in (((10, 1),) if QUICK else ((240, 5), (3600, 1))):
        a = os.path.join(S, f"a{secs}.m4a")
        subprocess.run([ff, "-y", "-loglevel", "error", "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=44100",
                        "-t", str(secs), "-c:a", "aac", "-b:a", "128k", a], check=True, creationflags=cp.NOWIN)
        v, sizes = [], []
        for i in range(reps):
            out = os.path.join(S, f"capa{secs}_{i}.mp4")
            t = time.perf_counter()
            assert visuals.build(ff, a, out, "cover", "Faixa sintética", "Artista", "Livingplay", "tocando"), visuals.LAST_ERR[0]
            v.append(time.perf_counter() - t)
            sizes.append(os.path.getsize(out) / 1024 ** 2)
        add(f"gerar a Capa [faixa de {secs} s]", v, "s")
        add(f"tamanho da Capa [faixa de {secs} s]", sizes, "MB")


# ---------- imports ----------
def importar(outdir):
    for mod in ("livingplay", "yt_dlp", "pychromecast", "visuals", "mutagen"):
        code = (f"import sys; sys.path.insert(0, {os.path.join(REPO, 'tests')!r}); import _isolate; "
                f"sys.path.insert(0, {REPO!r}); import {mod}")
        totals, last = [], []
        for _ in range(2 if QUICK else 6):
            p = subprocess.run([sys.executable, "-X", "importtime", "-c", code], capture_output=True, text=True,
                               encoding="utf-8", errors="replace", timeout=120)
            rows = [(int(a), int(b), c) for a, b, c in re.findall(r"import time:\s+(\d+) \|\s+(\d+) \| (.*)", p.stderr)]
            totals.append(next(b for a, b, c in rows if c.strip() == mod) / 1000)
            last = rows
        add(f"importar {mod}", totals[1:], note="-X importtime, cumulativo")
        if mod == "livingplay":
            with open(os.path.join(outdir, "importtime-livingplay.txt"), "w", encoding="utf-8") as f:
                f.write("self_us  cumulativo_us  módulo\n")
                f.writelines(f"{a:8} {b:10}  {c}\n" for a, b, c in sorted(last, key=lambda r: -r[0])[:30])


if __name__ == "__main__":
    group, outdir = sys.argv[1], os.path.abspath(sys.argv[2])
    os.makedirs(outdir, exist_ok=True)
    if group == "_abrir":
        child_open()
    try:
        if group.startswith("cenario:"):
            cenario(outdir, group.split(":")[1])
        else:
            {"micro": micro, "fila": fila, "config": config, "abrir": abrir, "gui": gui, "tocar": tocar,
             "capa": capa, "importar": importar}[group](outdir)
    finally:
        with open(os.path.join(outdir, f"med-{group.replace(':', '-')}.json"), "w", encoding="utf-8") as f:
            json.dump(RES, f, ensure_ascii=False, indent=1)
    for t in threading.enumerate():  # tarefas de fundo do programa ainda podem estar lendo a pasta sintética
        if t is not threading.current_thread():
            t.join(5)
    shutil.rmtree(S, ignore_errors=True)
    sys.stdout.flush()
    os._exit(0)
