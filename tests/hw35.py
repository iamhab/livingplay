# SPDX-License-Identifier: MIT
# Copyright (c) 2026 André Habib - Livingplay (https://github.com/iamhab/livingplay)
"""Conversão local: leitura única do arquivo, codificador de placa só com teste real e ligado em Ajustes,
com volta ao libx264 se a placa falhar."""
import _isolate  # noqa: F401 - isola os dados do usuário; tem de vir antes de importar o programa
import os, subprocess, sys, tempfile

S = tempfile.mkdtemp(prefix="tv_")
os.environ["HOME"] = S
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import imageio_ffmpeg
import livingplay as cp
import mediatools as mt

ff = imageio_ffmpeg.get_ffmpeg_exe()
cp.CFGS["cache"] = S + "/cache"
RES = []


def ok(n, c, x=""):
    RES.append(bool(c))
    print(("OK     " if c else "FALHOU ") + n, x, flush=True)


src = S + "/cam.mkv"
subprocess.run([ff, "-loglevel", "error", "-y", "-f", "lavfi", "-i", "testsrc=s=320x240:r=25:d=2", "-f", "lavfi", "-i",
                "sine=d=2", "-c:v", "mpeg4", "-c:a", "mp2", src], check=True)

calls = []
real_run = subprocess.run


def spy(cmd, *a, **k):
    calls.append(list(cmd))
    return real_run(cmd, *a, **k)


mt.subprocess.run = spy
cp.subprocess.run = spy

ok("sem placa de vídeo neste computador, o teste real devolve None", mt.hw_encoder(ff) is None or mt.hw_encoder(ff).startswith("h264_"))
n_probe = len(calls)
mt.hw_encoder(ff)
ok("o teste da placa roda uma vez só", len(calls) == n_probe)
for enc in ("h264_nvenc", "h264_qsv", "h264_amf", None):
    a = mt.h264_args(enc)
    ok(f"argumentos de {enc or 'libx264'}", a[:2] == ["-c:v", enc or "libx264"], a)

calls.clear()
i0 = cp.prepare_local(src, ff)
reads = [c for c in calls if "-i" in c and c[-1] == src and "-f" not in c]
ok("arquivo de vídeo lido uma vez só (antes eram 2 leituras)", len(reads) == 1, len(reads))
ok("converteu para h264", mt.video_codec(ff, i0["path"]) == "h264")
calls.clear()
os.remove(i0["path"])
cp.prepare_local(src, ff)
ok("segunda conversão não lê o arquivo de novo", not [c for c in calls if c[-1] == src and "-f" not in c], len(calls))

# placa "ligada" mas que falha no arquivo: volta ao libx264 e o resultado é válido
os.remove(i0["path"]) if os.path.isfile(i0["path"]) else None
cp.CFGS["hw_encode"] = True
mt._HW[ff] = "h264_nvenc"  # simula teste que passou; o ffmpeg daqui não tem o codificador, então vai falhar
calls.clear()
i1 = cp.prepare_local(src, ff)
tried = [c for c in calls if "h264_nvenc" in c and "-f" not in c[:12]]
ok("tentou a placa primeiro", bool(tried))
ok("e voltou ao libx264 quando falhou, com arquivo válido", mt.video_codec(ff, i1["path"]) == "h264" and os.path.getsize(i1["path"]) > 1000)
ok("a placa que falhou não é tentada de novo", mt._HW[ff] is None)
cp.CFGS["hw_encode"] = False
ok("sem a opção ligada nunca usa placa", cp.sanitize_cfg({"hw_encode": "x"}).get("hw_encode") is None)
ok("cover_fps validado (1 a 30)", cp.sanitize_cfg({"cover_fps": 2}).get("cover_fps") == 2 and "cover_fps" not in cp.sanitize_cfg({"cover_fps": 99}) and "cover_fps" not in cp.sanitize_cfg({"cover_fps": "x"}))
import visuals
au = S + "/a.m4a"
subprocess.run([ff, "-loglevel", "error", "-y", "-f", "lavfi", "-i", "sine=d=6", "-c:a", "aac", au], check=True)
res = {}
for fps in (10, 2):
    out = S + f"/cap{fps}.mp4"
    good = visuals.build(ff, au, out, "cover", "Titulo", "Artista", "Livingplay", "TOCANDO", fps=fps)
    err = subprocess.run([ff, "-hide_banner", "-i", out], capture_output=True, text=True).stderr
    import re as _re
    d = _re.search(r"Duration: (\d+):(\d+):([\d.]+)", err)
    res[fps] = (good, round(int(d.group(2)) * 60 + float(d.group(3)), 1), "h264" in err)
ok("capa a 10 e a 2 fps: mesma duração do áudio e h264", res[10][0] and res[2][0] and res[10][1] == res[2][1] == 6.0 and res[10][2] and res[2][2], res)
print("RESULTADO", sum(RES), "/", len(RES))
