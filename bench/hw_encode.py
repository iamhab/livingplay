# SPDX-License-Identifier: MIT
# Copyright (c) 2026 André Habib - Livingplay (https://github.com/iamhab/livingplay)
"""Compara libx264 com os codificadores H.264 de placa de vídeo que funcionarem neste computador:
tempo, tamanho e qualidade (SSIM contra o original). Só mede; não muda nada no programa nem nos seus arquivos.
Uso: python bench/hw_encode.py [--segundos 30] [--arquivo seu_video.mkv]"""
import argparse, json, os, re, subprocess, sys, tempfile, time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import mediatools as mt


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--segundos", type=int, default=30)
    ap.add_argument("--arquivo", help="vídeo seu para testar (só é lido); sem isso usa um vídeo de teste 1080p")
    a = ap.parse_args()
    import imageio_ffmpeg
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    d = tempfile.mkdtemp(prefix="lp_hw_")
    src = a.arquivo
    if not src:
        src = os.path.join(d, "fonte.mkv")
        subprocess.run([ff, "-loglevel", "error", "-y", "-f", "lavfi", "-i",
                        f"testsrc2=s=1920x1080:r=30:d={a.segundos}", "-c:v", "mpeg4", "-q:v", "2", src], check=True)
    found = mt.hw_encoder(ff)
    print("codificador de placa que passou no teste real:", found or "nenhum")
    rows = []
    for enc in (None, "h264_nvenc", "h264_qsv", "h264_amf"):
        if enc and enc != found and not _works(ff, enc):
            rows.append({"codificador": enc, "resultado": "indisponível neste computador"})
            continue
        out = os.path.join(d, f"{enc or 'libx264'}.mp4")
        t0 = time.perf_counter()
        r = subprocess.run([ff, "-nostdin", "-loglevel", "error", "-y", "-i", src, "-map", "0:v:0", *mt.h264_args(enc),
                            "-an", "-t", str(a.segundos), out], capture_output=True, text=True)
        dt = time.perf_counter() - t0
        if r.returncode != 0:
            rows.append({"codificador": enc or "libx264", "resultado": "falhou", "erro": r.stderr[-200:]})
            continue
        s = subprocess.run([ff, "-nostdin", "-hide_banner", "-i", out, "-i", src, "-lavfi", "[0:v][1:v]ssim",
                            "-f", "null", "-"], capture_output=True, text=True).stderr
        m = re.search(r"All:([\d.]+)", s)
        rows.append({"codificador": enc or "libx264", "segundos": round(dt, 2),
                     "MB": round(os.path.getsize(out) / 1e6, 2), "SSIM": float(m.group(1)) if m else None})
    print(json.dumps(rows, ensure_ascii=False, indent=1))
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "hw_encode_resultado.json"), "w",
              encoding="utf-8") as f:
        json.dump({"arquivo": "fonte de teste" if not a.arquivo else os.path.basename(a.arquivo), "linhas": rows}, f,
                  ensure_ascii=False, indent=1)


def _works(ff, enc):
    r = subprocess.run([ff, "-nostdin", "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i",
                        "color=c=black:s=640x360:r=25:d=0.4", "-c:v", enc, "-f", "null", "-"], capture_output=True)
    return r.returncode == 0


if __name__ == "__main__":
    main()
