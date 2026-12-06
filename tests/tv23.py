# SPDX-License-Identifier: MIT
# Copyright (c) 2026 André Habib - Livingplay (https://github.com/iamhab/livingplay)
"""Telas "Conectado" e "Desconectado" na TV, com uma TV simulada."""
import _isolate  # noqa: F401 - isola os dados do usuário; tem de vir antes de importar o programa
import os, sys, threading, time, tempfile, urllib.request

S = tempfile.mkdtemp(prefix="tv_")
os.environ["HOME"] = S
open(S + "/.livingplay.json", "w").write('{"lang":"pt","terms_ok":2}')
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import imageio_ffmpeg
ff = imageio_ffmpeg.get_ffmpeg_exe()
import livingplay as cp
import tv_screens

cp.ensure_tools = lambda: (ff, "deno"); cp.update_ytdlp=lambda *a, **k: False; cp.App.discover = lambda s: None
cp.lan_ip = lambda *a: "127.0.0.1"
RES, LOG = [], []


def ok(name, cond, extra=""):
    RES.append(bool(cond)); print(("OK     " if cond else "FALHOU ") + name, extra, flush=True)


class MC:
    def __init__(s, tv): s.tv, s.status = tv, None
    def register_status_listener(s, l): pass
    def block_until_active(s, timeout=0): pass
    def stop(s): LOG.append((s.tv.cast_info.host, "stop"))

    def play_media(s, url, ctype, **kw):
        data = urllib.request.urlopen(url, timeout=10)
        name = "connected" if "lp-tv-connected" in url else "disconnected" if "lp-tv-disconnected" in url else "other"
        LOG.append((s.tv.cast_info.host, name, ctype, data.headers.get("Content-Type"), len(data.read())))
        s.tv.app_id = tv_screens.DEFAULT_APP


class TV:
    class sc: is_connected = True
    socket_client = sc()
    status = None

    def __init__(s, host, app_id=None):
        s.cast_info = type("I", (), {"host": host, "port": 8009})()
        s.app_id, s.media_controller = app_id, MC(s)

    def wait(s, timeout=0): pass
    def set_volume(s, v): pass
    def quit_app(s): LOG.append((s.cast_info.host, "quit")); s.app_id = None
    def disconnect(s, timeout=0): LOG.append((s.cast_info.host, "closed"))


def wait_for(cond, secs=60):
    end = time.time() + secs
    while time.time() < end:
        if cond():
            return True
        time.sleep(.2)
    return False


def seen(host, what):
    return [e for e in LOG if e[0] == host and e[1] == what]


app = cp.App()
app.direct = lambda host: TV(host)


def steps():
    try:
        time.sleep(1)
        a = TV("10.0.0.1"); app.devices = {"Sala": a}
        app.connect("Sala")
        ok("ao conectar, a TV recebe a animação", wait_for(lambda: seen("10.0.0.1", "connected")), LOG[:1])
        ok("o vídeo é entregue como video/mp4", LOG and LOG[0][2:4] == ("video/mp4", "video/mp4") and LOG[0][4] > 10000, LOG[:1])
        ok("depois fica a imagem parada",
           wait_for(lambda: any(e[2] == "image/png" and e[3] == "image/png" for e in seen("10.0.0.1", "connected"))))
        ok("botão Desconectar aparece", wait_for(lambda: app.disc_btn not in app.bar_flow.hidden, 5))
        LOG.clear(); app.ui(app.disconnect_tv)
        ok("ao desconectar, a TV mostra 'Desconectado'", wait_for(lambda: seen("10.0.0.1", "disconnected")))
        ok("depois volta à tela inicial e a conexão fecha",
           wait_for(lambda: seen("10.0.0.1", "quit") and seen("10.0.0.1", "closed")), LOG)
        ok("o programa fica sem TV", app.chromecast is None and app.cast is None)
        ok("um aparelho novo fica pronto para reconectar", app.devices.get("Sala") not in (None, a))
        # conexão automática não passa por cima de outro aplicativo
        LOG.clear(); busy = TV("10.0.0.2", app_id="NETFLIX"); app.devices = {"Quarto": busy}
        app.connect("Quarto", how="auto"); time.sleep(2)
        ok("conexão automática respeita o que já está na TV", not LOG, LOG)
        app.ui(app.disconnect_tv); wait_for(lambda: seen("10.0.0.2", "closed"))
        ok("e desconectar também não mexe nela", not seen("10.0.0.2", "disconnected") and not seen("10.0.0.2", "quit"), LOG)
        # reconexão depois de uma queda é silenciosa
        LOG.clear(); c = TV("10.0.0.3"); app.devices = {"Sala": c}
        app.connect("Sala", how="again"); time.sleep(1.5)
        ok("reconexão depois de queda não mostra tela", not LOG, LOG)
        # trocar de TV: despedida na antiga, boas-vindas na nova
        d = TV("10.0.0.4"); app.devices["Escritório"] = d; c.app_id = None
        app.connect("Escritório")
        ok("trocar de TV: a antiga mostra 'Desconectado'", wait_for(lambda: seen("10.0.0.3", "quit")), LOG)
        ok("e a nova mostra 'Conectado'", wait_for(lambda: seen("10.0.0.4", "connected")), LOG)
        # desligado nos ajustes
        LOG.clear(); cp.CFGS["tv_screens"] = False; e = TV("10.0.0.5")
        app.connected_screen(e); time.sleep(1)
        ok("com as telas desligadas nada é enviado", not LOG)
        cp.CFGS["tv_screens"] = True
        files = os.listdir(os.path.join(cp.CFGS["cache"], "screens"))
        ok("telas guardadas uma vez só (2 vídeos e 2 imagens)", len(files) == 4, files)
        ok("não aparecem nos Arquivados", not [x for x in cp.downloaded_files() if "lp-tv" in x["path"]])
    except Exception:
        import traceback; traceback.print_exc(); RES.append(False)
    LOG.clear()
    app.ui(app.on_close)


threading.Thread(target=steps, daemon=True).start()
t0 = time.time()
app.mainloop()
ok("ao fechar o programa, a TV mostra 'Desconectado' antes de ele sair",
   seen("10.0.0.4", "disconnected") and seen("10.0.0.4", "quit"), LOG)
print("RESULTADO", sum(RES), "/", len(RES))
