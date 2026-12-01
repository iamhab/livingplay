# -*- coding: utf-8 -*-
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 André Habib - Livingplay (https://github.com/iamhab/livingplay)
"""Telas de "Conectado" e "Desconectado" na TV.

Cada tela é uma animação curta desenhada com o Pillow e montada pelo ffmpeg (feita uma vez e guardada na subpasta
"screens"), mais uma imagem parada do último quadro, que fica na TV depois da animação."""
import hashlib
import math
import os
import subprocess
import threading

from PIL import Image, ImageDraw, ImageFilter

import visuals

VERSION = 1  # aumente quando o desenho mudar
W, H, FPS = 1920, 1080, 30
ANIM = 2.2  # segundos de animação
HOLD = {"connected": 5.0, "disconnected": 2.2}  # segundos parado no fim do vídeo
SECONDS = {k: ANIM + v for k, v in HOLD.items()}
ACCENT = {"connected": (110, 231, 183), "disconnected": (150, 170, 215)}
GLOW = {"connected": (37, 99, 235), "disconnected": (60, 72, 120)}
PREFIX = "lp-tv-"
DEFAULT_APP, IDLE_APP = "CC1AD845", "E8C28D3C"
_LOCK = threading.Lock()


def is_screen(content_id):
    """O que a TV está mostrando é uma destas telas (e não um vídeo da fila)?"""
    return isinstance(content_id, str) and "/" + PREFIX in content_id


def usable(device):
    return bool(device) and not getattr(device, "is_pc", False) and hasattr(device, "quit_app")


def _ease(x):
    x = min(1.0, max(0.0, x))
    return 1 - (1 - x) ** 3


def _background(kind):
    img = visuals._gradient(W, H, "#05070d", "#101a33").convert("RGBA")
    visuals._glow(img, W // 2, int(H * .40), int(H * .36), "#%02x%02x%02x" % GLOW[kind], .34)
    return img


def _stroke(draw, points, width, color):
    """Linha com pontas e cantos redondos."""
    draw.line(points, fill=color, width=width, joint="curve")
    r = width / 2
    for x, y in (points[0], points[-1]):
        draw.ellipse((x - r, y - r, x + r, y + r), fill=color)


def _partial(points, frac):
    """Os primeiros 'frac' (0 a 1) do comprimento de uma linha."""
    segs = [(a, b, math.dist(a, b)) for a, b in zip(points, points[1:])]
    left = sum(s[2] for s in segs) * frac
    out = [points[0]]
    for a, b, length in segs:
        if left <= 0:
            break
        k = min(1.0, left / length)
        out.append((a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k))
        left -= length
    return out


def _symbol(kind, t):
    """O desenho central no instante t (segundos), feito no dobro do tamanho para ficar liso."""
    size, S = 520, 2
    layer = Image.new("RGBA", (size * S, size * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    c, R, col = size * S / 2, 130 * S, ACCENT[kind]
    wide = 9 * S
    if kind == "connected":  # duas ondas que se abrem a partir do círculo
        for delay in (.75, 1.05):
            p = (t - delay) / 1.0
            if 0 < p < 1:
                r = R + 120 * S * _ease(p)
                d.ellipse((c - r, c - r, c + r, c + r), outline=col + (int(110 * (1 - p)),), width=3 * S)
    d.ellipse((c - R, c - R, c + R, c + R), outline=(255, 255, 255, 26), width=wide)
    ring = _ease(t / .9)
    if ring > 0:
        d.arc((c - R, c - R, c + R, c + R), -90, -90 + 360 * ring, fill=col + (255,), width=wide)
    p = _ease((t - .7) / .6)
    if p > 0:
        white, thick = (255, 255, 255, 255), 14 * S
        if kind == "connected":  # sinal de "certo"
            pts = [(c - 56 * S, c + 4 * S), (c - 16 * S, c + 44 * S), (c + 60 * S, c - 38 * S)]
            _stroke(d, _partial(pts, p), thick, white)
        else:  # símbolo de desligar
            r = 52 * S
            d.arc((c - r, c - r + 6 * S, c + r, c + r + 6 * S), -56, -56 + 292 * p, fill=white, width=thick)
            _stroke(d, [(c, c - 62 * S), (c, c - 62 * S + 58 * S * p + 1)], thick, white)
    return layer.reduce(S)


def _texts(title, subtitle, brand):
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)

    def centered(y, text, font, fill, width=int(W * .86)):
        line = visuals._wrap(d, text, font, width, 1)
        if line:
            d.text(((W - d.textlength(line[0], font=font)) / 2, y), line[0], font=font, fill=fill)

    centered(668, title, visuals._font(True, 82), (255, 255, 255, 255))
    centered(786, subtitle, visuals._font(False, 34), (185, 196, 220, 255))
    f = visuals._mono(28)
    icon_w = 0
    try:
        icon = Image.open(os.path.join(visuals.HERE, "assets", "icon_master.png")).convert("RGBA")
        icon = icon.resize((42, 42), Image.LANCZOS)
        icon_w = 58
    except Exception:
        icon = None
    x = int((W - d.textlength(brand, font=f) - icon_w) / 2)
    if icon:
        layer.alpha_composite(icon, (x, H - 112))
    d.text((x + icon_w, H - 106), brand, font=f, fill=(255, 255, 255, 170))
    return layer


def _compose(base, text, kind, t):
    frame = base.copy()
    symbol = _symbol(kind, t)
    frame.alpha_composite(symbol, ((W - symbol.width) // 2, 390 - symbol.height // 2))
    show = _ease((t - 1.0) / .8)
    if show > 0:
        box = text.getbbox()  # só a área escrita é misturada: bem mais rápido que a tela inteira
        faded = text.crop(box)
        faded.putalpha(faded.getchannel("A").point(lambda a: int(a * show)))
        frame.alpha_composite(faded, (box[0], box[1] + int(26 * (1 - show))))
    return frame.convert("RGB")


def still(kind, title, subtitle, brand, t=ANIM):
    """Um quadro da tela (o padrão é o último)."""
    return _compose(_background(kind), _texts(title, subtitle, brand), kind, t)


def build(ffmpeg, folder, kind, title, subtitle, brand):
    """Devolve (vídeo, imagem) da tela, criando se ainda não existirem."""
    key = hashlib.sha1(f"{VERSION}|{kind}|{title}|{subtitle}|{brand}".encode(), usedforsecurity=False).hexdigest()[:8]
    video = os.path.join(folder, f"{PREFIX}{kind}-{key}.mp4")
    image = os.path.join(folder, f"{PREFIX}{kind}-{key}.png")
    with _LOCK:
        if os.path.isfile(video) and os.path.isfile(image):
            return video, image
        os.makedirs(folder, exist_ok=True)
        base, text = _background(kind), _texts(title, subtitle, brand)
        _compose(base, text, kind, ANIM).save(image)
        tmp = video + ".part.mp4"
        cmd = [ffmpeg, "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
               "-r", str(FPS), "-i", "pipe:0", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
               "-vf", f"tpad=stop_mode=clone:stop_duration={HOLD[kind]}", "-c:v", "libx264", "-preset", "veryfast",
               "-crf", "21", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "64k",
               "-t", f"{SECONDS[kind]:.2f}", "-movflags", "+faststart", tmp]
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                creationflags=visuals.NOWIN)
        try:
            for n in range(int(ANIM * FPS) + 1):
                proc.stdin.write(_compose(base, text, kind, n / FPS).tobytes())
            proc.stdin.close()
            proc.wait(timeout=120)
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
        if proc.returncode != 0 or not os.path.isfile(tmp):
            raise RuntimeError("não consegui montar a tela da TV")
        os.replace(tmp, video)
    return video, image
