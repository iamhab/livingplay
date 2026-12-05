# SPDX-License-Identifier: MIT
# Copyright (c) 2026 André Habib - Livingplay (https://github.com/iamhab/livingplay)
"""Cópia CONGELADA das funções de cache do 3.5.1 (commit b8a8689), usada só pelo teste diferencial (dif27).
Não edite: serve de referência do comportamento original."""
import json, os, re, time, traceback


def bind(cp):
    """Liga os nomes que as funções usam aos do programa atual."""
    for n in ("CFGS", "HOME", "LEGACY_DIRS", "JSON_RE", "VIS_RE", "LOCAL_RE", "YT_RE", "NAMED_RE", "AUDIO_EXT",
              "VIDEO_EXT", "unsafe_dir", "display_title", "ctype_for", "log"):
        globals()[n] = getattr(cp, n)


def _cache_dirs():
    main = os.path.normcase(os.path.abspath(CFGS["cache"]))
    ds = [CFGS["cache"]]
    for n in LEGACY_DIRS:
        d = os.path.join(HOME, n)
        if os.path.isdir(d) and os.path.normcase(os.path.abspath(d)) != main:
            ds.append(d)
    return ds


_LS = {}


def cache_inventory():
    """Lista SÓ o que este programa criou na pasta de vídeos (nunca toca em outros arquivos).
    Devolve {"videos": [...], "temp": [...]}, cada item = (caminho, tamanho, data)."""
    inv = {"videos": [], "temp": []}
    d = CFGS["cache"]
    if not os.path.isdir(d) or unsafe_dir(d):
        return inv
    real = os.path.realpath(d)
    seen = set()

    def add(kind, name):
        p = os.path.join(d, name)
        if p in seen or os.path.islink(p) or not os.path.isfile(p) or os.path.dirname(os.path.realpath(p)) != real:
            return
        seen.add(p)
        st = os.stat(p)
        inv[kind].append((p, st.st_size, st.st_mtime))
    try:
        names = os.listdir(d)
    except OSError:
        return inv
    for n in names:
        m = JSON_RE.match(n)
        if not m:
            continue
        try:
            with open(os.path.join(d, n), encoding="utf-8") as f:
                data = json.load(f)
            media = os.path.basename(data["path"])
            if not (isinstance(data.get("ctype"), str) and media and not media.startswith(".")):
                continue  # não é um arquivo de controle deste programa: não mexe
        except Exception:
            continue
        if not data.get("local") and media in names:
            add("videos", media)
            add("videos", n)
        else:
            add("temp", n)  # arquivo de controle sem o vídeo: é só sobra
    vd = os.path.join(d, "visuals")
    if os.path.isdir(vd) and not os.path.islink(vd):
        rv = os.path.realpath(vd)
        try:
            vnames = os.listdir(vd)
        except OSError:
            vnames = []
        for n in vnames:
            m = VIS_RE.match(n)
            p = os.path.join(vd, n)
            if m and not os.path.islink(p) and os.path.isfile(p) and os.path.dirname(os.path.realpath(p)) == rv:
                st = os.stat(p)
                inv["temp" if m.group(1) else "videos"].append((p, st.st_size, st.st_mtime))
    for n in names:
        if n in ("",) or os.path.join(d, n) in seen:
            continue
        if LOCAL_RE.match(n) or ((YT_RE.match(n) or NAMED_RE.match(n))
                                 and (n.endswith((".part", ".ytdl")) or re.search(r"\.f\d+\.", n))):
            add("temp", n)
    return inv


def delete_files(items, keep=()):
    """Apaga só o que veio do inventário. Devolve (apagados, bytes, mantidos_em_uso, erros)."""
    n = size = kept = 0
    errs = []
    keepn = {os.path.normcase(os.path.abspath(k)) for k in keep if k}
    for p, sz, _ in items:
        if os.path.normcase(os.path.abspath(p)) in keepn:
            kept += 1
            continue
        try:
            os.remove(p)
            n += 1
            size += sz
        except FileNotFoundError:
            pass
        except OSError as e:
            errs.append(str(e))
    return n, size, kept, errs


