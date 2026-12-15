# -*- coding: utf-8 -*-
# ui.py - Interfaces e janelas do ATLAS

import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog
import os
import copy
import json
import threading
from datetime import datetime
from queue import Empty, Queue

from core import (
    salvar_config, obter_pastas_sessao, atualizar_pastas_sessao
)
from navisworks import SessaoNavisworks
from revit import ACOES_CLOVEN, ESCOPO_ATUALIZACAO


class JanelaProcessoNavis(tk.Toplevel):
    FUNDO = "#121722"
    SUPERFICIE = "#1C2534"
    CAMPO = "#141B28"
    BORDA = "#344258"
    TEXTO = "#F1F5FC"
    TEXTO_SECUNDARIO = "#B4C1D5"
    ACENTO = "#ABC7FF"

    def __init__(self, parent, config, nome_sessao):
        super().__init__(parent)
        self.title("Processo Navis")
        self.transient(parent)
        self.configure(bg=self.FUNDO)
        self.config_atlas = config
        self.sessao = config['sessoes'][nome_sessao]
        self.areas_habilitadas = None
        self._configurar_estilos()

        conteudo = tk.Frame(self, bg=self.FUNDO, padx=24, pady=22)
        conteudo.pack(fill="both", expand=True)
        self._criar_cabecalho(conteudo, nome_sessao)
        self._criar_seletor_nwf(conteudo)

        linha_areas = tk.Frame(conteudo, bg=self.FUNDO)
        linha_areas.pack(fill="x", pady=(18, 10))
        ttk.Label(linha_areas, text="Mapeamento por área", style="Navis.Section.TLabel").pack(side="left")
        self.label_quantidade = ttk.Label(linha_areas, style="Navis.Muted.TLabel")
        self.label_quantidade.pack(side="left", padx=(12, 0))
        ttk.Button(
            linha_areas, text="Áreas", style="Navis.TButton", command=self._informar_areas
        ).pack(side="right")
        ttk.Button(
            linha_areas, text="Carregar NWF de áreas", style="Navis.TButton", command=self._selecionar_nwfs
        ).pack(side="right", padx=(0, 8))

        self._criar_navegacao_areas(conteudo)
        self.estado_vazio = ttk.Label(
            conteudo, text="Defina a quantidade de áreas para começar o mapeamento.",
            style="Navis.CardMuted.TLabel", padding=(16, 18)
        )
        self._mostrar_quantidade()
        self._montar_areas()

        largura = self.winfo_screenwidth()
        altura = self.winfo_screenheight()
        self.geometry(f"{min(1080, largura - 40)}x{min(720, altura - 80)}")
        self.minsize(min(900, largura - 40), min(540, altura - 80))
        self.bind("<Escape>", lambda evento: self.destroy())
        self.grab_set()

    def _configurar_estilos(self):
        estilo = ttk.Style(self)
        fonte = ("Segoe UI", 10)
        estilo.configure("Navis.Section.TLabel", background=self.FUNDO, foreground=self.TEXTO,
                         font=("Segoe UI", 13, "bold"))
        estilo.configure("Navis.Muted.TLabel", background=self.FUNDO, foreground=self.TEXTO_SECUNDARIO, font=fonte)
        estilo.configure("Navis.Card.TLabel", background=self.SUPERFICIE, foreground=self.TEXTO,
                         font=("Segoe UI", 11, "bold"))
        estilo.configure("Navis.CardMuted.TLabel", background=self.SUPERFICIE, foreground=self.TEXTO_SECUNDARIO,
                         font=fonte)

        estilo.configure("Navis.TButton", background="#28364C", foreground=self.TEXTO, bordercolor=self.BORDA,
                         lightcolor="#28364C", darkcolor="#28364C", focuscolor=self.ACENTO,
                         padding=(12, 7), font=("Segoe UI", 9, "bold"))
        estilo.map("Navis.TButton", background=[("pressed", "#354969"), ("active", "#334560")],
                   foreground=[("disabled", "#8495AD"), ("!disabled", self.TEXTO)],
                   bordercolor=[("focus", self.ACENTO), ("!focus", self.BORDA)])
        estilo.configure("Navis.Primary.TButton", background="#3466D4", foreground="#FFFFFF",
                         bordercolor="#5380E2", lightcolor="#3466D4", darkcolor="#3466D4",
                         padding=(16, 10), font=("Segoe UI", 10, "bold"))
        estilo.map("Navis.Primary.TButton",
                   background=[("disabled", "#314368"), ("pressed", "#2956B8"), ("active", "#4072DE")],
                   foreground=[("disabled", "#C0CDE5"), ("!disabled", "#FFFFFF")],
                   bordercolor=[("focus", "#D1E0FF"), ("!focus", "#5380E2")])

        estilo.configure("Navis.TEntry", fieldbackground=self.CAMPO, foreground=self.TEXTO,
                         bordercolor=self.BORDA, lightcolor=self.CAMPO, darkcolor=self.CAMPO, padding=(10, 7))
        estilo.map("Navis.TEntry", fieldbackground=[("readonly", self.CAMPO)],
                   foreground=[("readonly", self.TEXTO)], bordercolor=[("focus", self.ACENTO)])
        for eixo in ("Vertical", "Horizontal"):
            nome = f"Navis.{eixo}.TScrollbar"
            estilo.configure(nome, background="#40516C", troughcolor=self.CAMPO, bordercolor=self.CAMPO,
                             lightcolor=self.CAMPO, darkcolor=self.CAMPO, arrowcolor=self.TEXTO_SECUNDARIO)
            estilo.map(nome, background=[("active", "#60799C")])

    def _criar_cabecalho(self, parent, nome_sessao):
        cabecalho = tk.Frame(parent, bg="#192235", highlightbackground=self.BORDA, highlightthickness=1)
        cabecalho.pack(fill="x", pady=(0, 14))
        tk.Frame(cabecalho, bg="#5083EE", height=3).pack(fill="x")
        conteudo = tk.Frame(cabecalho, bg="#192235", padx=18, pady=14)
        conteudo.pack(fill="x")

        acoes = tk.Frame(conteudo, bg="#192235")
        acoes.pack(side="right", padx=(16, 0))
        self.botao_abrir_navis = ttk.Button(
            acoes, text="Abrir no Navisworks 2024", style="Navis.Primary.TButton", command=self._abrir_nwfs_habilitados
        )
        self.botao_abrir_navis.pack(anchor="e")
        self.label_modelo_abertura = tk.Label(
            acoes, bg="#192235", fg=self.TEXTO_SECUNDARIO, font=("Segoe UI", 9), wraplength=235, justify="right"
        )
        self.label_modelo_abertura.pack(anchor="e", pady=(5, 0))

        tk.Label(conteudo, text="Processo Navis", bg="#192235", fg=self.TEXTO,
                 font=("Segoe UI", 21, "bold")).pack(anchor="w")
        tk.Label(conteudo, text=nome_sessao, bg="#192235", fg=self.TEXTO_SECUNDARIO, font=("Segoe UI", 10),
                 wraplength=350, justify="left").pack(anchor="w", pady=(2, 0))

    def _nwfs_mapeados(self):
        caminhos = self.sessao.get('nwf_por_area', {})
        areas = map(str, range(1, self.sessao.get('quantidade_areas', 0) + 1))
        return [(area, caminhos[area]) for area in areas if caminhos.get(area)]

    def _area_habilitada(self, area):
        return self.areas_habilitadas is None or area in self.areas_habilitadas

    def _mostrar_modelo_abertura(self):
        mapeados = self._nwfs_mapeados()
        habilitados = [area for area, _ in mapeados if self._area_habilitada(area)]
        if habilitados:
            texto = self._nome_area(habilitados[0])
            if len(habilitados) > 1:
                texto += f" · {len(habilitados)} NWF selecionados"
        else:
            texto = "Nenhum NWF selecionado" if mapeados else "Mapeie um NWF de área"
        self.label_modelo_abertura.configure(text=texto)

    def _selecionar_nwfs(self):
        titulo = "Carregar NWF de áreas"
        mapeados = self._nwfs_mapeados()
        if not mapeados:
            messagebox.showinfo(titulo, "Mapeie o NWF de pelo menos uma área.", parent=self)
            return

        janela = tk.Toplevel(self, bg=self.FUNDO)
        janela.title(titulo)
        janela.transient(self)
        quadro = tk.Frame(janela, bg=self.FUNDO, padx=14, pady=14)
        quadro.pack(fill="both", expand=True)
        quadro.columnconfigure(0, weight=1)
        quadro.rowconfigure(1, weight=1)
        ttk.Label(quadro, text="Clique para marcar ou desmarcar os NWFs da sequência.",
                  style="Navis.Muted.TLabel").grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 8))

        lista = tk.Listbox(
            quadro, width=58, height=min(14, len(mapeados)), selectmode=tk.MULTIPLE, exportselection=False,
            bg=self.CAMPO, fg=self.TEXTO, selectbackground="#2B4672", selectforeground="#FFFFFF",
            relief="flat", font=("Segoe UI", 10)
        )
        lista.grid(row=1, column=0, sticky="nsew")
        vertical = ttk.Scrollbar(quadro, orient="vertical", command=lista.yview, style="Navis.Vertical.TScrollbar")
        vertical.grid(row=1, column=1, sticky="ns")
        horizontal = ttk.Scrollbar(quadro, orient="horizontal", command=lista.xview, style="Navis.Horizontal.TScrollbar")
        horizontal.grid(row=2, column=0, sticky="ew")
        lista.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
        for indice, (area, caminho) in enumerate(mapeados):
            lista.insert(tk.END, f"{self._nome_area(area)} · {os.path.basename(caminho)}")
            if self._area_habilitada(area):
                lista.selection_set(indice)

        def fechar(evento=None):
            janela.destroy()
            self.grab_set()

        def aplicar():
            self.areas_habilitadas = {mapeados[indice][0] for indice in lista.curselection()}
            self._mostrar_modelo_abertura()
            fechar()

        acoes = tk.Frame(quadro, bg=self.FUNDO)
        acoes.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(10, 0))
        ttk.Button(acoes, text="Aplicar", style="Navis.Primary.TButton", command=aplicar).pack(side="right")
        ttk.Button(acoes, text="Cancelar", style="Navis.TButton", command=fechar).pack(side="right", padx=(0, 8))
        janela.protocol("WM_DELETE_WINDOW", fechar)
        janela.bind("<Escape>", fechar)
        janela.grab_set()
        lista.focus_set()

    def _abrir_nwfs_habilitados(self):
        pastas_por_area = self.sessao.get('pastas_navis_por_area', {})
        mapeamentos = [
            (self._nome_area(area), caminho, tuple(pastas_por_area.get(area, ())))
            for area, caminho in self._nwfs_mapeados() if self._area_habilitada(area)
        ]
        restantes = iter(mapeamentos)
        primeiro = next(restantes, None)
        if primeiro is None:
            messagebox.showinfo("Abrir no Navisworks 2024", "Selecione pelo menos um NWF de área.", parent=self)
            return
        self._abrir_area_navis(primeiro, restantes, SessaoNavisworks())

    def _abrir_area_navis(self, mapeamento, restantes, sessao_navis):
        nome_area, caminho, pastas_area = mapeamento
        if self.winfo_exists():
            self.botao_abrir_navis.configure(state="disabled", text="Abrindo modelo…")
        atlas = self.master
        fila = Queue()

        def abrir():
            try:
                faltantes = sessao_navis.abrir_nwf(caminho, pastas_area)
            except (OSError, RuntimeError, ValueError) as erro:
                fila.put((None, str(erro)))
            else:
                fila.put((faltantes, None))

        def finalizar():
            self._encerrar_verificacao_navis(sessao_navis)

        def acompanhar():
            try:
                faltantes, erro = fila.get_nowait()
            except Empty:
                atlas.after(150, acompanhar)
                return
            pai = atlas.grab_current() or atlas
            if erro is not None:
                finalizar()
                messagebox.showerror(f"Abrir no Navisworks 2024 · {nome_area}", erro, parent=pai)
                return
            atlas.event_generate("<<oi>>", when="tail")
            proxima = next(restantes, None)

            def confirmar():
                if proxima is None:
                    finalizar()
                else:
                    self._abrir_area_navis(proxima, restantes, sessao_navis)

            self._mostrar_nwcs_faltantes(pai, nome_area, faltantes, confirmar, finalizar, sessao_navis, caminho)

        threading.Thread(target=abrir, daemon=True).start()
        atlas.after(150, acompanhar)

    def _encerrar_verificacao_navis(self, sessao_navis):
        threading.Thread(target=sessao_navis.fechar, daemon=True).start()
        if self.winfo_exists():
            self.botao_abrir_navis.configure(state="normal", text="Abrir no Navisworks 2024")

    def _mostrar_nwcs_faltantes(self, pai, nome_area, nomes, confirmar, finalizar, sessao_navis, caminho_modelo):
        janela = tk.Toplevel(pai, bg=self.FUNDO)
        janela.title(f"NWC faltantes · {nome_area}")
        janela.transient(pai)

        quadro = tk.Frame(janela, bg=self.FUNDO)
        quadro.pack(fill="both", expand=True, padx=12, pady=12)
        quadro.columnconfigure(0, weight=1)
        quadro.rowconfigure(0, weight=1)
        if nomes:
            lista = tk.Listbox(
                quadro, width=max(36, min(90, max(map(len, nomes)))), height=min(16, len(nomes)),
                bg=self.CAMPO, fg=self.TEXTO, font=("Segoe UI", 10), selectbackground="#2B4672",
                selectforeground="#FFFFFF", relief="flat", borderwidth=0, highlightthickness=0,
            )
            lista.grid(row=0, column=0, sticky="nsew")
            vertical = ttk.Scrollbar(quadro, orient="vertical", command=lista.yview, style="Navis.Vertical.TScrollbar")
            vertical.grid(row=0, column=1, sticky="ns")
            horizontal = ttk.Scrollbar(quadro, orient="horizontal", command=lista.xview, style="Navis.Horizontal.TScrollbar")
            horizontal.grid(row=1, column=0, sticky="ew")
            lista.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
            lista.insert(tk.END, *nomes)
        else:
            ttk.Label(quadro, text="Nenhum NWC faltante.", style="Navis.Muted.TLabel").grid(row=0, column=0, sticky="w")

        grab_anterior = pai.grab_current()
        publicando = False

        def fechar(evento=None):
            janela.destroy()
            if grab_anterior is not None and grab_anterior.winfo_exists():
                grab_anterior.grab_set()

        def aceitar(evento=None):
            if not publicando:
                fechar()
                confirmar()
            return "break"

        def cancelar(evento=None):
            if not publicando:
                fechar()
                finalizar()

        def gerar_nwd(evento=None):
            nonlocal publicando
            if publicando:
                return "break"

            inicial = os.path.splitext(os.path.basename(caminho_modelo))[0] + '.nwd'
            destino = filedialog.asksaveasfilename(
                parent=janela, title="Salvar NWD", initialdir=os.path.dirname(caminho_modelo),
                initialfile=inicial, defaultextension=".nwd", filetypes=[("Navisworks NWD", "*.nwd")],
                confirmoverwrite=True,
            )
            if not destino:
                return "break"
            if os.path.splitext(destino)[1].lower() != '.nwd':
                messagebox.showwarning("Gerar NWD", "Escolha um destino com extensão .nwd.", parent=janela)
                return "break"

            publicando = True
            botao_nwd.configure(state="disabled", text="Salvando NWF e publicando NWD…")
            botao_ok.configure(state="disabled")
            fila = Queue()

            def publicar():
                nwf_salvo = None
                try:
                    nwf_salvo = sessao_navis.salvar_nwf(caminho_modelo)
                    sessao_navis.publicar_nwd(nwf_salvo, destino)
                except (OSError, RuntimeError, ValueError) as erro:
                    fila.put((nwf_salvo, str(erro)))
                else:
                    fila.put((nwf_salvo, None))

            def acompanhar():
                nonlocal publicando
                try:
                    nwf_salvo, erro = fila.get_nowait()
                except Empty:
                    janela.after(150, acompanhar)
                    return
                publicando = False
                botao_nwd.configure(state="normal", text="Gerar NWD")
                botao_ok.configure(state="normal")
                if erro is None:
                    messagebox.showinfo("Gerar NWD", f"NWF salvo em\n{nwf_salvo}\n\nNWD salvo em\n{destino}", parent=janela)
                elif nwf_salvo:
                    messagebox.showerror("Gerar NWD", f"NWF salvo em\n{nwf_salvo}\n\nFalha ao publicar o NWD.\n{erro}", parent=janela)
                else:
                    messagebox.showerror("Gerar NWD", f"Falha ao salvar o NWF.\n{erro}", parent=janela)

            threading.Thread(target=publicar, daemon=True).start()
            janela.after(150, acompanhar)
            return "break"

        acoes = tk.Frame(quadro, bg=self.FUNDO)
        acoes.grid(row=2, column=0, columnspan=2, sticky="e", pady=(10, 0))
        botao_ok = ttk.Button(acoes, text="OK", style="Navis.TButton", command=aceitar)
        botao_ok.pack(side="right")
        botao_nwd = ttk.Button(acoes, text="Gerar NWD", style="Navis.TButton", command=gerar_nwd)
        botao_nwd.pack(side="right", padx=(0, 8))
        janela.protocol("WM_DELETE_WINDOW", cancelar)
        janela.bind("<Escape>", cancelar)
        botao_ok.bind("<Return>", aceitar)
        botao_nwd.bind("<Return>", gerar_nwd)
        janela.grab_set()
        botao_ok.focus_set()

    def _mostrar_quantidade(self):
        quantidade = self.sessao.get('quantidade_areas', 0)
        self.label_quantidade.configure(text=f"{quantidade} configuradas")
        self._mostrar_modelo_abertura()

    def _informar_areas(self):
        quantidade = simpledialog.askinteger(
            "Áreas", "Quantas áreas esta sessão possui?", parent=self,
            initialvalue=self.sessao.get('quantidade_areas'), minvalue=0
        )
        self.grab_set()
        if quantidade is None or quantidade == self.sessao.get('quantidade_areas'):
            return

        self.sessao['quantidade_areas'] = quantidade
        salvar_config(self.config_atlas)
        self._mostrar_quantidade()
        self._montar_areas()

    def _criar_navegacao_areas(self, parent):
        self.painel_areas = tk.Frame(parent, bg=self.FUNDO)
        lateral = tk.Frame(self.painel_areas, bg=self.SUPERFICIE, highlightbackground=self.BORDA,
                           highlightthickness=1)
        lateral.pack(side="left", fill="y", padx=(0, 12))
        lateral.columnconfigure(0, weight=1)
        lateral.rowconfigure(0, weight=1)
        self.lista_areas = tk.Listbox(
            lateral, width=30, height=8, selectmode=tk.BROWSE, exportselection=False, relief="flat",
            borderwidth=0, highlightthickness=1, highlightbackground=self.SUPERFICIE, highlightcolor=self.ACENTO,
            bg=self.SUPERFICIE, fg=self.TEXTO, selectbackground="#2B4672", selectforeground="#FFFFFF",
            font=("Segoe UI", 10)
        )
        self.lista_areas.grid(row=0, column=0, sticky="nsew", padx=6, pady=6)
        vertical = ttk.Scrollbar(lateral, command=self.lista_areas.yview, style="Navis.Vertical.TScrollbar")
        vertical.grid(row=0, column=1, sticky="ns")
        horizontal = ttk.Scrollbar(lateral, orient="horizontal", command=self.lista_areas.xview,
                                   style="Navis.Horizontal.TScrollbar")
        horizontal.grid(row=1, column=0, sticky="ew")
        self.lista_areas.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
        self.lista_areas.bind("<<ListboxSelect>>", self._mostrar_area_selecionada)

        self.conteudo_area = tk.Frame(self.painel_areas, bg=self.SUPERFICIE, highlightbackground=self.BORDA,
                                     highlightthickness=1)
        self.conteudo_area.pack(side="left", fill="both", expand=True)
        self.detalhes_area = None
        self.numero_area_exibida = None

    def _montar_areas(self):
        quantidade = self.sessao.get('quantidade_areas', 0)
        self.lista_areas.delete(0, tk.END)
        if quantidade:
            for numero in range(1, quantidade + 1):
                self.lista_areas.insert(tk.END, self._nome_area(str(numero)))
            indice = min(self.numero_area_exibida or 1, quantidade) - 1
            self.lista_areas.selection_set(indice)
            self.lista_areas.activate(indice)
            self.lista_areas.see(indice)
            self.estado_vazio.pack_forget()
            self.painel_areas.pack(fill="both", expand=True)
            self._mostrar_area_selecionada()
        else:
            if self.detalhes_area is not None:
                self.detalhes_area.destroy()
                self.detalhes_area = None
            self.numero_area_exibida = None
            self.painel_areas.pack_forget()
            self.estado_vazio.pack(fill="x")

    def _mostrar_area_selecionada(self, evento=None):
        selecionadas = self.lista_areas.curselection()
        if not selecionadas:
            return
        numero = selecionadas[0] + 1
        if numero != self.numero_area_exibida:
            if self.detalhes_area is not None:
                self.detalhes_area.destroy()
            self.detalhes_area = self._criar_detalhes_area(str(numero))
            self.detalhes_area.place(relwidth=1, relheight=1)
            self.numero_area_exibida = numero

    def _criar_detalhes_area(self, area):
        aba = tk.Frame(self.conteudo_area, bg=self.SUPERFICIE, padx=16, pady=12)
        cabecalho = tk.Frame(aba, bg=self.SUPERFICIE)
        cabecalho.pack(fill="x", pady=(0, 9))
        titulo = ttk.Label(cabecalho, text=self._nome_area(area), style="Navis.Card.TLabel")
        ttk.Button(
            cabecalho, text="Renomear área", style="Navis.TButton",
            command=lambda: self._renomear_area(area, titulo)
        ).pack(side="right")
        titulo.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self._criar_seletor_nwf(aba, area=area)

        acoes = tk.Frame(aba, bg=self.SUPERFICIE)
        acoes.pack(fill="x", pady=(14, 8))
        ttk.Label(acoes, text="Pastas mapeadas", style="Navis.Card.TLabel").pack(side="left")
        total = ttk.Label(acoes, style="Navis.CardMuted.TLabel")
        total.pack(side="left", padx=(8, 0))

        painel = tk.Frame(aba, bg=self.CAMPO, highlightbackground=self.BORDA, highlightthickness=1)
        painel.pack(fill="both", expand=True)
        painel.columnconfigure(0, weight=1)
        painel.rowconfigure(0, weight=1)
        lista = tk.Listbox(
            painel, width=60, height=6, selectmode=tk.EXTENDED, exportselection=False, relief="flat",
            borderwidth=0, highlightthickness=1, highlightbackground=self.CAMPO, highlightcolor=self.ACENTO,
            bg=self.CAMPO, fg=self.TEXTO, selectbackground="#2B4672", selectforeground="#FFFFFF",
            font=("Segoe UI", 10)
        )
        lista.grid(row=0, column=0, sticky="nsew", padx=8, pady=6)
        vertical = ttk.Scrollbar(painel, orient="vertical", command=lista.yview, style="Navis.Vertical.TScrollbar")
        vertical.grid(row=0, column=1, sticky="ns")
        horizontal = ttk.Scrollbar(painel, orient="horizontal", command=lista.xview, style="Navis.Horizontal.TScrollbar")
        horizontal.grid(row=1, column=0, sticky="ew")

        def atualizar_barra(barra, inicio, fim):
            barra.set(inicio, fim)
            if float(inicio) == 0 and float(fim) == 1:
                barra.grid_remove()
            else:
                barra.grid()

        lista.configure(
            yscrollcommand=lambda inicio, fim: atualizar_barra(vertical, inicio, fim),
            xscrollcommand=lambda inicio, fim: atualizar_barra(horizontal, inicio, fim)
        )
        vazio = tk.Label(painel, bg=self.CAMPO, fg=self.TEXTO_SECUNDARIO,
                         text="Use Adicionar pasta para mapear esta área.", font=("Segoe UI", 10))

        pastas = self.sessao.get('pastas_navis_por_area', {}).get(area, [])
        if pastas:
            lista.insert(tk.END, *pastas)

        def atualizar_lista(event=None):
            total.configure(text=str(lista.size()))
            remover.state(["!disabled"] if lista.curselection() else ["disabled"])
            if lista.size():
                vazio.place_forget()
            else:
                vazio.place(in_=lista, relx=0.5, rely=0.5, anchor="center")

        def adicionar_pasta():
            self._adicionar_pasta_area(area, lista)
            atualizar_lista()

        def remover_pastas():
            self._remover_pastas_area(area, lista)
            atualizar_lista()

        ttk.Button(
            acoes, text="Adicionar pasta", style="Navis.TButton", command=adicionar_pasta
        ).pack(side="right")
        remover = ttk.Button(acoes, text="Remover selecionadas", style="Navis.TButton", command=remover_pastas)
        remover.pack(side="right", padx=(0, 8))
        lista.bind("<<ListboxSelect>>", atualizar_lista)
        atualizar_lista()
        return aba

    def _criar_seletor_nwf(self, parent, *, area=None):
        if area is None:
            titulo, rotulo = "Modelo geral da sessão", "Mapear NWF geral"
            cartao = tk.Frame(parent, bg=self.SUPERFICIE, highlightbackground=self.BORDA, highlightthickness=1,
                              padx=16, pady=12)
            cartao.pack(fill="x")
        else:
            titulo, rotulo = "Modelo da área", "Mapear NWF de Área"
            cartao = parent

        ttk.Label(cartao, text=titulo, style="Navis.Card.TLabel").pack(anchor="w")
        linha = tk.Frame(cartao, bg=self.SUPERFICIE)
        linha.pack(fill="x", pady=(6, 0))
        caminho = self._caminho_nwf(area)
        caminho_exibido = tk.StringVar(master=linha, value=caminho or "Nenhum arquivo selecionado")
        ttk.Button(
            linha, text=rotulo, style="Navis.TButton", command=lambda: self._mapear_nwf(caminho_exibido, area)
        ).pack(side="right")
        ttk.Entry(
            linha, textvariable=caminho_exibido, state="readonly", style="Navis.TEntry", width=28,
            font=("Segoe UI", 10)
        ).pack(
            side="left", fill="x", expand=True, padx=(0, 8)
        )

    def _caminho_nwf(self, area):
        if area is None:
            return self.sessao.get('nwf_geral', '')
        return self.sessao.get('nwf_por_area', {}).get(area, '')

    def _mapear_nwf(self, caminho_exibido, area):
        atual = self._caminho_nwf(area)
        titulo = "Selecionar NWF geral" if area is None else f"Selecionar NWF para {self._nome_area(area)}"
        caminho = filedialog.askopenfilename(
            parent=self, title=titulo, filetypes=[("Navisworks NWF", "*.nwf")],
            initialdir=os.path.dirname(atual) or None, initialfile=os.path.basename(atual) or None
        )
        if not caminho:
            return
        if os.path.splitext(caminho)[1].lower() != '.nwf':
            messagebox.showwarning(titulo, "Selecione um arquivo com extensão .nwf.", parent=self)
            return

        caminho = os.path.normpath(caminho)
        if area is None:
            self.sessao['nwf_geral'] = caminho
        else:
            self.sessao.setdefault('nwf_por_area', {})[area] = caminho
        salvar_config(self.config_atlas)
        caminho_exibido.set(caminho)
        if area is not None:
            self._mostrar_modelo_abertura()

    def _nome_area(self, area):
        return self.sessao.get('nomes_areas_navis', {}).get(area, f"Área {area}")

    def _renomear_area(self, area, titulo):
        nome_atual = self._nome_area(area)
        nome = simpledialog.askstring("Renomear área", "Nome da área", initialvalue=nome_atual, parent=self)
        self.grab_set()
        if nome is None:
            return

        nome = nome.strip()
        if not nome:
            messagebox.showwarning("Renomear área", "Informe um nome para a área.", parent=self)
            return
        if nome == nome_atual:
            return

        self.sessao.setdefault('nomes_areas_navis', {})[area] = nome
        salvar_config(self.config_atlas)
        indice = int(area) - 1
        self.lista_areas.delete(indice)
        self.lista_areas.insert(indice, nome)
        self.lista_areas.selection_set(indice)
        self.lista_areas.activate(indice)
        self.lista_areas.see(indice)
        titulo.configure(text=nome)
        self._mostrar_modelo_abertura()

    def _adicionar_pasta_area(self, area, lista):
        nome_area = self._nome_area(area)
        caminho = filedialog.askdirectory(parent=self, title=f"Selecionar pasta para {nome_area}")
        if not caminho:
            return

        caminho = os.path.normpath(caminho)
        pastas = self.sessao.setdefault('pastas_navis_por_area', {}).setdefault(area, [])
        chave = os.path.normcase(caminho)
        if any(os.path.normcase(os.path.normpath(pasta)) == chave for pasta in pastas):
            messagebox.showinfo(nome_area, "Esta pasta já está mapeada nesta área.", parent=self)
            return

        pastas.append(caminho)
        salvar_config(self.config_atlas)
        lista.insert(tk.END, caminho)

    def _remover_pastas_area(self, area, lista):
        selecionadas = lista.curselection()
        if not selecionadas:
            return

        pastas = self.sessao['pastas_navis_por_area'][area]
        for indice in reversed(selecionadas):
            del pastas[indice]
            lista.delete(indice)
        salvar_config(self.config_atlas)


