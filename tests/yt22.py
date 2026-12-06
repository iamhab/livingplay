# SPDX-License-Identifier: MIT
# Copyright (c) 2026 André Habib - Livingplay (https://github.com/iamhab/livingplay)
"""Bloqueios do YouTube: reconhecer o erro, pausar os downloads, tocar pelo YouTube da TV e acompanhar o fim."""
import _isolate  # noqa: F401 - isola os dados do usuário; tem de vir antes de importar o programa
import os, sys, threading, time, json, tempfile

S = tempfile.mkdtemp(prefix="tv_")
os.environ["HOME"] = S
open(S + "/.livingplay.json", "w").write('{"lang":"pt","terms_ok":2}')
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import imageio_ffmpeg
ff = imageio_ffmpeg.get_ffmpeg_exe()
import livingplay as cp
import yt_guard, tv_youtube
from i18n import T

cp.ensure_tools = lambda: (ff, "deno"); cp.update_ytdlp=lambda *a, **k: False; cp.App.discover = lambda s: None
cp.CFGS["tv_screens"] = False
RES = []


def ok(name, cond, extra=""):
    RES.append(bool(cond)); print(("OK     " if cond else "FALHOU ") + name, extra, flush=True)


# ---- tipos de erro (mensagens como o yt-dlp escreve)
for text, kind in (
        ("ERROR: [youtube] x: Sign in to confirm you’re not a bot. Use --cookies", "block"),
        ("ERROR: unable to download video data: HTTP Error 429: Too Many Requests", "block"),
        ("ERROR: [youtube] x: Sign in to confirm your age. This video may be inappropriate", "age"),
        ("ERROR: unable to download video data: HTTP Error 403: Forbidden", "refused"),
        ("ERROR: [youtube] x: Video unavailable. This video has been removed", "unavailable"),
        ("ERROR: [youtube] x: Private video. Sign in if you've been granted access", "unavailable"),
        ("ERROR: Unable to download webpage: <urlopen error [Errno 11001] getaddrinfo failed>", "network"),
        ("ERROR: [youtube] x: This video is DRM protected", "drm"),
        ("RuntimeError: LP_LIVE: transmissão ao vivo", "live"),
        ("algo estranho", "other")):
    got = yt_guard.classify(text)
    ok(f"classifica {kind}", got == kind, "" if got == kind else f"{got}: {text}")
ok("só endereços do YouTube", yt_guard.is_youtube("https://music.youtube.com/watch?v=a")
   and not yt_guard.is_youtube("https://youtube.com.exemplo.net/watch?v=a") and not yt_guard.is_youtube(None))
ok("código da playlist", yt_guard.list_id("https://youtube.com/watch?v=a&list=PLabc_1") == "PLabc_1"
   and yt_guard.list_id("https://exemplo.net/?list=PLabc") == "")

# ---- pausa
p = yt_guard.Pause(S + "/pause.json")
ok("primeiro bloqueio abre pausa de 15 min", p.blocked() and 890 < p.until - time.time() <= 900)
ok("bloqueio repetido durante a pausa não estica nem avisa de novo", not p.blocked())
ok("a pausa continua depois de reabrir o programa", yt_guard.Pause(S + "/pause.json").paused())
p.until = 0
ok("bloqueio seguinte espera mais (45 min)", p.blocked() and p.until - time.time() > 2600)
p.until = 0; p.success()
ok("depois de um download certo volta a 15 min", p.blocked() and p.until - time.time() <= 900)
p.until = 0; p.success()
ok("uma recusa só não pausa; duas pausam", not p.refusal() and p.refusal())
open(S + "/bad.json", "w").write("{quebrado")
ok("arquivo de pausa estragado é ignorado", not yt_guard.Pause(S + "/bad.json").paused())
for _ in range(yt_guard.Pause.BACKGROUND_PER_HOUR):
    p.count_background()
ok("limite de downloads adiantados por hora", not p.allow_background())


# ---- acompanhamento do vídeo na TV
class St:
    def __init__(s, state, cid, pos=0, dur=0, reason=None):
        s.player_state, s.content_id, s.adjusted_current_time, s.duration, s.idle_reason = state, cid, pos, dur, reason


