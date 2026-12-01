# -*- coding: utf-8 -*-
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 André Habib - Livingplay (https://github.com/iamhab/livingplay)
"""Tocar pelo aplicativo oficial do YouTube que já existe na TV (Chromecast / Google TV).

O computador não baixa nada: ele só pede à TV para abrir o vídeo, e a própria TV o transmite. Assim um bloqueio
de downloads não impede de assistir. Usa o controlador YouTube do PyChromecast (biblioteca casttube), que fala com
um serviço não documentado do YouTube e pode deixar de funcionar se o YouTube mudar."""
import time

APP_ID = "233637DE"
ACTIVE = ("PLAYING", "BUFFERING", "PAUSED")


def available(device):
    """Só aparelhos de TV de verdade (o modo Computador não tem o aplicativo do YouTube)."""
    return bool(device) and not getattr(device, "is_pc", False) and hasattr(device, "register_handler")


def skip_ad(cast):
    """Aperta o "Pular anúncio" pela rede. A TV só aceita depois dos segundos obrigatórios; antes disso, ou sem
    anúncio, o pedido é ignorado. Não bloqueia anúncios, e os que não podem ser pulados passam inteiros."""
    if getattr(cast, "app_id", None) != APP_ID:
        return False
    mc = cast.media_controller
    session = getattr(mc.status, "media_session_id", None)
    if session is None:
        return False
    mc.send_message({"type": "SKIP_AD", "mediaSessionId": session}, inc_session_id=True)
    return True


def _controller(cast):
    ctl = getattr(cast, "_lp_youtube", None)
    if ctl is None:
        from pychromecast.controllers.youtube import YouTubeController
        ctl = cast._lp_youtube = YouTubeController()
        cast.register_handler(ctl)
    return ctl


def play(cast, video_id, list_id="", start=0, timeout=40):
    """Manda a TV tocar o vídeo (ou a playlist). Só volta quando a TV começou; levanta RuntimeError se não começar."""
    ctl = _controller(cast)
    ctl._session = ctl._screen_id = None  # o aplicativo da TV pode ter sido fechado: sempre pede um código novo
    ctl.start_session_if_none()
    if not ctl._screen_id:
        raise RuntimeError("o aplicativo do YouTube na TV não respondeu")
    # o controlador do PyChromecast não repassa o ponto de início; a sessão do casttube aceita
    ctl._session.play_video(video_id or "", list_id or "", str(max(0, int(start))))
    mc = cast.media_controller
    end = time.time() + timeout
    while time.time() < end:
        st = mc.status
        if st and st.player_state in ACTIVE and (not video_id or st.content_id == video_id):
            return
        try:
            mc.update_status()
            skip_ad(cast)  # anúncio antes do vídeo
        except Exception:
            pass
        time.sleep(1)
    st = mc.status
    # um anúncio antes do vídeo aparece com outro código: se a TV está no YouTube e tocando, está tudo certo
    if getattr(cast, "app_id", None) == APP_ID and st and st.player_state in ACTIVE:
        return
    raise RuntimeError("a TV não começou o vídeo no YouTube")


class Follow:
    """Acompanha o vídeo que a TV está tocando para saber quando a fila deve avançar.

    update(status) devolve "finished" (acabou: tocar o próximo), "left" (a pessoa escolheu outra coisa pelo
    controle da TV: o programa não interfere) ou None."""

    AWAY_LIMIT = 90.0  # tempo em outro vídeo (sem o nosso ter acabado) antes de desistir; cobre os anúncios

    def __init__(self, video_id, duration=0, playlist=False, clock=time.time):
        self.video_id, self.expected, self.playlist, self.clock = video_id, float(duration or 0), playlist, clock
        self.seen = self.near_end = False
        self.away_since = None

    def update(self, status):
        if status is None or self.playlist:  # playlist entregue à TV: ela mesma passa de um vídeo ao outro
            return None
        state = status.player_state
        if status.content_id == self.video_id:
            self.away_since = None
            dur = float(status.duration or 0)
            # com a duração conhecida, a de um anúncio (bem menor) não conta como o fim do vídeo
            real = dur > 0 and (not self.expected or dur >= self.expected - 5)
            if state in ACTIVE:
                self.seen = True
                if real:
                    pos = float(status.adjusted_current_time or 0)
                    self.near_end = pos >= dur - 4
                    if state == "PLAYING" and pos >= dur - 0.7:
                        return "finished"
            elif state == "IDLE" and self.seen and (self.near_end or status.idle_reason == "FINISHED"):
                return "finished"
            return None
        if not self.seen:
            return None
        if self.near_end:  # o nosso acabou e a TV já foi para outro (reprodução automática)
            return "finished"
        if self.away_since is None:
            self.away_since = self.clock()
        elif self.clock() - self.away_since > self.AWAY_LIMIT:
            return "left"
        return None
