import os
import io
import time
import threading
import tkinter as tk
from tkinter import ttk, filedialog, scrolledtext, messagebox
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
import shutil
from PIL import Image
import tempfile

CONTATOS_EXEMPLO = """Nome,Telefone
sandro,(11)93466-5288
Sf,(11)98859-6299"""


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Envio WhatsApp - Natura")
        self.geometry("820x700")
        self.resizable(True, True)
        self.configure(bg="#f0f0f0")
        self.caminho_arquivo = tk.StringVar()
        self.driver = None
        self.enviando = False
        self.usar_instancia_existente = tk.BooleanVar(value=True)
        self.pasta_downloads = os.path.join(os.path.expanduser("~"), "Downloads")
        self.tipo_envio = tk.StringVar(value="documento")  # Alterado para "documento" como padrão
        self._build_ui()

    def _build_ui(self):
        nb = ttk.Notebook(self)
        nb.pack(fill="both", expand=True, padx=10, pady=10)

        # --- Aba 1: Contatos ---
        aba_contatos = ttk.Frame(nb)
        nb.add(aba_contatos, text="  Contatos  ")

        ttk.Label(aba_contatos, text="Cole aqui os contatos no formato CSV (Nome,Telefone):").pack(anchor="w", padx=8, pady=(8, 2))
        self.txt_contatos = scrolledtext.ScrolledText(aba_contatos, height=20, font=("Consolas", 10))
        self.txt_contatos.pack(fill="both", expand=True, padx=8, pady=4)
        self.txt_contatos.insert("1.0", CONTATOS_EXEMPLO)

        frame_btn_contatos = ttk.Frame(aba_contatos)
        frame_btn_contatos.pack(fill="x", padx=8, pady=4)
        ttk.Button(frame_btn_contatos, text="Importar CSV...", command=self._importar_csv).pack(side="left", padx=4)
        ttk.Button(frame_btn_contatos, text="Limpar", command=lambda: self.txt_contatos.delete("1.0", "end")).pack(side="left")

        # --- Aba 2: Mensagem e Arquivo ---
        aba_msg = ttk.Frame(nb)
        nb.add(aba_msg, text="  Mensagem  ")

        # Checkbox para usar instância existente
        ttk.Checkbutton(aba_msg, text="Usar instância do WhatsApp já aberta no navegador (recomendado)", 
                       variable=self.usar_instancia_existente).pack(anchor="w", padx=8, pady=(8, 2))
        
        ttk.Label(aba_msg, text="Texto da mensagem (use {nome} para personalizar):").pack(anchor="w", padx=8, pady=(2, 2))
        self.txt_msg = scrolledtext.ScrolledText(aba_msg, height=10, font=("Arial", 11), wrap="word")
        self.txt_msg.pack(fill="both", expand=True, padx=8, pady=4)
        self.txt_msg.insert("1.0", "Olá {nome}, ative agora seu cadastro com esse kit com 6 batons, por apenas R$67.77\n\nGanhe um brinde 🎁")

        ttk.Separator(aba_msg).pack(fill="x", padx=8, pady=6)

        # Frame para opções de arquivo
        frame_opcoes_arquivo = ttk.LabelFrame(aba_msg, text="Opções de Envio de Arquivo")
        frame_opcoes_arquivo.pack(fill="x", padx=8, pady=4)

        # Radio buttons para tipo de envio
        ttk.Radiobutton(frame_opcoes_arquivo, text="Enviar como Documento (recomendado para não virar sticker)", 
                       variable=self.tipo_envio, value="documento").pack(anchor="w", padx=8, pady=2)
        ttk.Radiobutton(frame_opcoes_arquivo, text="Enviar como Imagem (pode virar sticker)", 
                       variable=self.tipo_envio, value="imagem").pack(anchor="w", padx=8, pady=2)
        
        ttk.Label(frame_opcoes_arquivo, text="⚠️ Para evitar que a imagem vire sticker, selecione 'Documento'",
                 foreground="red").pack(anchor="w", padx=8, pady=2)

        ttk.Label(aba_msg, text="Arquivo para envio:").pack(anchor="w", padx=8, pady=(8, 2))
        frame_arquivo = ttk.Frame(aba_msg)
        frame_arquivo.pack(fill="x", padx=8, pady=4)
        ttk.Entry(frame_arquivo, textvariable=self.caminho_arquivo, width=60).pack(side="left", expand=True, fill="x")
        ttk.Button(frame_arquivo, text="Selecionar...", command=self._selecionar_arquivo).pack(side="left", padx=(6, 0))

        # --- Aba 3: Execução ---
        aba_exec = ttk.Frame(nb)
        nb.add(aba_exec, text="  Executar  ")

        frame_topo = ttk.Frame(aba_exec)
        frame_topo.pack(fill="x", padx=8, pady=8)

        self.btn_iniciar = ttk.Button(frame_topo, text="▶  Iniciar Envios", command=self._iniciar)
        self.btn_iniciar.pack(side="left", padx=4)
        self.btn_parar = ttk.Button(frame_topo, text="⏹  Parar", command=self._parar, state="disabled")
        self.btn_parar.pack(side="left", padx=4)
        
        ttk.Button(frame_topo, text="🔄 Abrir Chrome com Debug", command=self._abrir_chrome_debug).pack(side="left", padx=4)

        self.progresso = ttk.Progressbar(aba_exec, mode="determinate")
        self.progresso.pack(fill="x", padx=8, pady=(0, 6))

        ttk.Label(aba_exec, text="Log de envios:").pack(anchor="w", padx=8)
        self.txt_log = scrolledtext.ScrolledText(aba_exec, height=22, font=("Consolas", 9), state="disabled", bg="#1e1e1e", fg="#d4d4d4")
        self.txt_log.pack(fill="both", expand=True, padx=8, pady=(2, 8))

        # Tags de cor no log
        self.txt_log.tag_config("ok", foreground="#6fcf97")
        self.txt_log.tag_config("erro", foreground="#eb5757")
        self.txt_log.tag_config("info", foreground="#56b6c2")
        self.txt_log.tag_config("aviso", foreground="#e5c07b")

    # ------------------------------------------------------------------ helpers

    def _log(self, msg, tag="info"):
        self.txt_log.configure(state="normal")
        self.txt_log.insert("end", msg + "\n", tag)
        self.txt_log.see("end")
        self.txt_log.configure(state="disabled")

    def _importar_csv(self):
        path = filedialog.askopenfilename(filetypes=[("CSV", "*.csv"), ("Todos", "*.*")])
        if path:
            with open(path, encoding="utf-8-sig") as f:
                conteudo = f.read()
            self.txt_contatos.delete("1.0", "end")
            self.txt_contatos.insert("1.0", conteudo)

    def _selecionar_arquivo(self):
        path = filedialog.askopenfilename(
            title="Selecione imagem ou PDF",
            filetypes=[("Imagem/PDF", "*.jpg *.jpeg *.png *.pdf"), ("Todos", "*.*")]
        )
        if path:
            self.caminho_arquivo.set(path)
            # Força envio como documento para evitar stickers
            self.tipo_envio.set("documento")
            self._log("Arquivo selecionado. Será enviado como DOCUMENTO para não virar sticker.", "aviso")

    def _abrir_chrome_debug(self):
        """Abre o Chrome com debug habilitado para Windows 11"""
        try:
            # Verifica se o Chrome já está aberto com debug
            chrome_processes = []
            for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
                try:
                    if proc.info['name'] and 'chrome.exe' in proc.info['name'].lower():
                        cmdline = ' '.join(proc.info['cmdline'] or [])
                        if '--remote-debugging-port=9222' in cmdline:
                            chrome_processes.append(proc)
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    pass
            
            if chrome_processes:
                self._log("Chrome com debug já está em execução!", "ok")
                messagebox.showinfo("Info", "Chrome com debug já está em execução!\n\nAcesse: http://localhost:9222")
                return
            
            # Caminhos possíveis do Chrome no Windows 11
            chrome_paths = [
                r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
                os.path.join(os.environ.get("LOCALAPPDATA", ""), "Google", "Chrome", "Application", "chrome.exe")
            ]
            
            chrome_path = None
            for path in chrome_paths:
                if os.path.exists(path):
                    chrome_path = path
                    break
            
            if not chrome_path:
                self._log("Chrome não encontrado! Verifique a instalação.", "erro")
                messagebox.showerror("Erro", "Google Chrome não encontrado!\nVerifique se está instalado.")
                return
            
            # Cria diretório de perfil se não existir
            profile_dir = "C:\\ChromeDebugProfile"
            if not os.path.exists(profile_dir):
                os.makedirs(profile_dir)
            
            # Abre o Chrome com debug
            subprocess.Popen([
                chrome_path,
                "--remote-debugging-port=9222",
                f"--user-data-dir={profile_dir}",
                "https://web.whatsapp.com"
            ], shell=True)
            
            self._log("Chrome aberto com debug na porta 9222!", "ok")
            self._log("Acesse: http://localhost:9222 para verificar", "info")
            
            # Dá tempo para o Chrome abrir
            time.sleep(3)
            
            messagebox.showinfo(
                "Chrome com Debug",
                "Chrome aberto com debug habilitado!\n\n"
                "1. Faça login no WhatsApp Web\n"
                "2. Volte ao programa e clique em 'Iniciar Envios'\n"
                "3. Marque a opção 'Usar instância existente'"
            )
            
        except Exception as e:
            self._log(f"Erro ao abrir Chrome com debug: {e}", "erro")
            messagebox.showerror("Erro", f"Erro ao abrir Chrome:\n{str(e)}")

    # ------------------------------------------------------------------ lógica principal

    def _iniciar(self):
        # Validações
        csv_texto = self.txt_contatos.get("1.0", "end").strip()
        mensagem_template = self.txt_msg.get("1.0", "end").strip()
        arquivo = self.caminho_arquivo.get().strip()

        if not csv_texto:
            messagebox.showerror("Erro", "Adicione pelo menos um contato.")
            return
        if not mensagem_template:
            messagebox.showerror("Erro", "Digite a mensagem a enviar.")
            return
        if arquivo and not os.path.exists(arquivo):
            messagebox.showerror("Erro", f"Arquivo não encontrado:\n{arquivo}")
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
        self.progresso["value"] = 0
        self.progresso["maximum"] = len(df)
        self.txt_log.configure(state="normal")
        self.txt_log.delete("1.0", "end")
        self.txt_log.configure(state="disabled")

        thread = threading.Thread(target=self._executar, args=(df, mensagem_template, arquivo), daemon=True)
        thread.start()

    def _parar(self):
        self.enviando = False
        self._log("⏹ Envio interrompido pelo usuário.", "aviso")
        self.btn_parar.configure(state="disabled")
        self.btn_iniciar.configure(state="normal")

    def _conectar_whatsapp(self):
        """Conecta ao WhatsApp usando instância existente ou criando uma nova"""
        if self.usar_instancia_existente.get():
            # Tenta conectar a uma instância existente do Chrome
            self._log("Tentando conectar à instância existente do Chrome...", "info")
            try:
                options = Options()
                options.add_experimental_option("debuggerAddress", "127.0.0.1:9222")
                
                # Para Windows 11 - evitar problemas de permissão
                options.add_argument("--disable-gpu")
                options.add_argument("--no-sandbox")
                options.add_argument("--disable-dev-shm-usage")
                
                # Usa o Service para gerenciar o ChromeDriver
                service = Service(ChromeDriverManager().install())
                self.driver = webdriver.Chrome(service=service, options=options)
                self._log("Conectado à instância existente do Chrome!", "ok")
                return True
            except Exception as e:
                self._log(f"Não foi possível conectar à instância existente: {e}", "erro")
                self._log("Tente clicar em 'Abrir Chrome com Debug' primeiro.", "aviso")
                return False
        else:
            return self._iniciar_novo_chrome()

    def _iniciar_novo_chrome(self):
        """Inicia uma nova instância do Chrome"""
        try:
            options = Options()
            options.add_argument("--start-maximized")
            options.add_argument("--disable-blink-features=AutomationControlled")
            options.add_argument("--disable-gpu")
            options.add_argument("--no-sandbox")
            options.add_argument("--disable-dev-shm-usage")
            
            # Para Windows 11 - perfil separado para não interferir com o Chrome aberto
            profile_dir = "C:\\ChromeWhatsAppProfile"
            if not os.path.exists(profile_dir):
                os.makedirs(profile_dir)
            options.add_argument(f"--user-data-dir={profile_dir}")
            
            # Configurações específicas para Windows 11
            prefs = {
                "profile.default_content_setting_values.notifications": 2,
                "profile.default_content_setting_values.media_stream_mic": 1,
                "profile.default_content_setting_values.media_stream_camera": 1,
                "profile.default_content_setting_values.geolocation": 1,
                "profile.default_content_setting_values.popups": 1,
            }
            options.add_experimental_option("prefs", prefs)

            # Aponta para o Chrome instalado
            chrome_paths = [
                r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
            ]
            
            chrome_path = None
            for path in chrome_paths:
                if os.path.exists(path):
                    chrome_path = path
                    break
            
            if chrome_path:
                options.binary_location = chrome_path

            # Para usar debugger em futuras execuções
            options.add_argument("--remote-debugging-port=9222")

            service = Service(ChromeDriverManager().install())
            self.driver = webdriver.Chrome(service=service, options=options)
            self._log("Nova instância do Chrome iniciada com sucesso!", "ok")
            
            # Abre o WhatsApp Web
            self.driver.get("https://web.whatsapp.com")
            self._log("Escaneie o QR Code no navegador.", "aviso")

            # Aguarda o QR Code ser escaneado
            continuar = threading.Event()
            self.after(0, lambda: self._aguardar_qr(continuar))
            continuar.wait()

            if not self.enviando:
                return False

            # Aguarda o WhatsApp carregar completamente
            self._log("Aguardando carregamento completo do WhatsApp...", "info")
            wait = WebDriverWait(self.driver, 60)
            try:
                # Espera o painel de conversas carregar
                wait.until(EC.presence_of_element_located((By.XPATH, "//div[@data-testid='chat-list']")))
                self._log("WhatsApp carregado completamente!", "ok")
            except:
                # Tenta outro seletor
                try:
                    wait.until(EC.presence_of_element_located((By.XPATH, "//div[@data-tab='1']")))
                    self._log("WhatsApp carregado!", "ok")
                except:
                    self._log("Não foi possível confirmar o carregamento do WhatsApp, mas continuando...", "aviso")
            
            return True
        except Exception as e:
            self._log(f"Erro ao iniciar Chrome: {e}", "erro")
            self._log("Verifique se o Google Chrome está instalado.", "erro")
            return False

    def _enviar_arquivo_como_documento(self, wait, arquivo, nome, actions):
        """FORÇA o envio de qualquer arquivo como documento (evita stickers)"""
        try:
            self._log(f"  → Enviando como documento para evitar sticker...", "info")

            # 1. Clica no botão de anexo
            btn_anexo = wait.until(EC.element_to_be_clickable((
                By.XPATH,
                "//*[@title='Attach' or @title='Anexar' "
                "or @aria-label='Attach' or @aria-label='Anexar' "
                "or @data-tab='9' or @data-testid='attach-button']"
            )))
            btn_anexo.click()
            time.sleep(1.5)

            # 2. Localiza o input de arquivo correto ANTES de clicar no menu visível.
            #    O WhatsApp Web expõe vários <input type="file"> ocultos:
            #      - input de fotos/vídeos: accept contém "image" → vira sticker
            #      - input de documentos:   accept = "*" ou não contém "image"
            #    Usamos send_keys diretamente no input de documentos para evitar o
            #    diálogo nativo do SO (que o Selenium não controla bem no Windows).
            time.sleep(1)
            inputs = self.driver.find_elements(By.XPATH, "//input[@type='file']")

            input_doc = None
            for inp in inputs:
                accept = (inp.get_attribute("accept") or "").lower()
                # Input de documento não tem "image" nem "video" no accept
                if "image" not in accept and "video" not in accept:
                    input_doc = inp
                    break

            # Fallback: se não achou por accept, pega o último (geralmente é doc)
            if input_doc is None and inputs:
                input_doc = inputs[-1]

            if input_doc is None:
                self._log(f"  ⚠ Nenhum input de arquivo encontrado para {nome}", "aviso")
                return False

            # Torna o input acessível ao send_keys
            self.driver.execute_script(
                "arguments[0].style.display='block';"
                "arguments[0].style.visibility='visible';"
                "arguments[0].style.opacity='1';",
                input_doc
            )

            # 3. Envia o caminho do arquivo
            input_doc.send_keys(arquivo)
            self._log(f"  → Arquivo selecionado para {nome}", "info")
            time.sleep(4)

            # 4. Confirma o envio
            try:
                btn_enviar = wait.until(EC.element_to_be_clickable((
                    By.XPATH,
                    "//span[@data-testid='send'] | //div[@data-testid='send']"
                )))
                btn_enviar.click()
                self._log(f"  → Documento enviado para {nome}", "ok")
            except Exception:
                # Fallback: pressiona Enter
                actions.send_keys(Keys.ENTER).perform()
                self._log(f"  → Documento enviado (Enter) para {nome}", "ok")

            time.sleep(6)
            return True

        except Exception as e:
            self._log(f"  ⚠ Erro ao enviar documento: {e}", "aviso")
            return False

    def _executar(self, df, mensagem_template, arquivo):
        # Conecta ao WhatsApp
        if not self._conectar_whatsapp():
            self._finalizar()
            return

        wait = WebDriverWait(self.driver, 30)
        total = len(df)
        tipo_envio = self.tipo_envio.get()

        # Se for imagem, avisa que vai enviar como documento
        if arquivo and os.path.splitext(arquivo)[1].lower() in ['.jpg', '.jpeg', '.png']:
            self._log("📌 IMAGEM detectada! Será enviada como DOCUMENTO para não virar sticker.", "aviso")

        for index, linha in df.iterrows():
            if not self.enviando:
                break

            nome = linha["Nome"]
            telefone_cru = str(linha["Telefone"])
            numeros = "".join([c for c in telefone_cru if c.isdigit()])

            if len(numeros) < 10:
                self._log(f"Pulado (número fixo/inválido): {nome}", "aviso")
                self.after(0, lambda: self.progresso.step(1))
                continue

            numero_formatado = f"55{numeros}" if not numeros.startswith("55") else numeros
            self._log(f"Processando: {nome} ({numero_formatado})...", "info")

            try:
                # Abre a conversa
                self.driver.get(f"https://web.whatsapp.com/send?phone={numero_formatado}&text=")
                time.sleep(4)

                # Aguarda o campo de mensagem
                campo = wait.until(EC.presence_of_element_located((
                    By.XPATH,
                    "//div[@contenteditable='true' and (@data-tab='10' or contains(@aria-label, 'Digite uma mensagem'))]"
                )))
                time.sleep(2)
                campo.click()
                time.sleep(1)

                # Substitui {nome} na mensagem
                mensagem_personalizada = mensagem_template.replace("{nome}", nome)

                # Enviar texto
                pyperclip.copy(mensagem_personalizada)
                actions = ActionChains(self.driver)
                actions.key_down(Keys.CONTROL).send_keys("v").key_up(Keys.CONTROL).perform()
                time.sleep(2)
                actions.send_keys(Keys.ENTER).perform()
                self._log(f"  → Texto enviado para {nome}", "info")
                time.sleep(3)

                # Enviar arquivo (opcional) - SEMPRE como documento
                if arquivo and self.enviando:
                    # FORÇA envio como documento para evitar stickers
                    self._enviar_arquivo_como_documento(wait, arquivo, nome, actions)
                else:
                    time.sleep(3)

                self._log(f"✔ SUCESSO: {nome}", "ok")

            except Exception as error:
                self._log(f"✘ Falha: {nome} — {error}", "erro")
                # Tira screenshot do erro para debug
                try:
                    screenshot_path = os.path.join(self.pasta_downloads, f"erro_{nome}.png")
                    self.driver.save_screenshot(screenshot_path)
                    self._log(f"  → Screenshot salvo em: {screenshot_path}", "aviso")
                except:
                    pass
                time.sleep(5)

            self.after(0, lambda: self.progresso.step(1))

        self._log(f"\nDisparos encerrados! ({index + 1}/{total} processados)", "ok")
        self._finalizar()

    def _aguardar_qr(self, evento):
        resposta = messagebox.askokcancel(
            "WhatsApp Web",
            "Escaneie o QR Code no navegador Chrome que foi aberto.\n\n"
            "Aguarde o WhatsApp carregar COMPLETAMENTE todas as conversas,\n"
            "depois clique em OK para iniciar os envios.\n\n"
            "Clique em Cancelar para abortar."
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