now = [0.0]
f = tv_youtube.Follow("aaaaaaaaaaa", 100, clock=lambda: now[0])
ok("ignora o que tocava antes", f.update(St("IDLE", "zzz", reason="FINISHED")) is None)
ok("um anúncio curto não conta como fim", f.update(St("PLAYING", "aaaaaaaaaaa", 14.9, 15)) is None)
ok("no meio: nada", f.update(St("PLAYING", "aaaaaaaaaaa", 50, 100)) is None)
ok("chegou ao fim: avança", f.update(St("PLAYING", "aaaaaaaaaaa", 99.5, 100)) == "finished")
f = tv_youtube.Follow("aaaaaaaaaaa", 100, clock=lambda: now[0])
f.update(St("PLAYING", "aaaaaaaaaaa", 97, 100))
ok("a TV pulou para outro vídeo no fim: avança", f.update(St("PLAYING", "bbbbbbbbbbb", 0, 200)) == "finished")
f = tv_youtube.Follow("aaaaaaaaaaa", 100, clock=lambda: now[0])
f.update(St("PLAYING", "aaaaaaaaaaa", 10, 100))
ok("outro vídeo no meio: espera (pode ser anúncio)", f.update(St("PLAYING", "bbbbbbbbbbb", 1, 30)) is None)
now[0] = 100
ok("outro vídeo por muito tempo: a pessoa trocou, não interfere", f.update(St("PLAYING", "bbbbbbbbbbb", 91, 300)) == "left")
f = tv_youtube.Follow("aaaaaaaaaaa", 100, clock=lambda: now[0])
f.update(St("PLAYING", "aaaaaaaaaaa", 10, 100))
ok("parar no meio não avança", f.update(St("IDLE", "aaaaaaaaaaa", 10, 100, "CANCELLED")) is None)

# ---- o pedido que vai para o YouTube, com as bibliotecas de verdade (só a rede é simulada)
import requests
from pychromecast.controllers.youtube import YouTubeController, TimeoutYouTubeSession
posts = []


class Resp:
    status_code = 200
    content = b'[[0,["c","SID123","",8]],[1,["S","GS456"]]]'
    def raise_for_status(s): pass
    def json(s): return {"screens": [{"loungeToken": "tok"}]}


real_post = requests.post
requests.post = lambda url, **kw: (posts.append((url, kw)), Resp())[1]


class Ctl(YouTubeController):
    def update_screen_id(s): s._screen_id = "tela1"


class MCs:
    status = St("PLAYING", "aaaaaaaaaaa", 30, 100)
    def update_status(s): pass


class Dev:
    media_controller = MCs()
    app_id = tv_youtube.APP_ID
    def register_handler(s, h): s.handler = h


dev = Dev(); dev._lp_youtube = Ctl()
tv_youtube.play(dev, "aaaaaaaaaaa", start=30, timeout=3)
requests.post = real_post
data = [kw["data"] for _, kw in posts if kw.get("data") and "req0__sc" in kw["data"]]
ok("pede à TV o vídeo certo, no ponto certo",
   data and data[0]["req0_videoId"] == "aaaaaaaaaaa" and data[0]["req0_currentTime"] == "30",
   data[:1])


# ---- fila com TV simulada: o download é bloqueado e a TV toca pelo YouTube dela
class MC:
    def __init__(s): s.status = None; s.calls = []
    def register_status_listener(s, l): pass
    def play_media(s, *a, **k): s.calls.append(a)
    def block_until_active(s, timeout=0): pass
    def update_status(s): pass
    def stop(s): pass


class Fake:
    class ci: host = "192.168.100.19"
    cast_info = ci()
    class sc: is_connected = True
    socket_client = sc()
    status = None
    def __init__(s): s.media_controller = MC()
    def wait(s, timeout=0): pass
    def set_volume(s, v): pass
    def register_handler(s, h): pass


played, fetched = [], []
tv_youtube.play = lambda cast, vid, lst="", start=0: played.append((vid, lst, start))


def blocked_fetch(url, vid, *a, **k):
    fetched.append(vid)
    raise RuntimeError("ERROR: Sign in to confirm you’re not a bot")


