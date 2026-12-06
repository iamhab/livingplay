# SPDX-License-Identifier: MIT
# Copyright (c) 2026 André Habib - Livingplay (https://github.com/iamhab/livingplay)
"""Botões que não somem, Conectar/Desconectar, excluir na tela principal, pergunta ao fechar e pular anúncio."""
import _isolate  # noqa: F401 - isola os dados do usuário; tem de vir antes de importar o programa
import os, sys, threading, time, tempfile, json

S = tempfile.mkdtemp(prefix="tv_")
os.environ["HOME"] = S
open(S + "/.livingplay.json", "w").write('{"lang":"pt","terms_ok":2}')
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import livingplay as cp
import ui_widgets, dialogs, tv_youtube

cp.CFGS["cache"] = os.path.join(S, "videos")
cp.ensure_tools = lambda: ("ffmpeg", "deno"); cp.update_ytdlp=lambda *a, **k: False; cp.App.discover = lambda s, how="auto": None
RES = []


def ok(name, cond, extra=""):
    RES.append(bool(cond)); print(("OK     " if cond else "FALHOU ") + name, extra, flush=True)


def video(vid):
    os.makedirs(cp.CFGS["cache"], exist_ok=True)
    p = os.path.join(cp.CFGS["cache"], f"V [{vid}].mp4")
    open(p, "wb").write(b"x" * 4096)
    json.dump({"path": p, "ctype": "video/mp4"}, open(os.path.join(cp.CFGS["cache"], vid + ".video.json"), "w"))
    return p


app = cp.App()
old, new = video("aaaaaaaaaaa"), video("bbbbbbbbbbb")
answers = []
asked = []
dialogs.choose = lambda *a: (asked.append(a[2]), answers.pop(0))[1]


def widgets(w):
    for c in w.winfo_children():
        yield c
        yield from widgets(c)


def blank():
    """Imagens na tela que deixaram de existir (é assim que um botão 'some')."""
    app.update()
    alive = set(app.tk.splitlist(app.tk.call("image", "names")))
    return [str(w) for w in widgets(app) if isinstance(w, cp.tk.Canvas)
            for i in w.find_all() if w.type(i) == "image" and w.itemcget(i, "image") not in alive]


def step1():
    app.update()
    for n in range(2500):  # muito mais desenhos novos do que a memória guarda, como a linha do tempo em minutos
        app.tl.config(to=3000)
        app.tl.set(n)
    ok("botões continuam desenhados depois de muitos redesenhos", not blank(), blank()[:3])
    ok("Conectar e Desconectar sempre visíveis, sem TV",
       app.conn_btn.winfo_ismapped() and app.disc_btn.winfo_ismapped())
    ok("botão de excluir na tela principal", app.delv_btn.winfo_ismapped())
    used = []
    app.connect = lambda name, how="user": used.append(name)
    app.devices = {"Quarto": object(), "Sala": object()}; app.cfg["last"] = "Sala"
    app.conn_btn.invoke()
    ok("Conectar usa a última TV", used == ["Sala"], used)

    sent = []

    class MC:
        status = type("S", (), {"media_session_id": 7})()
        def send_message(s, data, **k): sent.append(data)

    tv = type("T", (), {"app_id": tv_youtube.APP_ID, "media_controller": MC()})()
    tv_youtube.skip_ad(tv)
    ok("pede para pular o anúncio", sent == [{"type": "SKIP_AD", "mediaSessionId": 7}], sent)
    tv.app_id = "OUTRO"
    ok("não pede em outro aplicativo da TV", not tv_youtube.skip_ad(tv))

    app.new_downloads.add(new)
    answers.append(None); app.on_close()
    ok("fechar a pergunta mantém o programa aberto", not app.closing and os.path.exists(new))
    ok("a pergunta é a pedida", asked[-1].startswith("Você deseja excluir os vídeos baixados recentemente"))
    answers.append(True); app.on_close()


app.after(1500, step1)
app.mainloop()
ok("Excluir: apaga o baixado agora e o controle dele",
   not os.path.exists(new) and not os.path.exists(os.path.join(cp.CFGS["cache"], "bbbbbbbbbbb.video.json")))
ok("e mantém o que já existia antes", os.path.exists(old))
print("RESULTADO", sum(RES), "/", len(RES))
