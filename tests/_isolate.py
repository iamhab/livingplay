# SPDX-License-Identifier: MIT
# Copyright (c) 2026 André Habib - Livingplay (https://github.com/iamhab/livingplay)
"""Isolamento dos testes e das medições. Importe ANTES de qualquer módulo do programa.

O Python do Windows ignora HOME em os.path.expanduser; sem isto os roteiros usariam a configuração e o
cache reais. Aqui: (1) HOME/USERPROFILE e expanduser apontam para uma pasta temporária; (2) um gancho de
auditoria recusa qualquer acesso deste processo aos dados reais do Livingplay e qualquer "pip install"."""
import json, os, sys, tempfile

MARK = "ISOLAMENTO VIOLADO"

if "livingplay" in sys.modules:
    raise SystemExit(MARK + ": livingplay foi importado antes de tests/_isolate.py")

_orig_expanduser = os.path.expanduser


def _norm(p):
    p = os.fsdecode(p)
    if p.startswith("\\\\?\\"):
        p = p[4:]
    return os.path.normcase(os.path.abspath(p))


_inherited = os.environ.get("LP_ISO_REAL", "").split(os.pathsep)  # processo filho de outro já isolado
REAL_HOMES = sorted({_norm(h) for h in (_orig_expanduser("~"), os.environ.get("USERPROFILE"), os.environ.get("HOME"),
                                        *_inherited) if h and not h.startswith("~")})
if not REAL_HOMES:
    raise SystemExit(MARK + ": não sei qual é a pasta do usuário")


def _protected():
    prefixes, exact = [], []
    temp = _norm(tempfile.gettempdir()) + os.sep
    repo = _norm(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))) + os.sep
    for h in REAL_HOMES:
        prefixes.append(os.path.join(h, os.path.normcase(".livingplay")))  # .livingplay.json, .log, .pause, _window...
        dirs = [os.path.join(h, os.path.normcase(n)) for n in ("LivingplayCache", "ChromecastPlayerCache")]
        exact.append(os.path.join(h, "cookies.txt"))
        try:  # pasta de vídeos escolhida pelo usuário (só leitura da configuração, antes de ligar o gancho)
            with open(os.path.join(h, ".livingplay.json"), encoding="utf-8") as f:
                custom = json.load(f).get("cache")
            if isinstance(custom, str) and custom:
                c = _norm(custom)
                if os.path.dirname(c) != c and not any(x.startswith(c + os.sep) for x in (temp, repo, h + os.sep)):
                    dirs.append(c)
        except Exception:
            pass
        exact += dirs
        prefixes += [d + os.sep for d in dirs]
    return tuple(prefixes), frozenset(exact)


PREFIXES, EXACT = _protected()


def is_protected(path):
    if not isinstance(path, (str, bytes, os.PathLike)):
        return False  # descritor de arquivo
    try:
        p = _norm(os.fspath(path))
    except Exception:
        return False
    return p in EXACT or p.startswith(PREFIXES)


_ONE = {"open", "os.remove", "os.utime", "os.mkdir", "os.rmdir", "os.listdir", "os.scandir", "os.truncate",
        "os.chmod", "os.startfile", "shutil.rmtree"}
_TWO = {"os.rename", "os.link", "os.symlink", "shutil.move", "shutil.copyfile", "shutil.copytree"}


def _deny(what):
    text = f"{MARK}: {what}"
    try:
        sys.__stderr__.write(text + "\n")
        sys.__stderr__.flush()
    except Exception:
        pass
    raise PermissionError(text)


def _hook(event, args):
    if event in _ONE:
        if args and is_protected(args[0]):
            _deny(f"{event} em {args[0]!r}")
    elif event in _TWO:
        for a in args[:2]:
            if is_protected(a):
                _deny(f"{event} em {a!r}")
    elif event == "subprocess.Popen":
        argv = args[1] if len(args) > 1 else ()
        _check_command(argv)


def _check_command(argv):
    """No Windows o gancho recebe a linha de comando já montada (um texto); nos outros, a lista."""
    if isinstance(argv, (str, bytes)):
        line = os.fsdecode(argv)
    else:
        line = " ".join(os.fsdecode(a) for a in (argv or ()))
    if " pip install " in f" {line} ":
        _deny("pip install durante teste (mudaria o ambiente do usuário)")
    low = os.path.normcase(line)
    hit = next((p for p in (*PREFIXES, *EXACT) if p in low), None)
    if hit:
        _deny(f"programa externo com {hit!r}")


# ---------- redirecionamento ----------
ROOT = tempfile.mkdtemp(prefix="lp_iso_")
FAKE_HOME = os.path.join(ROOT, "home")
os.makedirs(FAKE_HOME)
if os.name != "nt" and "PLAYWRIGHT_BROWSERS_PATH" not in os.environ:
    _pw = os.path.join(REAL_HOMES[0], ".cache", "ms-playwright")
    if os.path.isdir(_pw):
        os.environ["PLAYWRIGHT_BROWSERS_PATH"] = _pw
os.environ["LP_ISO_REAL"] = os.pathsep.join(REAL_HOMES)
os.environ["HOME"] = os.environ["USERPROFILE"] = FAKE_HOME
if os.name == "nt":
    os.environ["HOMEDRIVE"], os.environ["HOMEPATH"] = os.path.splitdrive(FAKE_HOME)
os.environ.setdefault("CP_NO_LAUNCH", "1")  # nenhum roteiro abre o navegador de verdade sem querer


def _expanduser(path):
    p = os.fspath(path)
    s = os.fsdecode(p)
    if not s.startswith("~") or (len(s) > 1 and s[1] not in ("/", os.sep)):
        return _orig_expanduser(p) if s.startswith("~") else p
    home = os.environ.get("HOME") or FAKE_HOME  # os roteiros trocam HOME por uma pasta própria
    if _norm(home) in REAL_HOMES:
        _deny("HOME voltou a apontar para a pasta real")
    out = home + s[1:]
    return os.fsencode(out) if isinstance(p, bytes) else out


os.path.expanduser = _expanduser
if _norm(os.path.expanduser("~")) in REAL_HOMES:
    raise SystemExit(MARK + ": o redirecionamento não está ativo")
sys.addaudithook(_hook)