cp.fetch_video = blocked_fetch
app = cp.App()


def tracks(n):
    return [{"id": f"vid{i:08d}", "title": f"V{i}", "url": f"https://www.youtube.com/watch?v=vid{i:08d}", "dur": 100}
            for i in range(n)]


def steps():
    try:
        time.sleep(1)
        app.get_tools()
        fk = Fake(); app.cast = app.chromecast = fk
        app.tracks = tracks(3); app.play_index(0)
        ok("bloqueio no download: a TV toca pelo YouTube dela", played == [("vid00000000", "", 0)] and app.armed, played)
        ok("os downloads ficam em pausa", app.pause_dl.paused())
        app.play_index(1)
        ok("durante a pausa nem tenta baixar", fetched == ["vid00000000"] and played[-1][0] == "vid00000001", fetched)
        ok("mostra que é pelo YouTube da TV", app.now_state and "YouTube da TV" in app.now_state["extra"])
        app.add_tracks(tracks(2), True)
        ok("'Tocar agora' não derruba a pausa", app.pause_dl.paused() and fetched == ["vid00000000"])
        # fim do vídeo na TV avança a fila
        app.play_index(0); n = len(played)
        fk.media_controller.status = type("M", (St,), {"volume_level": .5})("PLAYING", "vid00000000", 50, 100)
        time.sleep(1.2)
        fk.media_controller.status.adjusted_current_time = 99.8
        for _ in range(30):
            time.sleep(.2)
            if len(played) > n:
                break
        ok("fim na TV: toca o próximo da fila", len(played) == n + 1 and played[-1][0] == "vid00000001", played[n:])
        app.stop(); time.sleep(.2)
        ok("parar encerra o acompanhamento", app.yt_follow is None and not app.armed)
        # sempre pela TV
        cp.CFGS["yt_mode"] = "direct"; app.pause_dl.until = 0; fetched.clear()
        app.play_index(0, start=42)
        ok("modo direto: não baixa nada e respeita o ponto", not fetched and played[-1] == ("vid00000000", "", 42))
        # só baixar
        cp.CFGS["yt_mode"] = "download"; n = len(played)
        app.play_index(0)
        ok("modo só baixar: não usa o YouTube da TV", len(played) == n and fetched == ["vid00000000"] and not app.armed)
        ok("modo só baixar: avisa que parou pelo bloqueio", app.last_msg.startswith("Parei: o YouTube bloqueou"), app.last_msg)
        # sem rede: para em vez de percorrer a fila toda
        cp.CFGS["yt_mode"] = "auto"; app.pause_dl.until = 0; fetched.clear()

        def offline(url, vid, *a, **k):
            fetched.append(vid); raise RuntimeError("getaddrinfo failed")
        cp.fetch_video = offline
        app.tracks = tracks(50); app.play_index(0)
        ok("sem rede: um pedido só", len(fetched) == 1, len(fetched))

        def gone(url, vid, *a, **k):
            fetched.append(vid); raise RuntimeError("Video unavailable")
        cp.fetch_video = gone; fetched.clear(); app.failed.clear()
        app.play_index(0)
        ok("muitas falhas seguidas: para em 5", len(fetched) == 5, len(fetched))
        # playlist que não dá para ler
        got = app.read_failed("https://www.youtube.com/playlist?list=PLabc", RuntimeError("HTTP Error 429"))
        ok("playlist bloqueada vai inteira para a TV", got and got[0]["list"] == "PLabc" and app.pause_dl.paused(), got)
        n = len(played); app.tracks = got; app.play_index(0)
        ok("a TV recebe a playlist", played[n:] == [("", "PLabc", 0)], played[n:])
        ok("a playlist é guardada na sessão", app.compact(got)[0]["list"] == "PLabc")
        ok("ajuste inválido é descartado", "yt_mode" not in cp.sanitize_cfg({"yt_mode": "x"}))
        app.stop(); app.cast = app.chromecast = None
    except Exception:
        import traceback; traceback.print_exc(); RES.append(False)
    print("RESULTADO", sum(RES), "/", len(RES)); app.ui(app.on_close)


threading.Thread(target=steps, daemon=True).start()
app.mainloop()
