import os
import io
import time
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext
import customtkinter as ctk
import pandas as pd
import pyperclip
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from webdriver_manager.chrome import ChromeDriverManager
import subprocess
import psutil
from PIL import Image
import tempfile

# ── Tema global ──────────────────────────────────────────────────────────────
ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("green")

VERDE      = "#25D366"   # verde WhatsApp
VERDE_ESC  = "#128C7E"
FUNDO      = "#111B21"   # fundo escuro WhatsApp
PAINEL     = "#1F2C34"
CARD       = "#2A3942"
TEXTO      = "#E9EDEF"
TEXTO_MUDO = "#8696A0"
ERRO       = "#F15C6D"
AVISO      = "#E5C07B"
INFO       = "#56B6C2"

CONTATOS_EXEMPLO = """Nome,Telefone
sandro,(11)93466-5288
Sf,(11)98859-6299"""


class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("Envio WhatsApp · Natura")
        self.geometry("860x720")
        self.minsize(700, 580)
        self.configure(fg_color=FUNDO)

        self.arquivos = []          # lista de caminhos selecionados
        self.driver = None
        self.enviando = False
        self.usar_instancia_existente = tk.BooleanVar(value=True)
        self.tipo_envio = tk.StringVar(value="pdf")   # "pdf" | "imagem" | "documento"
        self.pasta_downloads = os.path.join(os.path.expanduser("~"), "Downloads")

        self._build_ui()

    # ── UI ───────────────────────────────────────────────────────────────────

    def _build_ui(self):
        # Cabeçalho
        header = ctk.CTkFrame(self, fg_color=PAINEL, corner_radius=0, height=56)
        header.pack(fill="x", side="top")
        header.pack_propagate(False)

        ctk.CTkLabel(
            header,
            text="  💬  Envio WhatsApp · Natura",
            font=ctk.CTkFont(family="Segoe UI", size=18, weight="bold"),
            text_color=VERDE,
        ).pack(side="left", padx=20)

        # Notebook com abas
        self.tabs = ctk.CTkTabview(
            self,
            fg_color=PAINEL,
            segmented_button_fg_color=CARD,
            segmented_button_selected_color=VERDE_ESC,
            segmented_button_selected_hover_color=VERDE,
            segmented_button_unselected_color=CARD,
            segmented_button_unselected_hover_color="#344955",
            text_color=TEXTO,
            corner_radius=12,
        )
        self.tabs.pack(fill="both", expand=True, padx=14, pady=(10, 14))

        self.tabs.add("👥  Contatos")
        self.tabs.add("✉️  Mensagem")
        self.tabs.add("🚀  Executar")

        self._build_aba_contatos(self.tabs.tab("👥  Contatos"))
        self._build_aba_mensagem(self.tabs.tab("✉️  Mensagem"))
        self._build_aba_executar(self.tabs.tab("🚀  Executar"))

    # ── Aba Contatos ─────────────────────────────────────────────────────────

    def _build_aba_contatos(self, aba):
        ctk.CTkLabel(
            aba,
            text="Cole os contatos em formato CSV  (Nome,Telefone):",
            font=ctk.CTkFont(size=12),
            text_color=TEXTO_MUDO,
        ).pack(anchor="w", padx=4, pady=(8, 2))

        self.txt_contatos = tk.Text(
            aba,
            font=("Consolas", 10),
            bg=CARD, fg=TEXTO,
            insertbackground=VERDE,
            relief="flat",
            bd=0,
            padx=10, pady=8,
        )
        self.txt_contatos.pack(fill="both", expand=True, padx=4, pady=4)
        self.txt_contatos.insert("1.0", CONTATOS_EXEMPLO)

        frame_btn = ctk.CTkFrame(aba, fg_color="transparent")
        frame_btn.pack(fill="x", padx=4, pady=6)

        ctk.CTkButton(
            frame_btn,
            text="📂  Importar CSV",
            command=self._importar_csv,
            fg_color=VERDE_ESC,
            hover_color=VERDE,
            width=140,
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            frame_btn,
            text="🗑  Limpar",
            command=lambda: self.txt_contatos.delete("1.0", "end"),
            fg_color=CARD,
            hover_color="#3D5260",
            width=100,
        ).pack(side="left")

    # ── Aba Mensagem ─────────────────────────────────────────────────────────

    def _build_aba_mensagem(self, aba):
        # Checkbox instância existente
        self.chk_instancia = ctk.CTkCheckBox(
            aba,
            text="Usar instância do WhatsApp já aberta no navegador  (recomendado)",
            variable=self.usar_instancia_existente,
            checkmark_color=FUNDO,
            fg_color=VERDE,
            hover_color=VERDE_ESC,
            font=ctk.CTkFont(size=12),
            text_color=TEXTO,
        )
        self.chk_instancia.pack(anchor="w", padx=4, pady=(8, 6))

        ctk.CTkLabel(
            aba,
            text="Texto da mensagem  (use {nome} para personalizar):",
            font=ctk.CTkFont(size=12),
            text_color=TEXTO_MUDO,
        ).pack(anchor="w", padx=4, pady=(0, 2))

        self.txt_msg = tk.Text(
            aba,
            font=("Segoe UI", 11),
            bg=CARD, fg=TEXTO,
            insertbackground=VERDE,
            relief="flat",
            bd=0,
            padx=10, pady=8,
            wrap="word",
            height=8,
        )
        self.txt_msg.pack(fill="both", expand=True, padx=4, pady=4)
        self.txt_msg.insert(
            "1.0",
            "Olá {nome}, ative agora seu cadastro com esse kit com 6 batons, por apenas R$67.77\n\nGanhe um brinde 🎁",
        )

        # Separador visual
        ctk.CTkFrame(aba, fg_color=CARD, height=2, corner_radius=2).pack(
            fill="x", padx=4, pady=10
        )

        # ── Card: opções de envio de imagem ──────────────────────────────────
        card_opcoes = ctk.CTkFrame(aba, fg_color=CARD, corner_radius=10)
        card_opcoes.pack(fill="x", padx=4, pady=(0, 6))

        ctk.CTkLabel(
            card_opcoes,
            text="Opções de envio para imagens",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color=TEXTO,
        ).pack(anchor="w", padx=12, pady=(10, 4))

        ctk.CTkRadioButton(
            card_opcoes,
            text="🟢  Converter imagem para PDF antes de enviar  (100% sem sticker)",
            variable=self.tipo_envio,
            value="pdf",
            fg_color=VERDE,
            hover_color=VERDE_ESC,
            text_color=TEXTO,
            font=ctk.CTkFont(size=12, weight="bold"),
        ).pack(anchor="w", padx=12, pady=(4, 2))

        ctk.CTkRadioButton(
            card_opcoes,
            text="📄  Enviar como Documento (via WhatsApp Web)",
            variable=self.tipo_envio,
            value="documento",
            fg_color=VERDE,
            hover_color=VERDE_ESC,
            text_color=TEXTO,
        ).pack(anchor="w", padx=12, pady=2)

        ctk.CTkRadioButton(
            card_opcoes,
            text="🖼️  Enviar como Imagem  ⚠️  (pode virar sticker)",
            variable=self.tipo_envio,
            value="imagem",
            fg_color=VERDE,
            hover_color=VERDE_ESC,
            text_color=TEXTO_MUDO,
        ).pack(anchor="w", padx=12, pady=(2, 10))

        # ── Card: lista de arquivos ───────────────────────────────────────────
        card_arq = ctk.CTkFrame(aba, fg_color=CARD, corner_radius=10)
        card_arq.pack(fill="x", padx=4, pady=(0, 8))

        ctk.CTkLabel(
            card_arq,
            text="Arquivos para envio  (imagens e/ou PDFs)",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color=TEXTO,
        ).pack(anchor="w", padx=12, pady=(10, 4))

        # Listbox de arquivos
        list_frame = ctk.CTkFrame(card_arq, fg_color=FUNDO, corner_radius=6)
        list_frame.pack(fill="x", padx=12, pady=(0, 6))

        self.lb_arquivos = tk.Listbox(
            list_frame,
            font=("Consolas", 9),
            bg=FUNDO, fg=TEXTO,
            selectbackground=VERDE_ESC,
            selectforeground=TEXTO,
            relief="flat", bd=0,
            height=4,
            activestyle="none",
        )
        sb_arq = tk.Scrollbar(list_frame, orient="vertical", command=self.lb_arquivos.yview)
        self.lb_arquivos.configure(yscrollcommand=sb_arq.set)
        self.lb_arquivos.pack(side="left", fill="both", expand=True, padx=(6, 0), pady=4)
        sb_arq.pack(side="right", fill="y", pady=4)

        # Botões de gerenciamento de arquivos
        frame_btns_arq = ctk.CTkFrame(card_arq, fg_color="transparent")
        frame_btns_arq.pack(fill="x", padx=12, pady=(0, 10))

        ctk.CTkButton(
            frame_btns_arq,
            text="📷  Imagens",
            command=self._adicionar_imagens,
            fg_color=VERDE_ESC,
            hover_color=VERDE,
            width=110,
        ).pack(side="left", padx=(0, 6))

        ctk.CTkButton(
            frame_btns_arq,
            text="📄  PDFs",
            command=self._adicionar_pdfs,
            fg_color=VERDE_ESC,
            hover_color=VERDE,
            width=90,
        ).pack(side="left", padx=(0, 6))

        ctk.CTkButton(
            frame_btns_arq,
            text="🗑  Remover",
            command=self._remover_arquivo,
            fg_color=CARD,
            hover_color="#3D5260",
            width=100,
        ).pack(side="left", padx=(0, 6))

        ctk.CTkButton(
            frame_btns_arq,
            text="✕  Limpar",
            command=self._limpar_arquivos,
            fg_color=CARD,
            hover_color="#3D5260",
            width=90,
        ).pack(side="left")

    # ── Aba Executar ─────────────────────────────────────────────────────────

    def _build_aba_executar(self, aba):
        frame_topo = ctk.CTkFrame(aba, fg_color="transparent")
        frame_topo.pack(fill="x", padx=4, pady=(8, 6))

        self.btn_iniciar = ctk.CTkButton(
            frame_topo,
            text="▶  Iniciar Envios",
            command=self._iniciar,
            fg_color=VERDE,
            hover_color=VERDE_ESC,
            font=ctk.CTkFont(size=13, weight="bold"),
            width=150,
            height=36,
        )
        self.btn_iniciar.pack(side="left", padx=(0, 8))

        self.btn_parar = ctk.CTkButton(
            frame_topo,
            text="⏹  Parar",
            command=self._parar,
            fg_color="#C0392B",
            hover_color="#922B21",
            state="disabled",
            width=110,
            height=36,
        )
        self.btn_parar.pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            frame_topo,
            text="🔄  Chrome Debug",
            command=self._abrir_chrome_debug,
            fg_color=CARD,
            hover_color="#3D5260",
            width=140,
            height=36,
        ).pack(side="left")

        # Barra de progresso
        self.progresso = ctk.CTkProgressBar(
            aba,
            fg_color=CARD,
            progress_color=VERDE,
            height=10,
            corner_radius=5,
        )
        self.progresso.set(0)
        self.progresso.pack(fill="x", padx=4, pady=(0, 8))

        self._progresso_max = 1
        self._progresso_val = 0

        ctk.CTkLabel(
            aba,
            text="Log de envios:",
            font=ctk.CTkFont(size=11),
            text_color=TEXTO_MUDO,
        ).pack(anchor="w", padx=4)

        self.txt_log = tk.Text(
            aba,
            font=("Consolas", 9),
            bg="#0D1418", fg=TEXTO,
            relief="flat", bd=0,
            padx=10, pady=8,
            state="disabled",
        )
        self.txt_log.pack(fill="both", expand=True, padx=4, pady=(2, 4))

        self.txt_log.tag_config("ok",    foreground=VERDE)
        self.txt_log.tag_config("erro",  foreground=ERRO)
        self.txt_log.tag_config("info",  foreground=INFO)
        self.txt_log.tag_config("aviso", foreground=AVISO)

    # ── Helpers ──────────────────────────────────────────────────────────────

    def _log(self, msg, tag="info"):
        self.txt_log.configure(state="normal")
        self.txt_log.insert("end", msg + "\n", tag)
        self.txt_log.see("end")
        self.txt_log.configure(state="disabled")

    def _progresso_step(self):
        self._progresso_val += 1
        self.progresso.set(self._progresso_val / self._progresso_max)

    def _importar_csv(self):
        path = filedialog.askopenfilename(filetypes=[("CSV", "*.csv"), ("Todos", "*.*")])
        if path:
            with open(path, encoding="utf-8-sig") as f:
                conteudo = f.read()
            self.txt_contatos.delete("1.0", "end")
            self.txt_contatos.insert("1.0", conteudo)

    def _converter_para_pdf(self, caminho_imagem):
        """Converte JPG/PNG para PDF temporário. Retorna o caminho do PDF."""
        img = Image.open(caminho_imagem).convert("RGB")
        tmp = tempfile.NamedTemporaryFile(suffix=".pdf", delete=False)
        tmp.close()
        img.save(tmp.name, "PDF", resolution=150)
        return tmp.name

    def _adicionar_imagens(self):
        paths = filedialog.askopenfilenames(
            title="Selecione imagens",
            filetypes=[("Imagens", "*.jpg *.jpeg *.png"), ("Todos", "*.*")],
        )
        adicionados = 0
        for p in paths:
            if p not in self.arquivos:
                self.arquivos.append(p)
                self.lb_arquivos.insert("end", os.path.basename(p))
                adicionados += 1
        if adicionados:
            self._log(f"🖼️  {adicionados} imagem(ns) adicionada(s)", "aviso")

    def _adicionar_pdfs(self):
        paths = filedialog.askopenfilenames(
            title="Selecione PDFs",
            filetypes=[("PDF", "*.pdf"), ("Todos", "*.*")],
        )
        adicionados = 0
        for p in paths:
            if p not in self.arquivos:
                self.arquivos.append(p)
                self.lb_arquivos.insert("end", os.path.basename(p))
                adicionados += 1
        if adicionados:
            self._log(f"📄  {adicionados} PDF(s) adicionado(s)", "aviso")

    def _remover_arquivo(self):
        sel = self.lb_arquivos.curselection()
        if sel:
            idx = sel[0]
            nome = self.lb_arquivos.get(idx)
            self.lb_arquivos.delete(idx)
            self.arquivos.pop(idx)
            self._log(f"Removido: {nome}", "aviso")

    def _limpar_arquivos(self):
        self.lb_arquivos.delete(0, "end")
        self.arquivos.clear()
        self._log("Lista de arquivos limpa.", "aviso")

    def _abrir_chrome_debug(self):
        try:
            for proc in psutil.process_iter(["pid", "name", "cmdline"]):
                try:
                    if proc.info["name"] and "chrome.exe" in proc.info["name"].lower():
                        if "--remote-debugging-port=9222" in " ".join(proc.info["cmdline"] or []):
                            self._log("Chrome com debug já está em execução!", "ok")
                            messagebox.showinfo("Info", "Chrome com debug já está em execução!\n\nAcesse: http://localhost:9222")
                            return
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    pass

            chrome_paths = [
                r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
                os.path.join(os.environ.get("LOCALAPPDATA", ""), "Google", "Chrome", "Application", "chrome.exe"),
            ]
            chrome_path = next((p for p in chrome_paths if os.path.exists(p)), None)

            if not chrome_path:
                self._log("Chrome não encontrado!", "erro")
                messagebox.showerror("Erro", "Google Chrome não encontrado!\nVerifique se está instalado.")
                return

            profile_dir = "C:\\ChromeDebugProfile"
            os.makedirs(profile_dir, exist_ok=True)

            subprocess.Popen(
                [chrome_path, "--remote-debugging-port=9222", f"--user-data-dir={profile_dir}", "https://web.whatsapp.com"],
                shell=True,
            )
            self._log("Chrome aberto com debug na porta 9222!", "ok")
            time.sleep(3)
            messagebox.showinfo(
                "Chrome com Debug",
                "Chrome aberto!\n\n1. Faça login no WhatsApp Web\n2. Clique em 'Iniciar Envios'",
            )
        except Exception as e:
            self._log(f"Erro ao abrir Chrome: {e}", "erro")
            messagebox.showerror("Erro", str(e))

    # ── Lógica principal ─────────────────────────────────────────────────────

    def _iniciar(self):
        csv_texto = self.txt_contatos.get("1.0", "end").strip()
        mensagem_template = self.txt_msg.get("1.0", "end").strip()
        arquivos = list(self.arquivos)  # cópia da lista atual

        if not csv_texto:
            messagebox.showerror("Erro", "Adicione pelo menos um contato.")
            return
        if not mensagem_template:
            messagebox.showerror("Erro", "Digite a mensagem a enviar.")
            return
        for arq in arquivos:
            if not os.path.exists(arq):
                messagebox.showerror("Erro", f"Arquivo não encontrado:\n{arq}")
                return

        try:
            df = pd.read_csv(io.StringIO(csv_texto))
            if "Nome" not in df.columns or "Telefone" not in df.columns:
                raise ValueError("Colunas 'Nome' e 'Telefone' não encontradas.")
        except Exception as e:
            messagebox.showerror("Erro nos contatos", str(e))
            return

        self.enviando = True
        self.btn_iniciar.configure(state="disabled")
        self.btn_parar.configure(state="normal")

        self._progresso_max = len(df)
        self._progresso_val = 0
        self.progresso.set(0)

        self.txt_log.configure(state="normal")
        self.txt_log.delete("1.0", "end")
        self.txt_log.configure(state="disabled")

        threading.Thread(target=self._executar, args=(df, mensagem_template, arquivos), daemon=True).start()

    def _parar(self):
        self.enviando = False
        self._log("⏹ Envio interrompido pelo usuário.", "aviso")
        self.btn_parar.configure(state="disabled")
        self.btn_iniciar.configure(state="normal")

    def _conectar_whatsapp(self):
        if self.usar_instancia_existente.get():
            self._log("Conectando à instância existente do Chrome...", "info")
            try:
                options = Options()
                options.add_experimental_option("debuggerAddress", "127.0.0.1:9222")
                options.add_argument("--disable-gpu")
                options.add_argument("--no-sandbox")
                options.add_argument("--disable-dev-shm-usage")
                self.driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)
                self._log("Conectado à instância existente!", "ok")
                return True
            except Exception as e:
                self._log(f"Não foi possível conectar: {e}", "erro")
                self._log("Clique em 'Chrome Debug' primeiro.", "aviso")
                return False
        return self._iniciar_novo_chrome()

    def _iniciar_novo_chrome(self):
        try:
            options = Options()
            options.add_argument("--start-maximized")
            options.add_argument("--disable-blink-features=AutomationControlled")
            options.add_argument("--disable-gpu")
            options.add_argument("--no-sandbox")
            options.add_argument("--disable-dev-shm-usage")
            options.add_argument("--remote-debugging-port=9222")

            profile_dir = "C:\\ChromeWhatsAppProfile"
            os.makedirs(profile_dir, exist_ok=True)
            options.add_argument(f"--user-data-dir={profile_dir}")

            options.add_experimental_option("prefs", {
                "profile.default_content_setting_values.notifications": 2,
            })

            chrome_paths = [
                r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
            ]
            chrome_path = next((p for p in chrome_paths if os.path.exists(p)), None)
            if chrome_path:
                options.binary_location = chrome_path

            self.driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)
            self._log("Nova instância do Chrome iniciada!", "ok")
            self.driver.get("https://web.whatsapp.com")
            self._log("Escaneie o QR Code no navegador.", "aviso")

            continuar = threading.Event()
            self.after(0, lambda: self._aguardar_qr(continuar))
            continuar.wait()

            if not self.enviando:
                return False

            self._log("Aguardando carregamento do WhatsApp...", "info")
            wait = WebDriverWait(self.driver, 60)
            try:
                wait.until(EC.presence_of_element_located((By.XPATH, "//div[@data-testid='chat-list']")))
                self._log("WhatsApp carregado!", "ok")
            except Exception:
                self._log("Continuando sem confirmação de carregamento...", "aviso")

            return True
        except Exception as e:
            self._log(f"Erro ao iniciar Chrome: {e}", "erro")
            return False

    def _enviar_arquivo_como_documento(self, arquivo, nome, numero_formatado):
        """Reabre a conversa, clica no botão de anexo (encontrado pelo DOM relativo
        ao campo de texto) e envia o arquivo como documento.
        """
        try:
            self._log(f"  → Enviando como documento para evitar sticker...", "info")
            arquivo_abs = os.path.abspath(arquivo)

            # Reabre a conversa — após enviar o texto via send?phone=... o WhatsApp
            # desmonta o painel de conversa e volta ao chatlist.
            self.driver.get(f"https://web.whatsapp.com/send?phone={numero_formatado}&text=")
            time.sleep(4)

            # Aguarda o campo de texto ficar disponível
            wait_local = WebDriverWait(self.driver, 30)
            campo = wait_local.until(EC.presence_of_element_located((
                By.XPATH,
                "//div[@contenteditable='true' and "
                "(@data-tab='10' or contains(@aria-label,'Digite uma mensagem'))]",
            )))
            time.sleep(1.5)
            campo.click()
            time.sleep(1)

            # Encontra o botão de anexo navegando pelo DOM a partir do campo de texto.
            # querySelector feito dentro do JS — evita StaleElementReferenceException.
            # Não pressionamos Escape aqui pois fecha a conversa no WhatsApp Web.
            clicou = self.driver.execute_script("""
                var compose = document.querySelector(
                    '[data-tab="10"][contenteditable="true"], ' +
                    'div[contenteditable="true"][aria-label], ' +
                    'div[contenteditable="true"]'
                );
                if (!compose) return '__NO_COMPOSE__';
                var allIcons = [];
                var allBtns  = [];
                var node = compose;
                for (var i = 0; i < 12; i++) {
                    node = node.parentElement;
                    if (!node) break;
                    var spans = node.querySelectorAll('span[data-icon]');
                    for (var j = 0; j < spans.length; j++) {
                        var ic = (spans[j].getAttribute('data-icon') || '').toLowerCase();
                        allIcons.push(ic);
                        if (ic.includes('attach') || ic.includes('clip') || ic.includes('plus')) {
                            spans[j].click();
                            return 'icon:' + ic;
                        }
                    }
                    var btns = node.querySelectorAll('button');
                    for (var k = 0; k < btns.length; k++) {
                        var al = (btns[k].getAttribute('aria-label') || '').toLowerCase();
                        allBtns.push(al || '?');
                        if (al.includes('attach') || al.includes('clip') || al.includes('anexar')) {
                            btns[k].click();
                            return 'aria:' + al;
                        }
                    }
                }
                return '__NOT_FOUND__ icons=[' + allIcons.join(',') + '] btns=[' + allBtns.join(',') + ']';
            """)

            if not clicou or clicou.startswith('__'):
                self._log(f"  ⚠ Botão de anexo não encontrado: {clicou}", "aviso")
                return False

            self._log(f"  → Menu aberto ({clicou}), procurando opção Documento...", "info")
            time.sleep(1.5)

            # Clica na opção "Documento" do submenu para que o input correto apareça.
            # O plus-rounded abre o menu de anexo; dentro dele há "Documento"/"Document".
            clicou_doc = self.driver.execute_script("""
                var termos = ['document', 'documento', 'documents', 'docs'];

                // Tenta por texto em qualquer elemento folha visível
                var all = document.querySelectorAll('*');
                for (var i = 0; i < all.length; i++) {
                    var el = all[i];
                    if (el.children.length > 2) continue;
                    var txt = (el.innerText || el.textContent || '').trim().toLowerCase();
                    for (var t = 0; t < termos.length; t++) {
                        if (txt === termos[t]) {
                            el.click();
                            return 'text:' + txt;
                        }
                    }
                }

                // Tenta por ícone de documento
                var icons = document.querySelectorAll('span[data-icon]');
                for (var j = 0; j < icons.length; j++) {
                    var ic = (icons[j].getAttribute('data-icon') || '').toLowerCase();
                    if (ic.includes('doc')) {
                        icons[j].click();
                        return 'icon:' + ic;
                    }
                }
                return null;
            """)
            self._log(f"  → Opção documento: {clicou_doc}", "info")
            time.sleep(1.5)

            # Agora o input de documento deve estar no DOM
            # Aguarda aparecer 2+ inputs (foto + documento) ou apenas o de documento
            try:
                WebDriverWait(self.driver, 10).until(
                    lambda d: len(d.find_elements(By.XPATH, "//input[@type='file']")) > 0
                )
            except Exception:
                self._log(f"  ⚠ Inputs não apareceram para {nome}", "aviso")
                return False

            inputs = self.driver.find_elements(By.XPATH, "//input[@type='file']")
            self._log(f"  → {len(inputs)} input(s) no DOM", "info")

            # Escolhe o input sem "image"/"video" no accept → é o de documentos
            input_doc = None
            for inp in inputs:
                accept = (inp.get_attribute("accept") or "").lower()
                if "image" not in accept and "video" not in accept:
                    input_doc = inp
                    break

            # Fallback: tenta inputs[0] e inputs[-1], loga accept de todos
            if input_doc is None:
                for i, inp in enumerate(inputs):
                    self._log(f"  [DEBUG] input[{i}] accept='{inp.get_attribute('accept')}'", "aviso")
                input_doc = inputs[0] if inputs else None

            if input_doc is None:
                self._log(f"  ⚠ Nenhum input de documento encontrado para {nome}", "aviso")
                return False

            # Torna o input interagível e envia o caminho
            self.driver.execute_script(
                "arguments[0].style.cssText='display:block!important;"
                "visibility:visible!important;opacity:1!important;"
                "position:fixed;top:0;left:0;width:1px;height:1px;';",
                input_doc,
            )
            time.sleep(0.3)
            input_doc.send_keys(arquivo_abs)
            self._log(f"  → Arquivo selecionado para {nome}", "info")
            time.sleep(5)

            # Confirma envio
            try:
                btn_enviar = WebDriverWait(self.driver, 15).until(EC.element_to_be_clickable((
                    By.XPATH, "//span[@data-testid='send'] | //div[@data-testid='send']"
                )))
                self.driver.execute_script("arguments[0].click();", btn_enviar)
                self._log(f"  → Documento enviado para {nome}", "ok")
            except Exception:
                ActionChains(self.driver).send_keys(Keys.ENTER).perform()
                self._log(f"  → Documento enviado (Enter) para {nome}", "ok")

            time.sleep(6)
            return True

        except Exception as e:
            self._log(f"  ⚠ Erro ao enviar documento [{type(e).__name__}]: {e}", "aviso")
            return False

    def _executar(self, df, mensagem_template, arquivos):
        if not self._conectar_whatsapp():
            self._finalizar()
            return

        wait = WebDriverWait(self.driver, 30)
        total = len(df)
        tipo_envio = self.tipo_envio.get()

        # Pré-processa cada arquivo: converte imagens para PDF se necessário
        arquivos_envio = []
        pdfs_temp = []
        for arq in arquivos:
            ext = os.path.splitext(arq)[1].lower()
            eh_imagem = ext in (".jpg", ".jpeg", ".png")
            if eh_imagem and tipo_envio == "pdf":
                try:
                    pdf_temp = self._converter_para_pdf(arq)
                    arquivos_envio.append(pdf_temp)
                    pdfs_temp.append(pdf_temp)
                    self._log(f"🖼→📄 {os.path.basename(arq)} convertida para PDF", "ok")
                except Exception as e:
                    self._log(f"⚠ Falha ao converter {os.path.basename(arq)}: {e} — enviando original", "aviso")
                    arquivos_envio.append(arq)
            else:
                arquivos_envio.append(arq)
                if eh_imagem:
                    self._log(f"📌 Imagem detectada ({os.path.basename(arq)}), modo: {tipo_envio}", "aviso")

        if arquivos_envio:
            self._log(f"📦 {len(arquivos_envio)} arquivo(s) serão enviados por contato.", "info")

        try:
          for index, linha in df.iterrows():
            if not self.enviando:
                break

            nome = linha["Nome"]
            telefone_cru = str(linha["Telefone"])
            numeros = "".join(c for c in telefone_cru if c.isdigit())

            if len(numeros) < 10:
                self._log(f"Pulado (número inválido): {nome}", "aviso")
                self.after(0, self._progresso_step)
                continue

            numero_formatado = f"55{numeros}" if not numeros.startswith("55") else numeros
            self._log(f"Processando: {nome} ({numero_formatado})...", "info")

            try:
                self.driver.get(f"https://web.whatsapp.com/send?phone={numero_formatado}&text=")
                time.sleep(4)

                campo = wait.until(EC.presence_of_element_located((
                    By.XPATH,
                    "//div[@contenteditable='true' and (@data-tab='10' or contains(@aria-label, 'Digite uma mensagem'))]",
                )))
                time.sleep(2)
                campo.click()
                time.sleep(1)

                mensagem_personalizada = mensagem_template.replace("{nome}", nome)
                pyperclip.copy(mensagem_personalizada)
                actions = ActionChains(self.driver)
                actions.key_down(Keys.CONTROL).send_keys("v").key_up(Keys.CONTROL).perform()
                time.sleep(2)
                actions.send_keys(Keys.ENTER).perform()
                self._log(f"  → Texto enviado para {nome}", "info")
                time.sleep(3)

                if arquivos_envio and self.enviando:
                    for i, arq_envio in enumerate(arquivos_envio, 1):
                        if not self.enviando:
                            break
                        self._log(f"  → Enviando arquivo {i}/{len(arquivos_envio)}: {os.path.basename(arq_envio)}", "info")
                        self._enviar_arquivo_como_documento(arq_envio, nome, numero_formatado)
                else:
                    time.sleep(3)

                self._log(f"✔ SUCESSO: {nome}", "ok")

            except Exception as error:
                self._log(f"✘ Falha: {nome} — {error}", "erro")
                try:
                    screenshot_path = os.path.join(self.pasta_downloads, f"erro_{nome}.png")
                    self.driver.save_screenshot(screenshot_path)
                    self._log(f"  → Screenshot: {screenshot_path}", "aviso")
                except Exception:
                    pass
                time.sleep(5)

            self.after(0, self._progresso_step)

        finally:
            for pdf_temp in pdfs_temp:
                if os.path.exists(pdf_temp):
                    try:
                        os.remove(pdf_temp)
                    except Exception:
                        pass

        self._log(f"\nDisparos encerrados! ({index + 1}/{total} processados)", "ok")
        self._finalizar()

    def _aguardar_qr(self, evento):
        resposta = messagebox.askokcancel(
            "WhatsApp Web",
            "Escaneie o QR Code no navegador Chrome que foi aberto.\n\n"
            "Aguarde o WhatsApp carregar COMPLETAMENTE todas as conversas,\n"
            "depois clique em OK para iniciar os envios.\n\n"
            "Clique em Cancelar para abortar.",
        )
        if not resposta:
            self.enviando = False
        evento.set()

    def _finalizar(self):
        if self.driver:
            try:
                self.driver.quit()
            except Exception:
                pass
            self.driver = None
        self.enviando = False
        self.after(0, lambda: self.btn_iniciar.configure(state="normal"))
        self.after(0, lambda: self.btn_parar.configure(state="disabled"))


if __name__ == "__main__":
    app = App()
    app.mainloop()
