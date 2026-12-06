# SPDX-License-Identifier: MIT
# Copyright (c) 2026 André Habib - Livingplay (https://github.com/iamhab/livingplay)
"""Prioridade do que você pede agora sobre o download adiantado, com o yt-dlp de verdade contra um servidor local
lento: o adiantado é interrompido (o .part fica guardado), o pedido toca na frente e o adiantado continua de
onde parou. Um download por vez, sem pedidos em paralelo."""
import _isolate  # noqa: F401 - isola os dados do usuário; tem de vir antes de importar o programa
import hashlib, http.server, os, random, sys, tempfile, threading, time, types

D = tempfile.mkdtemp(prefix="tv_")
os.environ["HOME"] = D
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import livingplay as cp

R = []


def ok(n, c, x=""):
    R.append(bool(c))
    print(("OK     " if c else "FALHOU ") + n, x, flush=True)


rnd = random.Random(5)
DATA = {"/a.mp4": rnd.randbytes(3_000_000), "/b.mp4": rnd.randbytes(500_000)}
LOG, ACTIVE, PEAK, LK = [], [0], [0], threading.Lock()


class H(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def do_HEAD(self):
        self.send(False)

    def do_GET(self):
        self.send(True)

    def send(self, body):
        data = DATA.get(self.path.split("?")[0])
        if data is None:
            self.send_error(404)
            return
        start = 0
        rng = self.headers.get("Range")
        if rng and rng.startswith("bytes="):
            start = int(rng[6:].split("-")[0] or 0)
        with LK:
            LOG.append((self.command, self.path, start))
        try:
            self.send_response(206 if start else 200)
            self.send_header("Content-Type", "video/mp4")
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Length", str(len(data) - start))
            if start:
                self.send_header("Content-Range", f"bytes {start}-{len(data) - 1}/{len(data)}")
            self.end_headers()
            if body:
                for i in range(start, len(data), 16384):
                    self.wfile.write(data[i:i + 16384])
                    time.sleep(.025)  # ~640 KB/s
        except OSError:
            pass
        finally:
            pass


srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{srv.server_address[1]}"
_real_download = cp._download
RUN = [0]


def counted(*a, **k):  # quantos downloads do programa correm ao mesmo tempo (o servidor também vê sondagens)
    with LK:
        RUN[0] += 1
        PEAK[0] = max(PEAK[0], RUN[0])
    try:
        return _real_download(*a, **k)
    finally:
        with LK:
            RUN[0] -= 1


cp._download = counted
cp.pace = lambda *a, **k: None  # o ritmo dos pedidos não é o assunto aqui (e não é alterado)
cp.CFGS["yt_mode"] = "download"
cp.CFGS["norm"] = False


def run(preempt):
    cache = os.path.join(D, "c%d" % preempt)
    cp.CFGS["cache"] = cache
    os.makedirs(cache)
    cp.PREEMPT_UNTIL = 90 if preempt else 0
    LOG.clear()
    PEAK[0] = 0
    app = types.SimpleNamespace(
        fetch_lock=threading.Lock(), fg_wait=0, _fg_lock=threading.Lock(), _tl=threading.local(), play_gen=0,
        cache={}, new_downloads=set(), tools=(None, None), msg=lambda *a: None, failed=set(),
        pause_dl=types.SimpleNamespace(paused=lambda: False, success=lambda: None), note_block=lambda **k: None)
    app.offline_info = lambda t: cp._cached(t["id"], "video")
    ta = {"id": "a", "title": "A", "url": BASE + "/a.mp4"}
    tb = {"id": "b", "title": "B", "url": BASE + "/b.mp4"}
    res = {}

    def bg():
        t0 = time.time()
        while True:
            try:
                res["a"] = cp.App.get_info(app, ta, quiet=True)
                break
            except cp.Preempted:
                res["preempted"] = res.get("preempted", 0) + 1
                time.sleep(.3)
        res["a_done"] = time.time() - t0

    def fg():
        time.sleep(1.5)
        t0 = time.time()
        res["b"] = cp.App.get_info(app, tb)
        res["b_wait"] = time.time() - t0

    th = [threading.Thread(target=bg), threading.Thread(target=fg)]
    [t.start() for t in th]
    [t.join(60) for t in th]
    res["log"], res["peak"], res["cache"] = list(LOG), PEAK[0], cache
    return res


RS = {}
for mode in (0, 1):
    r = run(mode)
    label = "com prioridade" if mode else "sem prioridade (como antes)"
    gets = [x for x in r["log"] if x[0] == "GET"]
    print(f"  {label}: o pedido esperou {r['b_wait']:.1f} s; adiantado interrompido {r.get('preempted', 0)}x; "
          f"{len(r['log'])} pedidos ao servidor ({len(gets)} GET); no máximo {r['peak']} download(s) ao mesmo tempo")
    r["label"] = label
    RS[mode] = r
    ok(f"{label}: os dois vídeos chegam inteiros e iguais",
       all(os.path.isfile(r[k]["path"]) and hashlib.sha256(open(r[k]["path"], "rb").read()).digest()
           == hashlib.sha256(DATA[p]).digest() for k, p in (("a", "/a.mp4"), ("b", "/b.mp4"))))
    ok(f"{label}: uma transferência por vez", r["peak"] <= 1, r["peak"])
r0, r1 = RS[0], RS[1]
ok("com prioridade o adiantado foi interrompido", r1.get("preempted", 0) >= 1, r1.get("preempted"))
ok("sem prioridade ele não foi", r0.get("preempted", 0) == 0)
ok("o pedido toca bem antes (menos da metade da espera)", r1["b_wait"] < r0["b_wait"] / 2, (r0["b_wait"], r1["b_wait"]))
resumed = [x for x in r1["log"] if x[0] == "GET" and x[1] == "/a.mp4" and x[2] > 0]
ok("o adiantado continuou de onde parou (pedido com Range)", resumed, r1["log"])
extra = len(r1["log"]) - len(r0["log"])
print(f"  pedidos ao servidor: antes {len(r0['log'])}, depois {len(r1['log'])} (diferença {extra:+d})")
ok("a interrupção custa no máximo 2 pedidos a mais por vez", extra <= 2 * max(1, r1.get("preempted", 1)), extra)
ok("o pedido não sobra .part", not [n for n in os.listdir(r1["cache"]) if n.startswith("b") and n.endswith(".part")])
print("RESULTADO", sum(R), "/", len(R))
