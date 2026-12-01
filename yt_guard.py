# -*- coding: utf-8 -*-
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 André Habib - Livingplay (https://github.com/iamhab/livingplay)
"""Proteção contra bloqueios: reconhece o tipo de erro do site e controla o ritmo dos pedidos.

O que evita bloqueio é pedir pouco e parar assim que o site reclama. Aqui nada disfarça o programa nem troca o
endereço IP: quando o site recusa, os downloads param por um tempo (cada vez maior se o bloqueio se repetir) e a
pausa continua valendo mesmo depois de fechar e abrir o programa."""
import json
import os
import re
import threading
import time
import urllib.parse

_PATTERNS = (  # a ordem importa: o primeiro que combinar vale
    ("age", r"confirm your age|age.restricted|inappropriate for some users"),
    ("block", r"confirm you.{0,3}re not a bot|not a bot|http error 429|too many requests|rate.?limit"
              r"|content isn.?t available, try again later|unusual traffic"),
    ("drm", r"\bdrm\b"),
    ("live", r"lp_live|live event will begin|premieres in"),
    ("unavailable", r"private video|video is private|has been removed|video unavailable|video is unavailable"
                    r"|no longer available|account .{0,40}terminated|members.only|join this channel"
                    r"|not (made this video )?available in your country|requires payment|does not exist"),
    ("refused", r"http error 403|403: forbidden|requested format is not available|only images are available"),
    ("network", r"getaddrinfo|name resolution|timed out|connection (reset|refused|aborted)|network is unreachable"
                r"|failed to establish|remote end closed|winerror 100\d\d|errno 1100\d"),
)


def classify(error):
    """'block', 'age', 'drm', 'live', 'unavailable', 'refused', 'network' ou 'other'."""
    text = str(error).lower()
    for kind, pattern in _PATTERNS:
        if re.search(pattern, text):
            return kind
    return "other"


YT_HOSTS = ("youtube.com", "youtu.be", "youtube-nocookie.com")


def is_youtube(url):
    try:
        host = (urllib.parse.urlparse(url or "").hostname or "").lower()
    except ValueError:
        return False
    return any(host == h or host.endswith("." + h) for h in YT_HOSTS)


def list_id(url):
    """Código da playlist ('list=...') de um link do YouTube, ou ''."""
    if not is_youtube(url):
        return ""
    got = urllib.parse.parse_qs(urllib.parse.urlparse(url).query).get("list", [""])[0]
    return got if re.fullmatch(r"[\w-]{2,80}", got) else ""


class Pause:
    """Pausa dos downloads depois de um bloqueio, e limite de downloads adiantados por hora."""

    STEPS = (15 * 60, 45 * 60, 2 * 3600, 6 * 3600)  # cada bloqueio seguido espera mais
    FORGET = 12 * 3600  # depois desse tempo sem bloqueio, volta à espera mais curta
    BACKGROUND_PER_HOUR = 30

    def __init__(self, path):
        self.path = path
        self.lock = threading.RLock()
        self.until, self.level, self.last, self.refused = 0.0, 0, 0.0, 0
        self.background = []
        try:
            with open(path, encoding="utf-8") as f:
                d = json.load(f)
            now = time.time()
            # um arquivo estragado nunca pode travar os downloads por mais que a maior espera
            self.until = min(float(d.get("until", 0)), now + self.STEPS[-1])
            self.level = max(0, min(int(d.get("level", 0)), len(self.STEPS)))
            self.last = float(d.get("last", 0))
            self.background = [float(t) for t in d.get("background", []) if now - float(t) < 3600]
        except Exception:
            pass

    def _save(self):
        try:
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump({"until": self.until, "level": self.level, "last": self.last,
                           "background": self.background}, f)
            os.replace(tmp, self.path)
        except OSError:
            pass

    def paused(self):
        return time.time() < self.until

    def blocked(self):
        """O site bloqueou. Devolve True se uma pausa NOVA começou (para avisar só uma vez)."""
        with self.lock:
            now = time.time()
            if now < self.until:
                return False
            if now - self.last > self.FORGET:
                self.level = 0
            self.until = now + self.STEPS[min(self.level, len(self.STEPS) - 1)]
            self.level = min(self.level + 1, len(self.STEPS))
            self.last, self.refused = now, 0
            self._save()
            return True

    def refusal(self):
        """Recusa de um item (erro 403 e parecidos). Duas seguidas viram pausa. Devolve True se a pausa começou."""
        with self.lock:
            self.refused += 1
            return self.blocked() if self.refused >= 2 else False

    def success(self):
        with self.lock:
            if self.refused or self.level:
                self.refused, self.level = 0, 0
                self._save()

    def allow_background(self):
        with self.lock:
            now = time.time()
            self.background = [t for t in self.background if now - t < 3600]
            return len(self.background) < self.BACKGROUND_PER_HOUR

    def count_background(self):
        with self.lock:
            self.background.append(time.time())
            self._save()
