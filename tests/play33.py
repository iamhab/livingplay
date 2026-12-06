# SPDX-License-Identifier: MIT
# Copyright (c) 2026 André Habib - Livingplay (https://github.com/iamhab/livingplay)
"""play_index: a preparação (baixar, converter, capa, legenda) acontece fora do play_lock; pedido novo, parar,
desconectar e fechar invalidam o que ainda estava sendo preparado, que então não toca."""
import _isolate  # noqa: F401 - isola os dados do usuário; tem de vir antes de importar o programa
import os, random, sys, tempfile, threading, time

S = tempfile.mkdtemp(prefix="tv_")
os.environ["HOME"] = S
open(S + "/.livingplay.json", "w").write('{"lang":"pt","terms_ok":2}')
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import imageio_ffmpeg
import livingplay as cp

ff = imageio_ffmpeg.get_ffmpeg_exe()
cp.ensure_tools = lambda: (ff, "deno")
cp.update_ytdlp = lambda *a, **k: False
cp.App.discover = lambda s: None
cp.lan_ip = lambda *a: "127.0.0.1"
RES, PLAYED = [], []


def ok(n, c, x=""):
    RES.append(bool(c))
    print(("OK     " if c else "FALHOU ") + n, x, flush=True)


class MC:
    def register_status_listener(self, l): pass
    def block_until_active(self, timeout=0): pass
    def enable_subtitle(self, n): pass
    def stop(self): pass

    def play_media(self, url, ctype, **kw):
        PLAYED.append(kw["title"])


class TV:
    class sc: is_connected = True
    socket_client = sc()
    status = None

    def __init__(self):
        self.cast_info = type("I", (), {"host": "10.0.0.1", "port": 8009})()
        self.media_controller = MC()


app = cp.App()
app.server = type("S", (), {"url_for": staticmethod(lambda p, h: "http://x/" + os.path.basename(p))})()
app.tracks = [{"title": f"T{k}", "path": f"/x/{k}.mp4", "id": str(k)} for k in range(8)]
DELAY = [0.5]


def source_for(t):
    time.sleep(DELAY[0])
    return {"title": t["title"], "path": t["path"], "ctype": "video/mp4", "local": True, "duration": 10}


app.source_for = source_for
app.visual_for = lambda *a, **k: None
app.subs_for = lambda *a, **k: None
app.request_cleanup = lambda: None
app.msg = lambda *a, **k: None
app.ui = lambda f: None
app.select_row = lambda i: None
app.render_now = lambda: None


def fresh():
    PLAYED.clear()
    app.cast, app.closing = TV(), False
    app.armed = False


def bg(i, d=0):
    th = threading.Thread(target=lambda: (time.sleep(d), app.play_index(i)))
    th.start()
    return th


def run():
    # 1) uma reprodução normal
    fresh(); DELAY[0] = .1
    app.play_index(2)
    ok("reprodução normal toca o item", PLAYED == ["T2"] and app.armed and app.idx == 2, PLAYED)
    # 2) a trava fica livre durante a preparação
    fresh(); DELAY[0] = .8
    th = bg(1)
    time.sleep(.2)
    t0 = time.time()
    got = app.play_lock.acquire(timeout=.3)
    waited = time.time() - t0
    got and app.play_lock.release()
    ok("play_lock livre enquanto o item é preparado", got and waited < .1, f"{waited * 1000:.0f} ms")
    th.join()
    ok("e o item toca depois da preparação", PLAYED == ["T1"], PLAYED)
    # 3) cliques rápidos: só o último toca
    fresh(); DELAY[0] = .5
    ths = [bg(k, k * .1) for k in range(5)]
    [t.join() for t in ths]
    ok("cliques rápidos: só o último toca", PLAYED == ["T4"], PLAYED)
    # 4) parar durante a preparação
    fresh(); DELAY[0] = .5
    th = bg(3)
    time.sleep(.2)
    app.stop()
    th.join()
    ok("parar durante a preparação: não toca", PLAYED == [], PLAYED)
    # 5) desconectar durante a preparação
    fresh()
    th = bg(3)
    time.sleep(.2)
    app.cast = None
    th.join()
    ok("desconectar durante a preparação: não toca", PLAYED == [], PLAYED)
    # 6) trocar de TV durante a preparação
    fresh()
    th = bg(3)
    time.sleep(.2)
    app.cast = TV()
    th.join()
    ok("trocar de TV durante a preparação: não toca na antiga", PLAYED == [], PLAYED)
    # 7) fechar durante a preparação
    fresh()
    th = bg(3)
    time.sleep(.2)
    app.closing = True
    th.join()
    ok("fechar durante a preparação: não toca", PLAYED == [], PLAYED)
    # 8) depois de tudo isso um novo pedido toca
    fresh(); DELAY[0] = .05
    app.play_index(5)
    ok("depois de parar, um pedido novo toca", PLAYED == ["T5"], PLAYED)
    # 9) estresse: pedidos, paradas e trocas aleatórias, sem travar, e o último pedido vence
    fresh(); DELAY[0] = .03
    rnd = random.Random(7)
    ths, last = [], None
    for n in range(120):
        r = rnd.random()
        if r < .8:
            last = n % 8
            ths.append(bg(last))
        elif r < .9:
            app.stop(); last = None
        else:
            app.cast = TV(); last = None
        time.sleep(rnd.random() * .02)
    [t.join(30) for t in ths]
    ok("estresse: nenhuma thread presa", not any(t.is_alive() for t in ths))
    ok("estresse: play_lock livre no fim", app.play_lock.acquire(timeout=1) and not app.play_lock.release())
    fresh(); DELAY[0] = .02
    app.play_index(6)
    ok("estresse: depois dele ainda toca", PLAYED == ["T6"], PLAYED)
    print("RESULTADO", sum(RES), "/", len(RES), flush=True)
    app.ui = lambda f: None
    os._exit(0)


threading.Thread(target=run, daemon=True).start()
app.after(100, lambda: None)
app.mainloop()