# ==================== JANELA DE SELEÇÃO DE REVIT ====================

class JanelaSelecaoRevit(tk.Toplevel):
    def __init__(self, parent, versoes, atualizar=False):
        super().__init__(parent)
        self.title("Atualizar no Revit" if atualizar else "Abrir Revit")
        self.resizable(False, False)
        self.transient(parent)
        self.versoes = list(versoes)
        self.revit_selecionado = None
        self.destino = None

        conteudo = ttk.Frame(self, padding=16)
        conteudo.pack(fill="both", expand=True)
        ttk.Label(conteudo, text="Versão do Revit").grid(row=0, column=0, sticky="w")
        self.combo = ttk.Combobox(conteudo, values=[nome for nome, _ in self.versoes], state="readonly", width=29)
        self.combo.grid(row=1, column=0, sticky="ew", padx=(0, 8))
        if self.versoes:
            self.combo.current(0)
        ttk.Button(conteudo, text="Procurar…", command=self._procurar).grid(row=1, column=1)

        self.escopo = tk.StringVar(value=next(iter(ESCOPO_ATUALIZACAO)))
        self.acao = tk.StringVar(value=next(iter(ACOES_CLOVEN)))
        if atualizar:
            for linha, (label, var, valores) in enumerate((
                ("Modelos", self.escopo, ESCOPO_ATUALIZACAO),
                ("Comando Cloven", self.acao, ACOES_CLOVEN),
            ), start=1):
                ttk.Label(conteudo, text=label).grid(row=linha * 2, column=0, sticky="w", pady=(12, 2))
                ttk.Combobox(conteudo, textvariable=var, values=list(valores), state="readonly").grid(
                    row=linha * 2 + 1, column=0, columnspan=2, sticky="ew"
                )

        botoes = ttk.Frame(conteudo)
        botoes.grid(row=6, column=0, columnspan=2, sticky="e", pady=(14, 0))
        ttk.Button(botoes, text="Cancelar", command=self.destroy).pack(side="left", padx=(0, 8))
        ttk.Button(botoes, text="Atualizar" if atualizar else "Abrir", command=self._confirmar).pack(side="left")
        self.bind("<Escape>", lambda event: self.destroy())
        self.grab_set()

    def _procurar(self):
        caminho = filedialog.askopenfilename(parent=self, title="Localizar Revit.exe", filetypes=[("Revit", "Revit.exe")])
        if not caminho:
            return
        if os.path.basename(caminho).lower() != "revit.exe":
            messagebox.showwarning("Abrir Revit", "Selecione o arquivo Revit.exe.", parent=self)
            return
        self.versoes.append((caminho, os.path.normpath(caminho)))
        self.combo.configure(values=[nome for nome, _ in self.versoes])
        self.combo.current(len(self.versoes) - 1)

    def _confirmar(self):
        indice = self.combo.current()
        if indice < 0:
            messagebox.showinfo("Abrir Revit", "Selecione uma versão ou localize o Revit.exe.", parent=self)
            return
        if ACOES_CLOVEN[self.acao.get()][0] == "rvt":
            self.destino = filedialog.askdirectory(parent=self, title="Pasta das cópias desanexadas")
            if not self.destino:
                return
        self.revit_selecionado = self.versoes[indice]
        self.destroy()


