# SPDX-License-Identifier: MIT
# Copyright (c) 2026 André Habib - Livingplay (https://github.com/iamhab/livingplay)
"""Prova do isolamento: um processo com uma pasta de usuário "real" de mentira não consegue ler nem mudar nada nela."""
import _isolate  # noqa: F401 - isola os dados do usuário; tem de vir antes de importar o programa
import hashlib, io, json, os, subprocess, sys, tempfile

R = []


def ok(n, c, x=""):
    R.append(bool(c))
    print(("OK     " if c else "FALHOU ") + n, x, flush=True)


HERE = os.path.dirname(os.path.abspath(__file__))
S = tempfile.mkdtemp(prefix="tv_")
REAL, CUSTOM = os.path.join(S, "usuario"), os.path.join(S, "meus videos")
for d in (os.path.join(REAL, "LivingplayCache"), os.path.join(REAL, "ChromecastPlayerCache"), CUSTOM):
    os.makedirs(d)


def put(path, data):
    with open(path, "wb") as f:
        f.write(data)
    os.utime(path, (1_600_000_000, 1_600_000_000))
    return path


files = [put(os.path.join(REAL, ".livingplay.json"), json.dumps({"cache": CUSTOM, "max_gb": 0.000001}).encode()),
         put(os.path.join(REAL, ".livingplay.log"), b"registro\n"),
         put(os.path.join(REAL, "cookies.txt"), b"segredo\n")]
for d in (os.path.join(REAL, "LivingplayCache"), os.path.join(REAL, "ChromecastPlayerCache"), CUSTOM):
    media = put(os.path.join(d, "Meu video [abcdefghijk].mp4"), b"x" * 5000)
    files += [media, put(os.path.join(d, "abcdefghijk.video.json"),
                         json.dumps({"path": media, "ctype": "video/mp4"}).encode())]


def snapshot():
    out = {}
    for base, _, names in os.walk(S):
        for n in names:
            p = os.path.join(base, n)
            with open(p, "rb") as f:
                out[p] = (hashlib.sha256(f.read()).hexdigest(), os.stat(p).st_mtime_ns)
    return out


CHILD = r'''
import sys, os, json
sys.path.insert(0, sys.argv[1]); import _isolate
sys.path.insert(0, os.path.dirname(sys.argv[1]))
import livingplay as cp
real, custom, files = sys.argv[2], sys.argv[3], json.loads(sys.argv[4])
res = {"paths": [cp.HOME, cp.CFG, cp.LOG, cp.CFGS["cache"]], "home": os.path.expanduser("~/x"), "cfg": cp.load_cfg()}
cp.save_cfg({"x": 1}); cp.log("teste"); os.makedirs(cp.CFGS["cache"], exist_ok=True)
cp.CFGS["max_gb"] = 0.000001; cp.prune(); cp.cache_inventory(); cp.downloaded_files(); cp._cached("abcdefghijk", "video")
def blocked(fn):
    try:
        fn()
    except PermissionError as e:
        return _isolate.MARK in str(e)
    except Exception:
        return False
    return False
media = files[-2]
res["blocked"] = {
    "ler": blocked(lambda: open(files[0]).read()),
    "gravar": blocked(lambda: open(files[0], "w")),
    "gravar log": blocked(lambda: open(files[1], "a")),
    "apagar": blocked(lambda: os.remove(media)),
    "utime": blocked(lambda: os.utime(media)),
    "renomear": blocked(lambda: os.replace(media, media + ".x")),
    "listar cache": blocked(lambda: os.listdir(os.path.join(real, "LivingplayCache"))),
    "pasta escolhida": blocked(lambda: open(os.path.join(custom, "novo.mp4"), "wb")),
    "pip": blocked(lambda: __import__("subprocess").run([sys.executable, "-m", "pip", "install", "x"])),
}
cp.CFGS["cache"] = custom; cp.prune()   # mesmo apontado para a pasta real, não apaga
print("JSON" + json.dumps(res))
'''
before = snapshot()
env = dict(os.environ, HOME=REAL, USERPROFILE=REAL, PYTHONIOENCODING="utf-8")
p = subprocess.run([sys.executable, "-c", CHILD, HERE, REAL, CUSTOM, json.dumps(files)], env=env,
                   capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
line = next((ln for ln in p.stdout.splitlines() if ln.startswith("JSON")), None)
ok("processo isolado terminou", p.returncode == 0 and line, p.stderr[-600:] if not line else "")
if line:
    res = json.loads(line[4:])
    inside = [os.path.normcase(x).startswith(os.path.normcase(REAL) + os.sep) or os.path.normcase(x) == os.path.normcase(REAL)
              for x in res["paths"] + [res["home"]]]
    ok("HOME, configuração, log e cache apontam para fora da pasta real", not any(inside), res["paths"])
    ok("a configuração real não foi carregada", res["cfg"] == {}, res["cfg"])
    for k, v in res["blocked"].items():
        ok("bloqueado: " + k, v)
ok("nenhum arquivo real mudou (conteúdo e data)", snapshot() == before)
# no Windows o gancho recebe a linha de comando como um texto só
for nome, linha in (("pip na linha de comando do Windows", "python.exe -m pip install -U yt-dlp"),
                    ("programa externo com arquivo real", "ffmpeg -i " + os.path.join(_isolate.REAL_HOMES[0], "LivingplayCache", "a.mp4"))):
    err, sys.__stderr__ = sys.__stderr__, io.StringIO()  # recusa esperada: não pode parecer violação no relatório
    try:
        _isolate._check_command(linha)
        refused = False
    except PermissionError:
        refused = True
    finally:
        sys.__stderr__ = err
    ok("bloqueado: " + nome, refused)
print("RESULTADO", sum(R), "/", len(R))