def prune(keep=()):
    """Mantém a pasta de vídeos dentro do limite escolhido: apaga os vídeos MAIS ANTIGOS criados por este programa."""
    limit = float(CFGS["max_gb"]) * 1024 ** 3
    if limit <= 0:
        return
    try:
        inv = cache_inventory()
        delete_files([x for x in inv["temp"] if time.time() - x[2] > 86400])  # sobras com mais de 1 dia
        vids = sorted([x for x in inv["videos"] if not x[0].endswith(".json")], key=lambda x: x[2])
        total = sum(x[1] for x in vids)
        keepn = {os.path.normcase(os.path.abspath(k)) for k in keep if k}
        removed = False
        for p, sz, _ in vids:
            if total <= limit:
                break
            if os.path.normcase(os.path.abspath(p)) not in keepn:
                total -= sz
                delete_files([(p, sz, 0)])
                removed = True
        if removed:  # o arquivo de controle de um vídeo apagado não serve para mais nada
            delete_files([x for x in cache_inventory()["temp"] if JSON_RE.match(os.path.basename(x[0]))])
    except Exception:
        log(traceback.format_exc())


def _load_json(d, name):
    try:
        with open(os.path.join(d, name), encoding="utf-8") as f:
            j = json.load(f)
        if isinstance(j, dict) and os.path.isfile(j["path"]):
            os.utime(j["path"])
            return j
    except Exception:
        pass
    return None


def _names(d):
    """Lista da pasta, relida só quando a pasta muda (procurar vídeo por vídeo numa fila grande fica rápido)."""
    st = os.stat(d)
    k = os.path.normcase(os.path.abspath(d))
    hit = _LS.get(k)
    if hit and hit[0] == st.st_mtime_ns and time.time() - hit[2] < 30:
        return hit[1]
    names = sorted(os.listdir(d))
    _LS[k] = (st.st_mtime_ns, names, time.time())
    return names


def _cached(vid, mode):
    """Acha um item JÁ BAIXADO, sem pedir nada ao site: mesmo modo, outra qualidade de vídeo, arquivo solto
    (sem o .json) ou a pasta da versão antiga. Para vídeo aceita qualquer qualidade que já esteja na pasta."""
    if not vid:
        return None
    audio = mode == "audio"
    for d in _cache_dirs():
        try:
            names = _names(d)
        except OSError:
            continue
        order = [f"{vid}.{mode}.json"] + [n for n in names if not audio and n != f"{vid}.{mode}.json"
                                          and n.startswith(vid + ".video") and n.endswith(".json")]
        for n in order:
            j = _load_json(d, n)
            if j:
                return j
        exts = AUDIO_EXT if audio else VIDEO_EXT
        found = []
        for n in names:
            m = re.fullmatch(r"(?:.* \[" + re.escape(vid) + r"\]|" + re.escape(vid) + r")\.(\w+)", n)
            p = os.path.join(d, n)
            if m and ("." + m.group(1).lower()) in exts and os.path.isfile(p) and os.path.getsize(p) > 1024:
                found.append((exts.index("." + m.group(1).lower()), p))
        if found:
            p = sorted(found)[0][1]
            info = {"path": p, "title": display_title(p),
                    "duration": None, "height": None, "ctype": ctype_for(p, audio),
                    "thumb": f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg", "artist": ""}
            if os.path.normcase(os.path.abspath(d)) == os.path.normcase(os.path.abspath(CFGS["cache"])):
                try:  # registra, para a contagem e a limpeza da pasta enxergarem este vídeo
                    with open(os.path.join(d, f"{vid}.{mode}.json"), "w", encoding="utf-8") as f:
                        json.dump(info, f, ensure_ascii=False)
                except OSError:
                    pass
            os.utime(p)
            return info
    return None