# ==================== JANELA DE SELEÇÃO MÚLTIPLA ====================

class JanelaSelecaoPastas(tk.Toplevel):
    def __init__(self, parent):
        super().__init__(parent)
        self.title("Selecionar Pastas")
        self.geometry("600x450")
        self.resizable(False, False)
        self.grab_set()
        self.transient(parent)

        self.bg_principal = "#36393F"
        self.bg_secundario = "#2F3136"
        self.bg_terciario = "#282B30"
        self.fg_texto = "#FFFFFF"
        self.fg_texto_secundario = "#B9BBBE"
        self.cor_acento = "#5865F2"
        
        self.configure(bg=self.bg_principal)
        self.pastas_selecionadas = []
        self._last_dir = None
        self._criar_interface()

    def _criar_interface(self):
        # Header com instruções
        header_frame = tk.Frame(self, bg=self.bg_secundario)
        header_frame.pack(fill="x", pady=(0, 10))
        
        ttk.Label(header_frame, text="📁 Selecionar Pastas para Monitorar", font=("Segoe UI", 11, "bold"), 
                 background=self.bg_secundario, foreground=self.cor_acento).pack(pady=8, padx=10, anchor="w")
        
        ttk.Label(header_frame, text="Use Ctrl+Click para multiselect e Shift+Click para selecionar um intervalo", 
                 font=("Segoe UI", 8), background=self.bg_secundario, foreground=self.fg_texto_secundario).pack(pady=(0, 8), padx=10, anchor="w")
        
        # Lista de pastas com suporte a multiselect
        frame_lista_border = tk.Frame(self, bg=self.cor_acento)
        frame_lista_border.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        
        frame_lista = tk.Frame(frame_lista_border, bg=self.bg_principal)
        frame_lista.pack(fill="both", expand=True, padx=2, pady=2)

        scrollbar = ttk.Scrollbar(frame_lista)
        scrollbar.pack(side="right", fill="y")

        # selectmode=tk.EXTENDED permite Ctrl+Click e Shift+Click para multiselect
        self.listbox = tk.Listbox(frame_lista, height=15, yscrollcommand=scrollbar.set, relief="flat", borderwidth=0, 
                                   bg=self.bg_terciario, fg=self.fg_texto, selectbackground=self.cor_acento, 
                                   selectforeground="#ffffff", font=("Segoe UI", 9), selectmode=tk.EXTENDED)
        self.listbox.pack(side="left", fill="both", expand=True)
        scrollbar.config(command=self.listbox.yview)

        frame_botoes = tk.Frame(self, bg=self.bg_principal)
        frame_botoes.pack(pady=10)

        ttk.Button(frame_botoes, text="➕ Adicionar Pasta", command=self._adicionar_pasta, width=20).grid(row=0, column=0, padx=5)
        ttk.Button(frame_botoes, text="➖ Remover Selecionada(s)", command=self._remover_pasta, width=20).grid(row=0, column=1, padx=5)
        ttk.Button(frame_botoes, text="✓ Confirmar", command=self._confirmar, width=20).grid(row=1, column=0, padx=5, pady=5)
        ttk.Button(frame_botoes, text="✗ Cancelar", command=self.destroy, width=20).grid(row=1, column=1, padx=5, pady=5)

    def _adicionar_pasta(self):
        caminho = filedialog.askdirectory(title="Selecione uma pasta", initialdir=self._last_dir)
        if caminho and caminho not in self.pastas_selecionadas:
            self._last_dir = os.path.dirname(caminho)
            self.pastas_selecionadas.append(caminho)
            self.listbox.insert("end", caminho)

    def _remover_pasta(self):
        # Remover todas as pastas selecionadas (suporta multiselect)
        selecionadas = self.listbox.curselection()
        if selecionadas:
            # Remover em ordem reversa para não afetar os índices
            for idx in reversed(selecionadas):
                self.listbox.delete(idx)
                self.pastas_selecionadas.pop(idx)

    def _confirmar(self):
        # Atualizar pastas_selecionadas com base no que está na listbox
        self.pastas_selecionadas = list(self.listbox.get(0, "end"))
        self.destroy()


