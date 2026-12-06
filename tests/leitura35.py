# SPDX-License-Identifier: MIT
# Copyright (c) 2026 André Habib - Livingplay (https://github.com/iamhab/livingplay)
"""Conversão local: o arquivo de vídeo é lido uma vez só."""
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

calls.clear()
i0 = cp.prepare_local(src, ff)
reads = [c for c in calls if "-i" in c and c[-1] == src and "-f" not in c]
ok("arquivo de vídeo lido uma vez só (antes eram 2 leituras)", len(reads) == 1, len(reads))
ok("converteu para h264", mt.video_codec(ff, i0["path"]) == "h264")
calls.clear()
os.remove(i0["path"])
cp.prepare_local(src, ff)
ok("segunda conversão não lê o arquivo de novo", not [c for c in calls if c[-1] == src and "-f" not in c], len(calls))

print("RESULTADO", sum(RES), "/", len(RES))
