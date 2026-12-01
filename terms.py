# -*- coding: utf-8 -*-
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 André Habib - Livingplay (https://github.com/iamhab/livingplay)
"""Boas-vindas da primeira execução: um texto curto e amigável com o combinado de uso."""
import tkinter as tk
from tkinter import ttk

from app_info import APP_NAME, APP_VERSION
from i18n import T
from ui_widgets import Btn, ScrollBox, font, px
import winframe


class TermsGate(tk.Toplevel):
    """Termos da primeira execução. O aceite precisa ser expresso: só vale com a caixa marcada e o botão
    "Aceitar e continuar". Fechar a janela, Esc ou "Sair" contam como recusa (o programa fecha).
    Com read_only=True (Menu → boas-vindas) é só leitura e qualquer forma de fechar apenas fecha."""

    def __init__(self, app, read_only=False):
        p = app.pal
        super().__init__(app, bg=p["bg"])
        self.accepted = False
        self.read_only = read_only
        self.title(T("terms_title"))
        self.transient(app)
        self.resizable(False, False)
        W = px(600)
        fl = winframe.begin(self, app, APP_NAME, controls=("close",), close=self._close)
        tk.Label(self, text=T("terms_head"), bg=p["bg"], fg=p["text"], font=font(4, True),
                 wraplength=W - px(60), justify="left").pack(anchor="w", padx=px(30), pady=(px(22), px(8)))
        tk.Label(self, text=T("terms_body"), bg=p["bg"], fg=p["muted"], font=font(0),
                 wraplength=W - px(60), justify="left").pack(anchor="w", padx=px(30))
        tk.Label(self, text=T("terms_legal", v=APP_VERSION), bg=p["bg"], fg=p["text"], font=font(-1),
                 wraplength=W - px(60), justify="left").pack(anchor="w", padx=px(30), pady=(px(12), 0))
        nav = tk.Frame(self, bg=p["bg"])
        nav.pack(side="bottom", fill="x", padx=px(30), pady=px(18))
        if read_only:
            self.b_ok = Btn(nav, text=T("notice_close"), style="Accent.TButton", command=self._close)
            self.b_ok.pack(side="right")
        else:
            self.var_ck = tk.BooleanVar(value=False)
            row = tk.Frame(self, bg=p["bg"])
            row.pack(side="bottom", fill="x", padx=px(30), pady=(px(14), 0))
            ttk.Checkbutton(row, variable=self.var_ck, command=self._sync).pack(side="left", anchor="n")
            lb = tk.Label(row, text=T("terms_ck"), bg=p["bg"], fg=p["text"], font=font(0, True), cursor="hand2",
                          wraplength=W - px(100), justify="left", anchor="w")
            lb.pack(side="left", fill="x")
            lb.bind("<Button-1>", lambda e: (self.var_ck.set(not self.var_ck.get()), self._sync()))
            self.b_ok = Btn(nav, text=T("terms_ok"), style="Accent.TButton", command=self._accept)
            self.b_ok.pack(side="right")
            Btn(nav, text=T("terms_exit"), command=self._close).pack(side="right", padx=(0, px(8)))
            self._sync()
        self.protocol("WM_DELETE_WINDOW", self._close)
        self.bind("<Escape>", lambda e: self._close())
        self.bind("<Return>", lambda e: self._accept() if not read_only else self._close())
        winframe.show(self, app, fl, W)  # altura conforme o texto (nada cortado em nenhum idioma ou escala)
        try:
            self.update()
            self.grab_set()
        except Exception:
            pass

    def _sync(self):
        self.b_ok.config(state="normal" if self.var_ck.get() else "disabled")

    def _accept(self):
        if self.read_only or not self.var_ck.get():
            return  # sem a caixa marcada não há aceite
        self.accepted = True
        self.destroy()

    def _close(self):
        self.destroy()  # no modo de aceite, fechar = recusar


class NoticeDialog(tk.Toplevel):
    """Avisos e informações legais: só aparece quando a pessoa clica no botão discreto "Avisos" do rodapé."""

    def __init__(self, app):
        p = app.pal
        super().__init__(app, bg=p["bg"])
        self.title(T("notice_title"))
        self.transient(app)
        self.resizable(False, False)
        fl = winframe.begin(self, app, APP_NAME)
        W = px(600)
        pad = px(30)
        nav = tk.Frame(self, bg=p["bg"])
        nav.pack(side="bottom", fill="x", padx=pad, pady=px(16))
        Btn(nav, text=T("notice_close"), style="Accent.TButton", command=self.destroy).pack(side="right")
        tk.Label(self, text=T("notice_title"), bg=p["bg"], fg=p["text"], font=font(5, True), anchor="w",
                 justify="left").pack(anchor="w", padx=pad, pady=(px(24), 0))
        tk.Label(self, text=f"{APP_NAME} {APP_VERSION}  ·  MIT", bg=p["bg"], fg=p["accent"], font=font(-1, True),
                 anchor="w").pack(anchor="w", padx=pad, pady=(px(2), px(10)))
        tk.Frame(self, bg=p["border"], height=1).pack(fill="x", padx=pad)
        box = ScrollBox(self, p["bg"], height=px(200))  # texto longo: rola em vez de ser cortado
        box.pack(fill="both", expand=True, padx=(pad, px(10)), pady=(px(8), 0))
        body = box.inner
        for block in T("notice_body").split("\n\n"):
            head, _, text = block.partition("\n")
            tk.Label(body, text=head, bg=p["bg"], fg=p["text"], font=font(0, True), anchor="w",
                     justify="left").pack(anchor="w", pady=(px(10), px(1)))
            tk.Label(body, text=text, bg=p["bg"], fg=p["muted"], font=font(0), wraplength=W - 2 * pad - px(16),
                     justify="left", anchor="w").pack(anchor="w")
        self.bind("<Escape>", lambda e: self.destroy())
        self.update_idletasks()
        box.cv.configure(height=min(body.winfo_reqheight(), int(self.winfo_screenheight() * 0.58)))
        winframe.show(self, app, fl, W)