# ==================== JANELA DE GERENCIAMENTO DE SESSÕES ====================

class JanelaGerenciarSessoes(tk.Toplevel):
    def __init__(self, parent, config, bg_principal="#36393F", bg_secundario="#2F3136", fg_texto="#FFFFFF", fg_texto_secundario="#B9BBBE"):
        super().__init__(parent)
        self.title("Gerenciar Sessões")
        self.geometry("500x510")
        self.resizable(False, False)
        self.grab_set()
        self.transient(parent)
        
        self.parent_app = parent
        self.config = config
        self.sessao_modificada = False
        self.sessoes_exibidas = []
        
        self.bg_principal = bg_principal
        self.bg_secundario = bg_secundario
        self.bg_terciario = "#282B30"
        self.fg_texto = fg_texto
        self.fg_texto_secundario = fg_texto_secundario
        self.cor_acento = "#5865F2"
        
        self.configure(bg=self.bg_principal)
        
        self._criar_interface()
        self._atualizar_lista()

    def _criar_interface(self):
        header_frame = tk.Frame(self, bg=self.bg_secundario)
        header_frame.pack(fill="x", pady=(0, 10))
        
        ttk.Label(header_frame, text="📋 Sessões Configuradas", font=("Segoe UI", 12, "bold"), background=self.bg_secundario, foreground=self.cor_acento).pack(pady=10)
        
        frame_lista_border = tk.Frame(self, bg=self.cor_acento)
        frame_lista_border.pack(fill="both", expand=True, padx=10, pady=10)
        
        frame_lista = tk.Frame(frame_lista_border, bg=self.bg_principal)
        frame_lista.pack(fill="both", expand=True, padx=2, pady=2)
        
        scrollbar = ttk.Scrollbar(frame_lista)
        scrollbar.pack(side="right", fill="y")
        
        self.listbox = tk.Listbox(frame_lista, height=12, yscrollcommand=scrollbar.set, 
                                   relief="flat", borderwidth=0, bg=self.bg_terciario, fg=self.fg_texto,
                                   selectbackground=self.cor_acento, selectforeground="#ffffff", font=("Segoe UI", 9))
        self.listbox.pack(side="left", fill="both", expand=True)
        scrollbar.config(command=self.listbox.yview)
        
        frame_botoes = tk.Frame(self, bg=self.bg_principal)
        frame_botoes.pack(pady=10)
        
        ttk.Button(frame_botoes, text="➕ Nova Sessão", command=self._nova_sessao, width=18).grid(row=0, column=0, padx=4, pady=3)
        ttk.Button(frame_botoes, text="✏️ Renomear", command=self._renomear_sessao, width=18).grid(row=0, column=1, padx=4, pady=3)
        ttk.Button(frame_botoes, text="📋 Duplicar", command=self._duplicar_sessao, width=18).grid(row=1, column=0, padx=4, pady=3)
        ttk.Button(frame_botoes, text="🗑 Excluir", command=self._excluir_sessao, width=18).grid(row=1, column=1, padx=4, pady=3)
        ttk.Button(frame_botoes, text="Exportar Sessão", command=self._exportar_sessao, width=18).grid(row=2, column=0, padx=4, pady=3)
        ttk.Button(frame_botoes, text="Importar Sessão", command=self._importar_sessao, width=18).grid(row=2, column=1, padx=4, pady=3)
        ttk.Button(frame_botoes, text="✓ Fechar", command=self._fechar, width=37).grid(row=3, column=0, columnspan=2, padx=4, pady=10)

    def _atualizar_lista(self):
        self.listbox.delete(0, "end")
        sessao_ativa = self.config['sessao_ativa']
        self.sessoes_exibidas = sorted(self.config['sessoes'].keys())
        for nome_sessao in self.sessoes_exibidas:
            qtd_pastas = len(self.config['sessoes'][nome_sessao]['pastas'])
            marcador = "★" if nome_sessao == sessao_ativa else "  "
            self.listbox.insert("end", f"{marcador} {nome_sessao} ({qtd_pastas} pasta(s))")

    def _obter_sessao_selecionada(self, acao):
        sel = self.listbox.curselection()
        if not sel:
            messagebox.showinfo("Aviso", f"Selecione uma sessão para {acao}")
            return None

        idx = sel[0]
        if idx >= len(self.sessoes_exibidas):
            messagebox.showerror("Erro", "Sessão selecionada invalida.")
            return None

        return self.sessoes_exibidas[idx]

    def _nome_arquivo_sessao(self, nome_sessao):
        seguro = "".join(c if c.isalnum() or c in (" ", "-", "_") else "_" for c in nome_sessao).strip()
        return f"atlas_sessao_{seguro or 'sessao'}.json"

    def _normalizar_user_export_path(self, caminho):
        if not isinstance(caminho, str):
            return caminho

        userprofile = os.path.normpath(os.environ.get("USERPROFILE", ""))
        caminho_norm = os.path.normpath(caminho)
        if userprofile and caminho_norm.lower() == userprofile.lower():
            return "%USERPROFILE%"
        if userprofile and caminho_norm.lower().startswith(userprofile.lower() + os.sep):
            return "%USERPROFILE%" + caminho_norm[len(userprofile):]

        return caminho

    def _resolver_user_import_path(self, caminho):
        if not isinstance(caminho, str):
            return caminho

        userprofile = os.path.normpath(os.environ.get("USERPROFILE", ""))
        if not userprofile:
            return caminho

        caminho_norm = os.path.normpath(caminho)
        if caminho_norm.upper() == "%USERPROFILE%":
            return userprofile

        marcador = "%USERPROFILE%" + os.sep
        if caminho_norm.upper().startswith(marcador.upper()):
            restante = caminho_norm[len("%USERPROFILE%"):].lstrip("\\/")
            return os.path.join(userprofile, restante)

        partes = caminho_norm.split(os.sep)
        if len(partes) >= 3 and partes[0].lower().endswith(":") and partes[1].lower() == "users":
            return os.path.join(userprofile, *partes[3:])

        return caminho

    def _normalizar_sessao_exportada(self, sessao):
        sessao_exportada = copy.deepcopy(sessao)
        for pasta in sessao_exportada.get("pastas", []):
            pasta["caminho"] = self._normalizar_user_export_path(pasta.get("caminho"))
            if pasta.get("pasta_saida"):
                pasta["pasta_saida"] = self._normalizar_user_export_path(pasta.get("pasta_saida"))
        for pastas in sessao_exportada.get("pastas_navis_por_area", {}).values():
            pastas[:] = [self._normalizar_user_export_path(pasta) for pasta in pastas]
        if "nwf_geral" in sessao_exportada:
            sessao_exportada["nwf_geral"] = self._normalizar_user_export_path(sessao_exportada["nwf_geral"])
        nwf_por_area = sessao_exportada.get("nwf_por_area", {})
        for area, caminho in nwf_por_area.items():
            nwf_por_area[area] = self._normalizar_user_export_path(caminho)
        return sessao_exportada

    def _validar_pastas_importadas(self, pastas):
        if not isinstance(pastas, list):
            raise ValueError("A sessão importada nao possui uma lista de pastas valida.")

        pastas_validas = []
        for idx, pasta in enumerate(pastas, start=1):
            if not isinstance(pasta, dict):
                raise ValueError(f"Pasta #{idx} inválida no arquivo importado.")

            caminho = self._resolver_user_import_path(pasta.get("caminho"))
            entrada = pasta.get("entrada")
            saida = pasta.get("saida")
            if not caminho or not entrada or not saida:
                raise ValueError(f"Pasta #{idx} esta sem caminho, entrada ou saida.")

            pasta_validada = {
                "caminho": caminho,
                "entrada": entrada,
                "saida": saida
            }
            if pasta.get("pasta_saida"):
                pasta_validada["pasta_saida"] = self._resolver_user_import_path(pasta["pasta_saida"])

            pastas_validas.append(pasta_validada)

        return pastas_validas

    def _validar_pastas_navis_importadas(self, mapeamento):
        if not isinstance(mapeamento, dict):
            raise ValueError("O mapeamento Navis deve agrupar as pastas por área.")

        validado = {}
        for area, pastas in mapeamento.items():
            if not area.isascii() or not area.isdecimal() or area.startswith("0"):
                raise ValueError(f"Área inválida no mapeamento Navis: {area}.")
            if not isinstance(pastas, list) or any(not isinstance(pasta, str) or not pasta.strip() for pasta in pastas):
                raise ValueError(f"A Área {area} deve conter uma lista de caminhos de pasta.")
            validado[area] = [self._resolver_user_import_path(pasta) for pasta in pastas]
        return validado

    def _validar_nwf_importado(self, caminho):
        if not isinstance(caminho, str) or os.path.splitext(caminho)[1].lower() != '.nwf':
            raise ValueError("O mapeamento NWF deve apontar para um arquivo com extensão .nwf.")
        return self._resolver_user_import_path(caminho)

    def _exportar_sessao(self):
        nome_sessao = self._obter_sessao_selecionada("exportar")
        if not nome_sessao:
            return

        destino = filedialog.asksaveasfilename(
            parent=self,
            title="Exportar sessao do ATLAS",
            defaultextension=".json",
            filetypes=[("Sessao ATLAS", "*.json"), ("Todos os arquivos", "*.*")],
            initialfile=self._nome_arquivo_sessao(nome_sessao)
        )
        if not destino:
            return

        dados = {
            "atlas_session_export": 1,
            "nome_sessao": nome_sessao,
            "exportado_em": datetime.now().strftime("%d/%m/%Y %H:%M:%S"),
            "sessao": self._normalizar_sessao_exportada(self.config['sessoes'][nome_sessao])
        }

        try:
            with open(destino, "w", encoding="utf-8") as f:
                json.dump(dados, f, indent=2, ensure_ascii=False)
        except Exception as e:
            messagebox.showerror("Erro", f"Nao foi possivel exportar a sessao:\n{e}")
            return

        messagebox.showinfo("Sucesso", f"Sessao '{nome_sessao}' exportada com sucesso!")

    def _importar_sessao(self):
        origem = filedialog.askopenfilename(
            parent=self,
            title="Importar sessao do ATLAS",
            filetypes=[("Sessao ATLAS", "*.json"), ("Todos os arquivos", "*.*")]
        )
        if not origem:
            return

        try:
            with open(origem, "r", encoding="utf-8") as f:
                dados = json.load(f)

            if dados.get("atlas_session_export") == 1:
                nome_sessao = str(dados.get("nome_sessao") or "Sessao importada").strip()
                sessao = dados.get("sessao", {})
            elif "sessoes" in dados:
                nome_sessao = str(dados.get("sessao_ativa") or next(iter(dados["sessoes"]))).strip()
                sessao = dados["sessoes"][nome_sessao]
            else:
                raise ValueError("Arquivo nao parece ser uma sessao exportada pelo ATLAS.")

            pastas = self._validar_pastas_importadas(sessao.get("pastas", []))
            quantidade_areas = sessao.get("quantidade_areas")
            if "quantidade_areas" in sessao and (type(quantidade_areas) is not int or quantidade_areas < 0):
                raise ValueError("A quantidade de áreas deve ser um inteiro maior ou igual a zero.")
            pastas_navis = self._validar_pastas_navis_importadas(sessao.get("pastas_navis_por_area", {}))
            nomes_areas = sessao.get("nomes_areas_navis", {})
            if not isinstance(nomes_areas, dict) or any(
                not isinstance(nome, str) or not nome.strip() for nome in nomes_areas.values()
            ):
                raise ValueError("Os nomes das áreas Navis devem ser textos preenchidos.")
            nwf_por_area = sessao.get("nwf_por_area", {})
            if not isinstance(nwf_por_area, dict):
                raise ValueError("O mapeamento NWF de área deve agrupar os arquivos por área.")
            nwf_por_area = {area: self._validar_nwf_importado(caminho) for area, caminho in nwf_por_area.items()}
            nwf_geral = self._validar_nwf_importado(sessao["nwf_geral"]) if "nwf_geral" in sessao else None
            if not nome_sessao:
                nome_sessao = "Sessao importada"

            nome_final = nome_sessao
            if nome_final in self.config['sessoes']:
                substituir = messagebox.askyesno(
                    "Sessao existente",
                    f"Ja existe uma sessao chamada '{nome_final}'.\n\nDeseja substituir?"
                )
                if not substituir:
                    base = nome_final
                    contador = 2
                    while nome_final in self.config['sessoes']:
                        nome_final = f"{base} ({contador})"
                        contador += 1

            sessao_importada = {
                "data_criacao": sessao.get("data_criacao", datetime.now().strftime("%d/%m/%Y %H:%M:%S")),
                "ultima_modificacao": datetime.now().strftime("%d/%m/%Y %H:%M:%S"),
                "pastas": pastas
            }
            if quantidade_areas is not None:
                sessao_importada["quantidade_areas"] = quantidade_areas
            if pastas_navis:
                sessao_importada["pastas_navis_por_area"] = pastas_navis
            if nomes_areas:
                sessao_importada["nomes_areas_navis"] = nomes_areas
            if nwf_por_area:
                sessao_importada["nwf_por_area"] = nwf_por_area
            if nwf_geral:
                sessao_importada["nwf_geral"] = nwf_geral
            self.config['sessoes'][nome_final] = sessao_importada
            self.config['sessao_ativa'] = nome_final
            self.sessao_modificada = True
            salvar_config(self.config)
            self.parent_app.sessao_atual = nome_final
            self.parent_app.carregar_sessao_ativa()
            self._atualizar_lista()

        except Exception as e:
            messagebox.showerror("Erro", f"Nao foi possivel importar a sessao:\n{e}")
            return

        messagebox.showinfo("Sucesso", f"Sessao importada como '{nome_final}'.")

    def _nova_sessao(self):
        nome = simpledialog.askstring("Nova Sessão", "Nome da nova sessão:", parent=self)
        if not nome:
            return
        
        nome = nome.strip()
        if nome in self.config['sessoes']:
            messagebox.showerror("Erro", "Já existe uma sessão com este nome!")
            return
        
        self.config['sessoes'][nome] = {
            'data_criacao': datetime.now().strftime("%d/%m/%Y %H:%M:%S"),
            'pastas': []
        }
        self.sessao_modificada = True
        self._atualizar_lista()
        messagebox.showinfo("Sucesso", f"Sessão '{nome}' criada com sucesso!")

    def _renomear_sessao(self):
        sel = self.listbox.curselection()
        if not sel:
            messagebox.showinfo("Aviso", "Selecione uma sessão para renomear")
            return
        
        nome_antigo = self._obter_sessao_selecionada("renomear")
        if not nome_antigo:
            return
        
        novo_nome = simpledialog.askstring("Renomear Sessão", 
                                            f"Novo nome para '{nome_antigo}':", 
                                            initialvalue=nome_antigo,
                                            parent=self)
        if not novo_nome or novo_nome == nome_antigo:
            return
        
        novo_nome = novo_nome.strip()
        if novo_nome in self.config['sessoes']:
            messagebox.showerror("Erro", "Já existe uma sessão com este nome!")
            return
        
        self.config['sessoes'][novo_nome] = self.config['sessoes'].pop(nome_antigo)
        
        if self.config['sessao_ativa'] == nome_antigo:
            self.config['sessao_ativa'] = novo_nome
        
        self.sessao_modificada = True
        self._atualizar_lista()
        messagebox.showinfo("Sucesso", f"Sessão renomeada para '{novo_nome}'")

    def _duplicar_sessao(self):
        sel = self.listbox.curselection()
        if not sel:
            messagebox.showinfo("Aviso", "Selecione uma sessão para duplicar")
            return
        
        nome_original = self._obter_sessao_selecionada("duplicar")
        if not nome_original:
            return
        
        novo_nome = simpledialog.askstring("Duplicar Sessão", 
                                            f"Nome para a cópia de '{nome_original}':",
                                            initialvalue=f"{nome_original} (cópia)",
                                            parent=self)
        if not novo_nome:
            return
        
        novo_nome = novo_nome.strip()
        if novo_nome in self.config['sessoes']:
            messagebox.showerror("Erro", "Já existe uma sessão com este nome!")
            return
        
        self.config['sessoes'][novo_nome] = copy.deepcopy(self.config['sessoes'][nome_original])
        self.config['sessoes'][novo_nome]['data_criacao'] = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
        
        self.sessao_modificada = True
        self._atualizar_lista()
        messagebox.showinfo("Sucesso", f"Sessão duplicada como '{novo_nome}'")

    def _excluir_sessao(self):
        sel = self.listbox.curselection()
        if not sel:
            messagebox.showinfo("Aviso", "Selecione uma sessão para excluir")
            return
        
        nome = self._obter_sessao_selecionada("excluir")
        if not nome:
            return
        
        if len(self.config['sessoes']) == 1:
            messagebox.showerror("Erro", "Não é possível excluir a última sessão!")
            return
        
        if not messagebox.askyesno("Confirmar", f"Excluir sessão '{nome}'?"):
            return
        
        if self.config['sessao_ativa'] == nome:
            outras = [s for s in self.config['sessoes'].keys() if s != nome]
            self.config['sessao_ativa'] = outras[0]
        
        del self.config['sessoes'][nome]
        self.sessao_modificada = True
        self._atualizar_lista()
        messagebox.showinfo("Sucesso", f"Sessão '{nome}' excluída")

    def _fechar(self):
        if self.sessao_modificada:
            salvar_config(self.config)
            self.parent_app.carregar_sessao_ativa()
        self.destroy()


