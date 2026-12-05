# SPDX-License-Identifier: MIT
# Copyright (c) 2026 André Habib - Livingplay (https://github.com/iamhab/livingplay)
"""Abertura e atualização do yt-dlp: as ferramentas são liberadas primeiro, e o yt-dlp nunca é trocado enquanto
alguém o usa (nem usado enquanto é trocado). Nada é instalado de verdade."""
import _isolate  # noqa: F401 - isola os dados do usuário; tem de vir antes de importar o programa
import os, sys, tempfile, threading, time, types

D = tempfile.mkdtemp(prefix="tv_")
os.environ["HOME"] = D
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import livingplay as cp

R = []


def ok(n, c, x=""):
    R.append(bool(c))
    print(("OK     " if c else "FALHOU ") + n, x, flush=True)


cp.HOME = D
stamp = os.path.join(D, "." + cp.APP_SLUG + ".ytdlp")
events, gate = [], threading.Event()


def fake_pip(*pkgs):
    events.append("pip começou")
    gate.wait(5)
    events.append("pip terminou")


cp.pip_install = fake_pip
release = threading.Event()


def user(name, hold):
    with cp.YTDLP.use():
        events.append(name + " usando")
        hold.wait(5)
        events.append(name + " soltou")


def start(fn, *a):
    t = threading.Thread(target=fn, args=a, daemon=True)
    t.start()
    return t


sys.modules["yt_dlp_falso"] = types.ModuleType("yt_dlp_falso")
u1 = start(user, "download", release)
time.sleep(.1)
up = start(cp.update_ytdlp, False, lambda: events.append("aviso"))
time.sleep(.2)
ok("a atualização espera quem está usando", "pip começou" not in events and "yt_dlp_falso" in sys.modules, events)
later = threading.Event()
later.set()
u2 = start(user, "outro", later)
time.sleep(.1)
ok("quem chega antes da folga não é atrasado", "outro usando" in events, events)
release.set()
time.sleep(.2)
ok("com a folga, a atualização começa e avisa", events[-2:] == ["aviso", "pip começou"], events)
u3 = start(user, "tarde", later)
time.sleep(.2)
ok("durante a troca ninguém usa o yt-dlp", "tarde usando" not in events, events)
gate.set()
for t in (u1, up, u2, u3):
    t.join(5)
ok("depois da troca o uso segue", events.index("tarde usando") > events.index("pip terminou"), events)
ok("a versão antiga sai da memória", "yt_dlp_falso" not in sys.modules)
events.clear()
ok("atualizado há pouco: não repete", cp.update_ytdlp() is False and not events, events)


def boom(*pkgs):
    raise OSError("sem rede")


os.remove(stamp)
cp.pip_install = boom
ok("falha do pip não deixa o yt-dlp travado", cp.update_ytdlp() is False)
done = start(user, "depois", later)
done.join(2)
ok("e o uso continua liberado", not done.is_alive())

# a abertura libera as ferramentas antes de limpar e atualizar
order = []
real = cp.update_ytdlp
cp.update_ytdlp = lambda **k: order.append("atualiza")
cp.CFGS["tv_screens"] = False
app = types.SimpleNamespace(delete_pending=lambda: order.append("pendentes"), get_tools=lambda: order.append("ferramentas"),
                            request_cleanup=lambda: order.append("limpeza"), target="cast", cast=None,
                            msg=lambda *a: None)
cp.App.prepare(app)
cp.update_ytdlp = real
ok("ordem da abertura", order == ["pendentes", "ferramentas", "limpeza", "atualiza"], order)
print("RESULTADO", sum(R), "/", len(R))
