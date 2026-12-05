# SPDX-License-Identifier: MIT
# Copyright (c) 2026 André Habib - Livingplay (https://github.com/iamhab/livingplay)
"""Dados sintéticos e sempre iguais para as medições (tudo em pasta temporária)."""
import json, os, random, time

SIZE = 2048  # arquivos pequenos: mede o custo do programa, não o do disco


def vid(i):
    return f"v{i:010d}"


def missing(i):
    return f"x{i:010d}"


def make_cache(d, n):
    """n vídeos, cada um com o seu .json, com datas espalhadas (o mais antigo é o 0)."""
    os.makedirs(d, exist_ok=True)
    base = time.time() - 30 * 86400
    for i in range(n):
        p = os.path.join(d, f"Video sintetico {i} [{vid(i)}].mp4")
        with open(p, "wb") as f:
            f.write(b"x" * SIZE)
        j = os.path.join(d, f"{vid(i)}.video.json")
        with open(j, "w", encoding="utf-8") as f:
            json.dump({"path": p, "title": f"Vídeo sintético {i}", "duration": 200, "height": 720,
                       "ctype": "video/mp4", "thumb": "", "artist": ""}, f, ensure_ascii=False)
        for x in (p, j):
            os.utime(x, (base + i, base + i))
    return d


def track(code, i):
    return {"id": code, "title": f"Faixa sintética número {i} (ao vivo)", "url": f"https://youtu.be/{code}", "dur": 200}


def make_queue(n, fraction):
    """Fila de n itens em que `fraction` deles já está no cache."""
    have = int(n * fraction)
    q = [track(vid(i), i) for i in range(have)] + [track(missing(i), i) for i in range(n - have)]
    random.Random(1).shuffle(q)
    return q


def big_cfg(session=2000, playlists=50, per_list=200):
    return {"session": {"tracks": make_queue(session, 0.5), "idx": 0, "pos": 30, "name": "sintética"},
            "playlists": {f"Lista {n}": make_queue(per_list, 0.5) for n in range(playlists)}}