# ==================== JANELA DE GERENCIAMENTO DE PASTAS ====================

class JanelaGerenciarPastas(tk.Toplevel):
    def __init__(self, parent, config, bg_principal="#36393F", bg_secundario="#2F3136", fg_texto="#FFFFFF", fg_texto_secundario="#B9BBBE"):
        super().__init__(parent)
        self.title("Gerenciar Pastas")
        self.geometry("650x630")
        self.resizable(False, False)
        self.grab_set()
        self.transient(parent)
        
        self.parent_app = parent
        self.config = config
        self.pastas_modificadas = False
        self.pasta_selecionada_ignorados = None
        self.ignorados_selecionados = set()
        self.botoes_ignorados = {}
        
        self.bg_principal = bg_principal
        self.bg_secundario = bg_secundario
        self.bg_terciario = "#282B30"
        self.fg_texto = fg_texto
        self.fg_texto_secundario = fg_texto_secundario
        self.cor_acento = "#5865F2"
        
        self.configure(bg=self.bg_principal)
        self._last_dir = None
        
        self._criar_interface()
        self._atualizar_lista()
        
        self.bind("<Delete>", self._ao_pressionar_del_global)

    def _ao_pressionar_delete_lista(self, event):
        """Remove pasta(s) selecionada(s) quando DEL é pressionado na listbox"""
        selecionadas = self.listbox.curselection()
        if not selecionadas:
            return
        
        sessao_ativa = self.parent_app.sessao_atual
        pastas = obter_pastas_sessao(self.config, sessao_ativa)
        
        # Criar mensagem de confirmação
        qtd_pastas = len(selecionadas)
        if qtd_pastas == 1:
            pasta = pastas[selecionadas[0]]
            msg = f"Remover pasta?\n{pasta['caminho']}"
        else:
            msg = f"Remover {qtd_pastas} pastas selecionadas?"
        
        if not messagebox.askyesno("Confirmar", msg):
            return
        
        # Remover em ordem reversa para não afetar os índices
        for idx in reversed(selecionadas):
            if idx < len(pastas):
                pastas.pop(idx)
        
        atualizar_pastas_sessao(self.config, sessao_ativa, pastas)
        salvar_config(self.config)
        self._atualizar_lista()

    def _ao_pressionar_del_global(self, event):
        """Remove todos os ignorados selecionados quando DEL é pressionado"""
        if not self.ignorados_selecionados:
            return
        
        sel = self.listbox.curselection()
        if not sel:
            return
        
        idx = sel[0]
        sessao_ativa = self.parent_app.sessao_atual
        pastas = obter_pastas_sessao(self.config, sessao_ativa)
        pasta = pastas[idx]
        caminho_pasta = pasta['caminho']
        
        if 'arquivos_ignorados' not in self.config or caminho_pasta not in self.config['arquivos_ignorados']:
            return
        
        for arquivo in self.ignorados_selecionados:
            if arquivo in self.config['arquivos_ignorados'][caminho_pasta]:
                self.config['arquivos_ignorados'][caminho_pasta].remove(arquivo)
        
        salvar_config(self.config)
        self._ao_selecionar_pasta()

    def _criar_interface(self):
        header_frame = tk.Frame(self, bg=self.bg_secundario)
        header_frame.pack(fill="x", pady=(0, 10))
        
        ttk.Label(header_frame, text="📁 Pastas Monitoradas", font=("Segoe UI", 12, "bold"), background=self.bg_secundario, foreground=self.cor_acento).pack(pady=10)
        
        frame_lista_border = tk.Frame(self, bg=self.cor_acento)
        frame_lista_border.pack(fill="both", expand=True, padx=10, pady=(10, 5))
        
        frame_lista = tk.Frame(frame_lista_border, bg=self.bg_principal)
        frame_lista.pack(fill="both", expand=True, padx=2, pady=2)
        
        scrollbar = ttk.Scrollbar(frame_lista)
        scrollbar.pack(side="right", fill="y")
        
        self.listbox = tk.Listbox(frame_lista, height=8, yscrollcommand=scrollbar.set, 
                                   relief="flat", borderwidth=0, bg=self.bg_terciario, fg=self.fg_texto,
                                   selectbackground=self.cor_acento, selectforeground="#ffffff", font=("Segoe UI", 9),
                                   selectmode=tk.EXTENDED)
        self.listbox.pack(side="left", fill="both", expand=True)
        self.listbox.bind("<<ListboxSelect>>", self._ao_selecionar_pasta)
        self.listbox.bind("<Delete>", self._ao_pressionar_delete_lista)
        self.listbox.bind("<Button-3>", self._exibir_menu_contexto)
        scrollbar.config(command=self.listbox.yview)
        
        frame_ignorados_label = tk.Frame(self, bg=self.bg_principal)
        frame_ignorados_label.pack(anchor="w", padx=10, pady=(5, 2))
        ttk.Label(frame_ignorados_label, text="📋 Arquivos Ignorados:", font=("Segoe UI", 10, "bold"), background=self.bg_principal, foreground=self.fg_texto).pack(anchor="w")
        
        frame_ignorados_border = tk.Frame(self, bg=self.cor_acento)
        frame_ignorados_border.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        
        frame_ignorados_scroll = tk.Frame(frame_ignorados_border, bg=self.bg_principal)
        frame_ignorados_scroll.pack(fill="both", expand=True, padx=2, pady=2)
        
        scrollbar_ignorados = ttk.Scrollbar(frame_ignorados_scroll)
        scrollbar_ignorados.pack(side="right", fill="y")
        
        self.canvas_ignorados = tk.Canvas(frame_ignorados_scroll, bg=self.bg_principal, highlightthickness=0, yscrollcommand=scrollbar_ignorados.set)
        self.canvas_ignorados.pack(side="left", fill="both", expand=True)
        scrollbar_ignorados.config(command=self.canvas_ignorados.yview)
        
        self.frame_botoes_ignorados = tk.Frame(self.canvas_ignorados, bg=self.bg_principal)
        self.canvas_window = self.canvas_ignorados.create_window((0, 0), window=self.frame_botoes_ignorados, anchor="nw")
        
        def _ao_mudar_frame_ignorados(event):
            self.canvas_ignorados.configure(scrollregion=self.canvas_ignorados.bbox("all"))
        
        self.frame_botoes_ignorados.bind("<Configure>", _ao_mudar_frame_ignorados)
        
        self.botoes_ignorados = {}
        self.ignorados_selecionados = set()
        
        frame_botoes = tk.Frame(self, bg=self.bg_principal)
        frame_botoes.pack(pady=10)
        
        ttk.Button(frame_botoes, text="➕ Adicionar", command=self._adicionar_pasta, width=18).grid(row=0, column=0, padx=4, pady=3)
        ttk.Button(frame_botoes, text="✏️ Editar", command=self._editar_pasta, width=18).grid(row=0, column=1, padx=4, pady=3)
        ttk.Button(frame_botoes, text="✓ Fechar", command=self._fechar, width=37).grid(row=1, column=0, columnspan=2, padx=4, pady=10)

    def _atualizar_lista(self):
        self.listbox.delete(0, "end")
        sessao_ativa = self.parent_app.sessao_atual
        pastas = obter_pastas_sessao(self.config, sessao_ativa)
        # Ordenar pastas alfabeticamente por caminho
        pastas_ordenadas = sorted(pastas, key=lambda p: p['caminho'].lower())
        for pasta in pastas_ordenadas:
            # Mostrar indicador de pasta de saída customizada se existir
            pasta_saida_label = ""
            if 'pasta_saida' in pasta and pasta['pasta_saida']:
                pasta_saida_label = " ⚙️"
            self.listbox.insert("end", f"{pasta['caminho']} ({pasta['entrada']} → {pasta['saida']}){pasta_saida_label}")
        
        if not pastas:
            self._limpar_botoes_ignorados()
    
    def _limpar_botoes_ignorados(self):
        """Remove todos os botões e labels de arquivos ignorados"""
        for widget in self.frame_botoes_ignorados.winfo_children():
            widget.destroy()
        self.botoes_ignorados.clear()
        self.ignorados_selecionados.clear()
    
    def _ao_selecionar_pasta(self, event=None):
        """Mostra os arquivos ignorados da pasta selecionada como botões"""
        self._limpar_botoes_ignorados()
        
        sel = self.listbox.curselection()
        if not sel:
            return
        
        idx = sel[0]
        sessao_ativa = self.parent_app.sessao_atual
        pastas = obter_pastas_sessao(self.config, sessao_ativa)
        pasta = pastas[idx]
        caminho_pasta = pasta['caminho']
        
        if 'arquivos_ignorados' not in self.config or caminho_pasta not in self.config['arquivos_ignorados']:
            lbl = tk.Label(self.frame_botoes_ignorados, text="Nenhum arquivo ignorado", 
                          bg=self.bg_principal, fg=self.fg_texto, font=("Segoe UI", 8))
            lbl.pack(anchor="w", padx=5, pady=2)
            return
        
        ignorados = self.config['arquivos_ignorados'][caminho_pasta]
        self.pasta_selecionada_ignorados = caminho_pasta
        
        if not ignorados:
            lbl = tk.Label(self.frame_botoes_ignorados, text="Nenhum arquivo ignorado", 
                          bg=self.bg_principal, fg=self.fg_texto, font=("Segoe UI", 8))
            lbl.pack(anchor="w", padx=5, pady=2)
        else:
            for arquivo in ignorados:
                self._criar_botao_ignorado(arquivo, caminho_pasta)

    def _criar_botao_ignorado(self, arquivo, caminho_pasta):
        """Cria um botão para um arquivo ignorado que pode ser clicado para remover"""
        def ao_clicar_botao_com_modificadores(event):
            ctrl_pressionado = event.state & 0x0004
            shift_pressionado = event.state & 0x0001
            
            if not ctrl_pressionado and not shift_pressionado:
                self.ignorados_selecionados.clear()
                for nome, b in self.botoes_ignorados.items():
                    b.config(bg=self.bg_terciario, fg=self.fg_texto_secundario, relief="flat")
                self.ignorados_selecionados.add(arquivo)
                btn.config(bg=self.cor_acento, fg=self.fg_texto, relief="sunken")
            elif ctrl_pressionado:
                if arquivo in self.ignorados_selecionados:
                    self.ignorados_selecionados.remove(arquivo)
                    btn.config(bg=self.bg_terciario, fg=self.fg_texto_secundario, relief="flat")
                else:
                    self.ignorados_selecionados.add(arquivo)
                    btn.config(bg=self.cor_acento, fg=self.fg_texto, relief="sunken")
            elif shift_pressionado:
                if self.ignorados_selecionados:
                    ultimo = list(self.ignorados_selecionados)[-1]
                    sel = self.listbox.curselection()
                    if sel:
                        idx = sel[0]
                        sessao_ativa = self.parent_app.sessao_atual
                        pastas = obter_pastas_sessao(self.config, sessao_ativa)
                        pasta = pastas[idx]
                        caminho_pasta_selecionada = pasta['caminho']
                        
                        if 'arquivos_ignorados' in self.config and caminho_pasta_selecionada in self.config['arquivos_ignorados']:
                            arquivos = self.config['arquivos_ignorados'][caminho_pasta_selecionada]
                            inicio = arquivos.index(ultimo) if ultimo in arquivos else 0
                            fim = arquivos.index(arquivo) if arquivo in arquivos else 0
                            
                            if inicio > fim:
                                inicio, fim = fim, inicio
                            
                            for nome, b in self.botoes_ignorados.items():
                                b.config(bg=self.bg_terciario, fg=self.fg_texto_secundario, relief="flat")
                            
                            self.ignorados_selecionados.clear()
                            for i in range(inicio, fim + 1):
                                if i < len(arquivos):
                                    self.ignorados_selecionados.add(arquivos[i])
                                    if arquivos[i] in self.botoes_ignorados:
                                        self.botoes_ignorados[arquivos[i]].config(bg=self.cor_acento, fg=self.fg_texto, relief="sunken")
                else:
                    self.ignorados_selecionados.add(arquivo)
                    btn.config(bg=self.cor_acento, fg=self.fg_texto, relief="sunken")
        
        def ao_clicar_direito(event):
            if 'arquivos_ignorados' in self.config and caminho_pasta in self.config['arquivos_ignorados']:
                if arquivo in self.config['arquivos_ignorados'][caminho_pasta]:
                    self.config['arquivos_ignorados'][caminho_pasta].remove(arquivo)
                    salvar_config(self.config)
                    self._ao_selecionar_pasta()
        
        btn = tk.Button(self.frame_botoes_ignorados, text=f"  • {arquivo}  ", 
                       bg=self.bg_terciario, fg=self.fg_texto_secundario, 
                       relief="flat", font=("Segoe UI", 8), 
                       padx=5, pady=3, anchor="w", justify="left")
        btn.pack(anchor="w", padx=5, pady=2, fill="x")
        btn.bind("<Button-1>", ao_clicar_botao_com_modificadores)
        btn.bind("<Button-3>", ao_clicar_direito)
        self.botoes_ignorados[arquivo] = btn

    def _adicionar_pasta(self):
        caminho = filedialog.askdirectory(title="Selecione uma pasta para monitorar", initialdir=self._last_dir)
        if not caminho:
            return
        self._last_dir = os.path.dirname(caminho)
        
        sessao_ativa = self.parent_app.sessao_atual
        pastas = obter_pastas_sessao(self.config, sessao_ativa)
        
        if any(p['caminho'] == caminho for p in pastas):
            messagebox.showwarning("Aviso", "Esta pasta já está sendo monitorada!")
            return
        
        extensoes = self._pedir_extensoes()
        if not extensoes:
            return
        
        pastas.append({
            "caminho": caminho,
            "entrada": extensoes['entrada'],
            "saida": extensoes['saida']
        })
        
        atualizar_pastas_sessao(self.config, sessao_ativa, pastas)
        salvar_config(self.config)
        self.pastas_modificadas = True
        self._atualizar_lista()
        self._ao_selecionar_pasta()
        messagebox.showinfo("Sucesso", "Pasta adicionada com sucesso!")

    def _editar_pasta(self):
        selecionadas = self.listbox.curselection()
        if not selecionadas:
            messagebox.showinfo("Aviso", "Selecione uma ou mais pastas para editar")
            return
        
        # Se apenas uma pasta selecionada, editar individual
        if len(selecionadas) == 1:
            idx = selecionadas[0]
            sessao_ativa = self.parent_app.sessao_atual
            pastas = obter_pastas_sessao(self.config, sessao_ativa)
            pasta = pastas[idx]
            
            extensoes = self._pedir_extensoes(pasta['entrada'], pasta['saida'])
            if not extensoes:
                return
            
            pasta['entrada'] = extensoes['entrada']
            pasta['saida'] = extensoes['saida']
            
            atualizar_pastas_sessao(self.config, sessao_ativa, pastas)
            salvar_config(self.config)
            self.pastas_modificadas = True
            self._atualizar_lista()
            self._ao_selecionar_pasta()
            messagebox.showinfo("Sucesso", "Pasta atualizada com sucesso!")
        else:
            # Se múltiplas pastas, pedir extensões e aplicar a todas
            sessao_ativa = self.parent_app.sessao_atual
            pastas = obter_pastas_sessao(self.config, sessao_ativa)
            
            if not messagebox.askyesno("Editar Múltiplas", f"Aplicar as mesmas extensões para {len(selecionadas)} pastas?"):
                return
            
            # Usar extensões da primeira pasta selecionada como padrão
            primeira_pasta = pastas[selecionadas[0]]
            extensoes = self._pedir_extensoes(primeira_pasta['entrada'], primeira_pasta['saida'])
            if not extensoes:
                return
            
            # Aplicar a todas as pastas selecionadas
            for idx in selecionadas:
                if idx < len(pastas):
                    pastas[idx]['entrada'] = extensoes['entrada']
                    pastas[idx]['saida'] = extensoes['saida']
            
            atualizar_pastas_sessao(self.config, sessao_ativa, pastas)
            salvar_config(self.config)
            self.pastas_modificadas = True
            self._atualizar_lista()
            self._ao_selecionar_pasta()
            messagebox.showinfo("Sucesso", f"✓ {len(selecionadas)} pastas atualizadas com sucesso!")

    def _pedir_extensoes(self, entrada_padrao="rvt", saida_padrao="ifc"):
        """Abre diálogo para escolher extensões e salva as preferências"""
        dialog = tk.Toplevel(self)
        dialog.title("Escolher Extensões")
        dialog.geometry("350x280")
        dialog.resizable(False, False)
        dialog.grab_set()
        dialog.transient(self)
        dialog.configure(bg=self.bg_principal)
        
        # Usar últimas extensões salvas se disponíveis
        if 'ultimas_extensoes' in self.config:
            entrada_padrao = self.config['ultimas_extensoes'].get('entrada', entrada_padrao)
            saida_padrao = self.config['ultimas_extensoes'].get('saida', saida_padrao)
        
        ttk.Label(dialog, text="Extensões", font=("Segoe UI", 11, "bold"), background=self.bg_principal, foreground=self.cor_acento).pack(pady=10)
        
        frame = tk.Frame(dialog, bg=self.bg_principal)
        frame.pack(padx=20, pady=10, fill="both", expand=True)
        
        ttk.Label(frame, text="Extensão de Entrada:", font=("Segoe UI", 10), background=self.bg_principal, foreground=self.fg_texto).pack(anchor="w", pady=(0, 5))
        entrada_var = tk.StringVar(value=entrada_padrao)
        entrada_combo = ttk.Combobox(frame, textvariable=entrada_var, values=["dwg", "rvt", "rfa"], state="readonly", width=30)
        entrada_combo.pack(anchor="w", pady=(0, 15))
        
        ttk.Label(frame, text="Extensão de Saída:", font=("Segoe UI", 10), background=self.bg_principal, foreground=self.fg_texto).pack(anchor="w", pady=(0, 5))
        saida_var = tk.StringVar(value=saida_padrao)
        saida_combo = ttk.Combobox(frame, textvariable=saida_var, values=["ifc", "nwc", "dwg"], state="readonly", width=30)
        saida_combo.pack(anchor="w")
        
        resultado = [None]
        
        def confirmar():
            resultado[0] = {'entrada': entrada_var.get(), 'saida': saida_var.get()}
            
            # Salvar as últimas extensões escolhidas
            if 'ultimas_extensoes' not in self.config:
                self.config['ultimas_extensoes'] = {}
            
            self.config['ultimas_extensoes']['entrada'] = entrada_var.get()
            self.config['ultimas_extensoes']['saida'] = saida_var.get()
            salvar_config(self.config)
            
            dialog.destroy()
        
        btn_frame = tk.Frame(dialog, bg=self.bg_principal)
        btn_frame.pack(pady=10, fill="x", padx=20)
        
        ttk.Button(btn_frame, text="Cancelar", command=dialog.destroy, width=15).pack(side="right", padx=(5, 0))
        ttk.Button(btn_frame, text="✓ OK", command=confirmar, width=15).pack(side="right")
        
        self.wait_window(dialog)
        return resultado[0]

    def _exibir_menu_contexto(self, event):
        """Exibe um menu de contexto ao clicar com botão direito na listbox"""
        idx = self.listbox.nearest(event.y)
        if idx < 0:
            return

        # Se o item clicado não está na seleção atual, seleciona apenas ele
        selecao_atual = set(self.listbox.curselection())
        if idx not in selecao_atual:
            self.listbox.selection_clear(0, "end")
            self.listbox.selection_set(idx)
            self.listbox.activate(idx)
            indices_selecionados = [idx]
        else:
            indices_selecionados = sorted(selecao_atual)

        # Criar menu de contexto
        menu = tk.Menu(self, tearoff=False, bg=self.bg_terciario, fg=self.fg_texto,
                      activebackground=self.cor_acento, activeforeground="#ffffff")

        sessao_ativa = self.parent_app.sessao_atual
        pastas = obter_pastas_sessao(self.config, sessao_ativa)

        indices_validos = [i for i in indices_selecionados if i < len(pastas)]
        if not indices_validos:
            return

        multiplos = len(indices_validos) > 1
        algum_com_saida = any(
            pastas[i].get('pasta_saida') for i in indices_validos
        )
        todos_com_saida = all(
            pastas[i].get('pasta_saida') for i in indices_validos
        )

        if multiplos:
            menu.add_command(
                label=f"⚙️ Definir pasta de saída para {len(indices_validos)} pastas",
                command=lambda idxs=indices_validos: self._definir_pasta_saida(idxs)
            )
            if algum_com_saida:
                menu.add_command(
                    label=f"🗑 Remover pasta de saída das selecionadas",
                    command=lambda idxs=indices_validos: self._limpar_pasta_saida(idxs)
                )
        else:
            pasta = pastas[indices_validos[0]]
            if pasta.get('pasta_saida'):
                menu.add_command(label="🔄 Alterar pasta de saída",
                                command=lambda idxs=indices_validos: self._definir_pasta_saida(idxs))
                menu.add_command(label="🗑 Remover pasta de saída",
                                command=lambda idxs=indices_validos: self._limpar_pasta_saida(idxs))
            else:
                menu.add_command(label="⚙️ Definir pasta de saída",
                                command=lambda idxs=indices_validos: self._definir_pasta_saida(idxs))

            menu.add_separator()
            menu.add_command(label="✏️ Editar extensões",
                            command=self._editar_pasta)
            menu.add_command(label="🗑 Remover pasta",
                            command=self._ao_pressionar_delete_lista)

        # Exibir o menu
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    def _definir_pasta_saida(self, indices):
        """Define uma pasta de saída custom para uma ou mais pastas monitoradas"""
        if isinstance(indices, int):
            indices = [indices]

        sessao_ativa = self.parent_app.sessao_atual
        pastas = obter_pastas_sessao(self.config, sessao_ativa)

        indices_validos = [i for i in indices if 0 <= i < len(pastas)]
        if not indices_validos:
            messagebox.showerror("Erro", "Pasta inválida selecionada!")
            return

        # Usar a primeira pasta como referência para o diálogo
        pasta_ref = pastas[indices_validos[0]]
        if len(indices_validos) == 1:
            titulo = f"Selecione a pasta de saída para:\n{pasta_ref['caminho']}"
        else:
            titulo = f"Selecione a pasta de saída para {len(indices_validos)} pastas selecionadas"

        pasta_saida = filedialog.askdirectory(
            title=titulo,
            initialdir=pasta_ref.get('pasta_saida', pasta_ref['caminho'])
        )

        if not pasta_saida:
            return

        if not os.path.isdir(pasta_saida):
            messagebox.showerror("Erro", "Pasta selecionada não é válida!")
            return

        for i in indices_validos:
            pastas[i]['pasta_saida'] = pasta_saida

        atualizar_pastas_sessao(self.config, sessao_ativa, pastas)
        salvar_config(self.config)
        self.pastas_modificadas = True

        self._atualizar_lista()
        self._ao_selecionar_pasta()
        if len(indices_validos) == 1:
            messagebox.showinfo("Sucesso", f"Pasta de saída definida para:\n{pasta_saida}")
        else:
            messagebox.showinfo("Sucesso", f"Pasta de saída definida para {len(indices_validos)} pastas:\n{pasta_saida}")

    def _limpar_pasta_saida(self, indices):
        """Remove a pasta de saída customizada de uma ou mais pastas"""
        if isinstance(indices, int):
            indices = [indices]

        sessao_ativa = self.parent_app.sessao_atual
        pastas = obter_pastas_sessao(self.config, sessao_ativa)

        indices_validos = [i for i in indices if 0 <= i < len(pastas)]
        if not indices_validos:
            messagebox.showerror("Erro", "Pasta inválida selecionada!")
            return

        if len(indices_validos) == 1:
            msg = "Remover pasta de saída customizada?"
        else:
            msg = f"Remover pasta de saída de {len(indices_validos)} pastas selecionadas?"

        if not messagebox.askyesno("Confirmar", msg):
            return

        for i in indices_validos:
            pastas[i].pop('pasta_saida', None)

        atualizar_pastas_sessao(self.config, sessao_ativa, pastas)
        salvar_config(self.config)
        self.pastas_modificadas = True

        self._atualizar_lista()
        self._ao_selecionar_pasta()
        if len(indices_validos) == 1:
            messagebox.showinfo("Sucesso", "Pasta de saída removida!")
        else:
            messagebox.showinfo("Sucesso", f"Pasta de saída removida de {len(indices_validos)} pastas!")

    def _fechar(self):
        if self.pastas_modificadas:
            self.parent_app.carregar_sessao_ativa()
        self.destroy()
