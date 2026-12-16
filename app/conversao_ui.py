# -*- coding: utf-8 -*-
"""Tela de conferência da conversão de canais entre rádios.

Mostra o resultado: cada canal com a situação (ok, ajustado ou descartado) e o motivo.
Dá para filtrar por situação e, em rádios com zonas, escolher a zona das linhas
selecionadas antes de importar. Os ajustes de nome e potência são feitos depois, na
programação do rádio de destino, e a gravação no rádio é feita só depois da importação.
"""
import tkinter as tk
from tkinter import messagebox, simpledialog, ttk

import conversao as cv
import programacao as pg
import tema

COLUNAS = (
    ("inc", "Importar", 9, "center"),
    ("sit", "Situação", 13, "w"),
    ("onum", "Nº", 5, "center"),
    ("onome", "Nome original", 18, "w"),
    ("orx", "RX (MHz)", 11, "center"),
    ("zona", "Zona", 12, "center"),
    ("dnum", "Nº destino", 12, "center"),
    ("dnome", "Nome no destino", 18, "w"),
    ("dpot", "Potência", 10, "center"),
    ("motivo", "Motivo", 70, "w"),
)
ROTULO_SIT = {cv.OK: "Ok", cv.AJUSTADO: "Ajustado", cv.DESCARTADO: "Descartado"}
COR_SIT = {cv.OK: tema.C["ok"], cv.AJUSTADO: tema.C["aviso"], cv.DESCARTADO: tema.C["erro"]}
FILTROS = [("todos", "Todos")] + [(s, ROTULO_SIT[s]) for s in (cv.OK, cv.AJUSTADO, cv.DESCARTADO)]


