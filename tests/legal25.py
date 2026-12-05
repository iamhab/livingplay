# SPDX-License-Identifier: MIT
# Copyright (c) 2026 André Habib - Livingplay (https://github.com/iamhab/livingplay)
"""Proteções legais: aceite expresso dos termos e "Pular anúncio" desligado por padrão."""
import _isolate  # noqa: F401 - isola os dados do usuário; tem de vir antes de importar o programa
import os, sys, tempfile, json

S = tempfile.mkdtemp(prefix="tv_")
os.environ["HOME"] = S
open(S + "/.livingplay.json", "w").write('{"lang":"pt","terms_ok":1}')  # aceitou a versão antiga dos termos
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import livingplay as cp
import terms
from app_info import TERMS_VERSION

cp.CFGS["cache"] = os.path.join(S, "videos")
cp.ensure_tools = lambda: ("ffmpeg", "deno"); cp.update_ytdlp=lambda *a, **k: False; cp.App.discover = lambda s, how="auto": None
RES = []


def ok(name, cond, extra=""):
    RES.append(bool(cond)); print(("OK     " if cond else "FALHOU ") + name, extra, flush=True)


ok("pular anúncio vem desligado", cp.CFGS.get("skip_ad") is False)
ok("ajuste estranho de pular anúncio é descartado", "skip_ad" not in cp.sanitize_cfg({"skip_ad": "sim"}))
ok("backup não liga o pular anúncio", "skip_ad" not in cp.App.EXPORT_KEYS)

cp.App.ask_terms = lambda self: None  # o teste abre a janela à mão
app = cp.App()
app.update()
ok("termos antigos pedem novo aceite", app.cfg.get("terms_ok") != TERMS_VERSION, app.cfg.get("terms_ok"))

g = terms.TermsGate(app); app.update()
ok("botão começa desativado", g.b_ok.disabled)
g._accept(); app.update()
ok("sem a caixa marcada não aceita", not g.accepted and g.winfo_exists())
g.var_ck.set(True); g._sync()
ok("caixa marcada libera o botão", not g.b_ok.disabled)
g._accept()
ok("aceite expresso vale", g.accepted)

g = terms.TermsGate(app); app.update()
g.var_ck.set(True); g._sync(); g._close()
ok("fechar a janela é recusa, mesmo com a caixa marcada", not g.accepted)

g = terms.TermsGate(app, read_only=True); app.update()
ok("modo leitura não tem caixa de aceite", not hasattr(g, "var_ck"))
g._close()

app.var_skipad.set(True); app.apply_settings()
ok("ligar em Ajustes salva a escolha", cp.CFGS["skip_ad"] is True and app.cfg.get("skip_ad") is True)
app.var_skipad.set(False); app.apply_settings()
ok("desligar de novo", cp.CFGS["skip_ad"] is False and app.cfg.get("skip_ad") is False)

print("RESULTADO", sum(RES), "/", len(RES))
os._exit(0 if all(RES) else 1)