class JanelaRevisao(tk.Toplevel):
    """Conferência da importação. `ao_importar` recebe a lista de canais do destino, na ordem, e devolve
    True quando importou (a janela então fecha). `origem_nome` aparece no título da janela."""

    def __init__(self, app, linhas, destino: pg.Perfil, ao_importar=None, origem_nome="",
                 ocupados_atuais=frozenset()):
        raiz = app.raiz
        super().__init__(raiz)
        self.app = app
        self.linhas = linhas
        self.destino = destino
        self.ao_importar = ao_importar
        self.ocupados_atuais = set(ocupados_atuais)
        self.reservados = set(self.ocupados_atuais) if self.ocupados_atuais else set()
        self.manter = tk.BooleanVar(value=bool(self.ocupados_atuais))
        for l in linhas:                      # tudo começa desmarcado: a pessoa escolhe o que importar
            l.incluir = False
        cv.numera(linhas, destino, self.reservados)
        self.title(f"Importar canais para {destino.nome}" + (f"  ·  {origem_nome}" if origem_nome else ""))
        self.transient(raiz)
        larg = min(1560, raiz.winfo_screenwidth() - 40)
        alt = min(840, raiz.winfo_screenheight() - 80)
        self.geometry(f"{larg}x{alt}+{max(0, raiz.winfo_rootx() + (raiz.winfo_width() - larg) // 2)}"
                      f"+{max(0, raiz.winfo_rooty() + 10)}")

        f = ttk.Frame(self, padding=12)
        f.pack(fill="both", expand=True)

        ttk.Label(f, style="Suave.TLabel", wraplength=larg - 60, text=(
            "Confira os canais que serão importados. Depois de importar, você pode fazer os ajustes "
            "na programação e gravar no rádio.")).pack(fill="x")
        self.lbl_resumo = ttk.Label(f, font=getattr(app, "fonte_negrito", "TkDefaultFont"))
        self.lbl_resumo.pack(fill="x", pady=(8, 4))

        self.filtro = tk.StringVar(value="todos")
        barra_filtro = ttk.Frame(f)
        barra_filtro.pack(fill="x", pady=(0, 6))
        self.rotulos_filtro = {}
        for valor, texto in FILTROS:
            cor = COR_SIT.get(valor, tema.C["texto"])
            rb = tk.Radiobutton(barra_filtro, text=texto, value=valor, variable=self.filtro, fg=cor,
                                bg=tema.C["fundo"], activebackground=tema.C["fundo"],
                                selectcolor=tema.C["fundo"], font="TkDefaultFont",
                                command=self.renderiza, cursor="hand2")
            rb.pack(side="left", padx=(0, 18))
            self.rotulos_filtro[valor] = rb

        if self.ocupados_atuais:
            livres = destino.total_canais - len(self.ocupados_atuais)
            sobra = f"{max(livres, 0)} posição livre" if livres == 1 else f"{max(livres, 0)} posições livres"
            ttk.Checkbutton(f, variable=self.manter, command=self.alterna_manter, text=(
                f"Manter os {len(self.ocupados_atuais)} canais atuais do rádio de destino "
                f"(os importados entram só nas {sobra})")).pack(anchor="w", pady=(0, 6))

        barra_inclusao = ttk.Frame(f)
        barra_inclusao.pack(fill="x", pady=(0, 6))
        ttk.Button(barra_inclusao, text="Marcar todos", command=lambda: self.marca_todos(True)).pack(side="left")
        ttk.Button(barra_inclusao, text="Desmarcar todos", command=lambda: self.marca_todos(False)).pack(
            side="left", padx=6)
        ttk.Button(barra_inclusao, text="Incluir selecionadas",
                   command=lambda: self.marca_inclusao(True)).pack(side="left")
        ttk.Button(barra_inclusao, text="Excluir selecionadas",
                   command=lambda: self.marca_inclusao(False)).pack(side="left", padx=6)
        ttk.Label(barra_inclusao, style="Suave.TLabel",
                  text="Clique em ☐ para marcar. Duplo clique no nome do destino edita o nome.").pack(
            side="left", padx=12)

        self.zonas = cv.zonas_do_destino(destino)
        if self.zonas:
            barra_zona = ttk.Frame(f)
            barra_zona.pack(fill="x", pady=(0, 6))
            ttk.Label(barra_zona, text="Zona das linhas selecionadas:").pack(side="left")
            self.escolha_zona = ttk.Combobox(barra_zona, state="readonly", width=16,
                                             values=["Automática"] + [f"Zona {z}" for z in self.zonas])
            self.escolha_zona.current(0)
            self.escolha_zona.pack(side="left", padx=6)
            ttk.Button(barra_zona, text="Aplicar às selecionadas", command=self.aplica_zona).pack(side="left")
            ttk.Label(barra_zona, style="Suave.TLabel",
                      text="Selecione as linhas com Ctrl ou Shift. Automática usa os primeiros números livres.").pack(
                side="left", padx=12)
        else:
            ttk.Label(f, style="Suave.TLabel",
                      text="Este rádio não tem zonas: os canais entram na lista única.").pack(fill="x", pady=(0, 6))

        meio = ttk.Frame(f)
        meio.pack(fill="both", expand=True)
        self.tv = ttk.Treeview(meio, columns=[c for c, *_ in COLUNAS], show="headings", selectmode="extended")
        for c, titulo, largura, ancora in COLUNAS:
            self.tv.heading(c, text=titulo)
            self.tv.column(c, width=app.largura_texto(largura) if hasattr(app, "largura_texto")
                           else largura * 8, anchor=ancora, stretch=c == "motivo")
        rol = ttk.Scrollbar(meio, orient="vertical", command=self.tv.yview)
        self.tv.configure(yscrollcommand=rol.set)
        self.tv.pack(side="left", fill="both", expand=True)
        rol.pack(side="right", fill="y")
        self.tv.tag_configure("zebra", background=tema.C["zebra"])
        for sit, cor in COR_SIT.items():
            self.tv.tag_configure(sit, foreground=cor)
        self.tv.bind("<<TreeviewSelect>>", lambda _e: self._mostra_motivo())
        self.tv.bind("<Button-1>", self._clique)
        self.tv.bind("<Double-1>", self._duplo_clique)

        self.lbl_aviso = ttk.Label(f, foreground=tema.C["erro"], wraplength=larg - 60, text="")
        self.lbl_aviso.pack(fill="x", pady=(6, 0))
        self.lbl_motivo = ttk.Label(f, style="Suave.TLabel", wraplength=larg - 60, text="")
        self.lbl_motivo.pack(fill="x", pady=(6, 0))

        rodape = ttk.Frame(f)
        rodape.pack(fill="x", pady=(12, 0))
        ttk.Button(rodape, text="Cancelar", command=self.destroy).pack(side="right", padx=(6, 0))
        self.bt_importar = tema.botao(rodape, "Importar canais", self.importa, "download", "Gravar.TButton")
        self.bt_importar.pack(side="right")

        self.renderiza()

    # ----- tabela ---------------------------------------------------------
    def _contagem(self):
        cont = {cv.OK: 0, cv.AJUSTADO: 0, cv.DESCARTADO: 0}
        for l in self.linhas:
            cont[l.situacao] += 1
        return cont

    def renderiza(self):
        """Redesenha a tabela com o filtro escolhido."""
        filtro = self.filtro.get()
        self.tv.delete(*self.tv.get_children(""))
        for i, l in enumerate(self.linhas):
            if filtro != "todos" and l.situacao != filtro:
                continue
            d = l.destino
            c = l.canal          # nome e potência que o canal terá, mesmo se não estiver marcado
            if not self.zonas:
                zona_txt = ""
            else:
                zona_txt = f"Zona {l.zona}" if l.zona else "Automática"
            valores = (
                "☑" if l.incluir else "☐",
                f"●  {ROTULO_SIT[l.situacao]}", l.origem.numero, l.origem.nome, f"{l.origem.rx / 1e6:.4f}",
                zona_txt, d.numero if d else "", c.nome if c else "", c.potencia if c else "",
                l.motivos_texto(self.destino.total_canais),
            )
            self.tv.insert("", "end", iid=str(i), values=valores, tags=[l.situacao])
        tema.zebra(self.tv)
        self._atualiza_resumo()
        self._mostra_motivo()

    def _atualiza_resumo(self):
        marcados = len(cv.canais_do_destino(self.linhas))
        livres = max(self.destino.total_canais - len(self.reservados) - marcados, 0)
        self.lbl_resumo.config(text=f"{cv.resumo(self.linhas)}.   Marcados: {marcados}.   "
                                    f"Posições livres: {livres}.")
        cont = self._contagem()
        for valor, texto in FILTROS:
            n = len(self.linhas) if valor == "todos" else cont[valor]
            self.rotulos_filtro[valor].config(text=f"{texto} ({n})")
        pode = marcados > 0 and self.ao_importar is not None
        self.bt_importar.state(["!disabled"] if pode else ["disabled"])

    def _avisa(self, texto=""):
        self.lbl_aviso.config(text=texto)

    def _mostra_motivo(self):
        sel = self.tv.selection()
        if not sel:
            self.lbl_motivo.config(text="")
            return
        l = self.linhas[int(sel[0])]
        texto = l.motivos_texto(self.destino.total_canais) or "Sem ajustes. O canal passa como está."
        self.lbl_motivo.config(text=f"Motivo: {texto}")

    def _renumera(self):
        """Renumera após uma mudança. Se algum marcado não coube no novo espaço, ele é desmarcado e avisado."""
        soltas = cv.sincroniza(self.linhas, self.destino, self.reservados)
        self.renderiza()
        if soltas:
            self._avisa(f"{soltas} canal(is) foram desmarcados porque não couberam no novo espaço.")

    def alterna_manter(self):
        """Liga ou desliga a preservação dos canais atuais e renumera os importados."""
        self.reservados = set(self.ocupados_atuais) if self.manter.get() else set()
        self._renumera()

    def _marca(self, i):
        """Tenta marcar a linha i. Avisa se não cabe ou se está fora das faixas. Devolve True se marcou."""
        if self.linhas[i].canal is None:
            self._avisa("Este canal está fora das faixas do destino e não pode ser importado.")
            return False
        if cv.tenta_marcar(self.linhas, i, self.destino, self.reservados):
            return True
        self._avisa("Não há posição livre para este canal. Desmarque outro canal antes.")
        return False

    def marca_todos(self, marcar):
        """Marca tudo na ordem da origem até acabar o espaço, ou desmarca tudo."""
        self._avisa("")
        if marcar:
            for i in range(len(self.linhas)):
                if not self.linhas[i].incluir:
                    cv.tenta_marcar(self.linhas, i, self.destino, self.reservados)
            if len(cv.canais_do_destino(self.linhas)) >= self.destino.total_canais - len(self.reservados):
                self._avisa("Não há mais posições livres: os demais ficaram desmarcados.")
        else:
            for l in self.linhas:
                l.incluir = False
            cv.numera(self.linhas, self.destino, self.reservados)
        self.renderiza()

    def marca_inclusao(self, incluir):
        """Marca ou desmarca as linhas selecionadas."""
        self._avisa("")
        sel = self.tv.selection()
        if not sel:
            return
        if not incluir:
            for iid in sel:
                self.linhas[int(iid)].incluir = False
            self._renumera()
            return
        falhas = sum(0 if self._marca(int(iid)) else 1 for iid in sel)
        self.renderiza()
        if falhas > 1:
            self._avisa(f"{falhas} canais não couberam: não há posições livres ou estão fora das faixas do destino.")

    def _clique(self, evento):
        """Clique na coluna Importar marca ou desmarca a linha."""
        if self.tv.identify_region(evento.x, evento.y) != "cell" or self.tv.identify_column(evento.x) != "#1":
            return None
        iid = self.tv.identify_row(evento.y)
        if not iid:
            return None
        self._avisa("")
        i = int(iid)
        if self.linhas[i].incluir:
            self.linhas[i].incluir = False
            self._renumera()
        else:
            self._marca(i)
            self.renderiza()
        return "break"

    def _duplo_clique(self, evento):
        """Duplo clique no nome do destino edita o nome da linha."""
        if self.tv.identify_region(evento.x, evento.y) != "cell":
            return
        coluna = self.tv["columns"][int(self.tv.identify_column(evento.x)[1:]) - 1]
        if coluna != "dnome":
            return
        iid = self.tv.identify_row(evento.y)
        if iid:
            self.tv.selection_set(iid)
            self.edita_nome()

    def edita_nome(self):
        """Edita o nome da linha selecionada, dentro do limite do destino. Em branco volta ao automático."""
        sel = self.tv.selection()
        if not sel:
            return
        linha = self.linhas[int(sel[0])]
        if linha.canal is None:
            messagebox.showinfo("Editar nome", "Este canal não cabe nas faixas do destino, então não será importado.",
                                parent=self)
            return
        limite = self.destino.nome_max
        atual = linha.nome_editado or linha.nome_auto
        novo = simpledialog.askstring(
            "Editar nome", f"Nome no destino (até {limite} caracteres, sem acentos).\n"
                           "Deixe em branco para voltar ao nome automático.",
            initialvalue=atual, parent=self)
        if novo is None:
            return
        novo = cv.sem_acento(novo).strip()
        if len(novo) > limite:
            messagebox.showerror("Editar nome", f"O nome tem {len(novo)} caracteres e o limite é {limite}.",
                                 parent=self)
            return
        linha.nome_editado = novo or None
        self._renumera()

    def aplica_zona(self):
        """Põe as linhas selecionadas na zona escolhida (ou na automática) e renumera os canais."""
        sel = self.tv.selection()
        if not sel:
            return
        indice = self.escolha_zona.current()
        zona = None if indice == 0 else self.zonas[indice - 1]
        for iid in sel:
            self.linhas[int(iid)].zona = zona
        self._renumera()

    # ----- saída ----------------------------------------------------------
    def importa(self):
        canais = cv.canais_do_destino(self.linhas)
        if canais and self.ao_importar is not None and self.ao_importar(canais, self.manter.get()):
            self.destroy()
