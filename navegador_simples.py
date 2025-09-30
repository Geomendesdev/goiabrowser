import sys
import json
import os 
from PyQt5.QtCore import QUrl, QSize, Qt, QFileInfo
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QToolBar, QLineEdit, 
    QAction, QTabWidget, QWidget, QProgressBar,
    QMenu, QMessageBox, QVBoxLayout, QPushButton,
    QFileDialog, # IMPORTAÇÃO para Downloads
    QDialog, QListWidget, QListWidgetItem, # IMPORTS para Histórico
)
# A biblioteca QtWebEngineWidgets é a que renderiza o conteúdo da web
from PyQt5.QtWebEngineWidgets import QWebEngineView, QWebEngineProfile, QWebEnginePage, QWebEngineDownloadItem
from PyQt5.QtGui import QIcon 
from datetime import datetime # IMPORT para carimbo de data/hora do histórico

# --- CONFIGURAÇÕES GLOBAIS DO NAVEGADOR ---
NOME_NAVEGADOR = "GOIABA" 
URL_INICIAL = QUrl('') 
NOME_ARQUIVO_ICONE = 'logo_goiaba.png' 
ARQUIVO_FAVORITOS = 'goiaba_bookmarks.json'
ARQUIVO_SESSAO = 'goiaba_session.json'
ARQUIVO_HISTORICO = 'goiaba_history.json' 
# -------------------------------------------

# ====================================================================
# --- JANELA FLUTUANTE MINI-VIEW (Sem Alterações) ---
# ====================================================================
class MiniViewWindow(QWidget):
    """
    Janela flutuante que exibe uma cópia da aba atual, 
    permanecendo sempre no topo para consulta rápida.
    """
    def __init__(self, original_browser):
        super().__init__()
        
        icon_source = original_browser.windowIcon() if isinstance(original_browser, QWebEngineView) else QIcon(NOME_ARQUIVO_ICONE)
        self.setWindowTitle("GOIABA Mini-View")
        self.setWindowIcon(icon_source)
        
        self.setGeometry(100, 100, 500, 400) 
        self.setWindowFlags(Qt.WindowStaysOnTopHint | Qt.BypassWindowManagerHint)
        self.oldPos = None
        
        self.setStyleSheet("border: 1px solid #FF527D; border-radius: 5px; background-color: #1a1a1a;")
        
        original_profile = original_browser.page().profile()
        new_page = QWebEnginePage(original_profile)
        
        self.browser = QWebEngineView()
        self.browser.setPage(new_page) 
        self.browser.setUrl(original_browser.url())
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(1, 1, 1, 1) 
        layout.setSpacing(0)
        layout.addWidget(self.browser)
        
        close_btn = QPushButton("❌ Fechar Mini-View")
        close_btn.setStyleSheet("""
            QPushButton {
                background-color: #FF527D; /* Rosa Goiaba */
                color: white;
                border: none;
                padding: 5px;
                font-weight: bold;
                border-bottom-left-radius: 4px;
                border-bottom-right-radius: 4px;
            }
            QPushButton:hover {
                background-color: #C74263;
            }
        """)
        close_btn.clicked.connect(self.close)
        
        layout.addWidget(close_btn)
        
        self.setLayout(layout)
        self.show()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.oldPos = event.globalPos()

    def mouseMoveEvent(self, event):
        if event.buttons() == Qt.LeftButton and self.oldPos is not None:
            delta = event.globalPos() - self.oldPos
            self.move(self.pos() + delta)
            self.oldPos = event.globalPos()
        
    def mouseReleaseEvent(self, event):
        self.oldPos = None

# ====================================================================
# --- CLASSE PRINCIPAL DO NAVEGADOR ---
# ====================================================================
class NavegadorSimples(QMainWindow):
    def __init__(self):
        super().__init__()
        
        self.mini_view = None 
        self.favoritos = self.carregar_favoritos()
        self.historico = self.carregar_historico()
        # NOVO: Estado do Modo de Leitura por aba
        self.reader_mode_state = {} 

        self.setStyleSheet(self.get_goiaba_dark_theme())
        self.setWindowIcon(QIcon(NOME_ARQUIVO_ICONE)) 
        self.setWindowTitle(NOME_NAVEGADOR)
        
        # --- CONECTA O GERENCIADOR DE DOWNLOADS NO PERFIL PADRÃO ---
        QWebEngineProfile.defaultProfile().downloadRequested.connect(self.handle_download)
        
        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        self.tabs.setTabsClosable(True)
        
        self.tabs.tabBarDoubleClicked.connect(lambda: self.adicionar_nova_aba(QUrl(''), is_private=False)) 
        self.tabs.currentChanged.connect(self.aba_atual_mudou)
        self.tabs.tabCloseRequested.connect(self.fechar_aba)
        
        self.setCentralWidget(self.tabs)
        self.showMaximized()
        
        # Criação da Barra de Ferramentas
        navbar = QToolBar("Navegação")
        self.addToolBar(navbar)
        navbar.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)

        # Botões de Navegação
        back_btn = QAction('<- Voltar', self); back_btn.triggered.connect(lambda: self.tabs.currentWidget().back()); navbar.addAction(back_btn)
        forward_btn = QAction('-> Avançar', self); forward_btn.triggered.connect(lambda: self.tabs.currentWidget().forward()); navbar.addAction(forward_btn)
        reload_btn = QAction('Recarregar', self); reload_btn.triggered.connect(lambda: self.tabs.currentWidget().reload()); navbar.addAction(reload_btn)
        home_btn = QAction('🏠 Início', self); home_btn.triggered.connect(self.navegar_inicio); navbar.addAction(home_btn)
        navbar.addSeparator()

        # BARRA DE ENDEREÇO
        self.url_bar = QLineEdit()
        self.url_bar.returnPressed.connect(self.navegar_para_url)
        self.url_bar.setPlaceholderText("Pesquisar ou digitar uma URL...")
        navbar.addWidget(self.url_bar)
        
        # BARRA DE PROGRESSO
        self.progress_bar = QProgressBar()
        self.progress_bar.setMaximum(100)
        self.progress_bar.setVisible(False)
        navbar.addWidget(self.progress_bar)
        
        # --- BOTÕES DE CONTROLE E RECURSOS ---
        navbar.addSeparator()
        new_tab_btn = QAction('➕ Nova Aba', self); new_tab_btn.triggered.connect(lambda: self.adicionar_nova_aba(QUrl(''), is_private=False)); navbar.addAction(new_tab_btn)
        secret_tab_btn = QAction('🕵️ Aba Secreta', self); secret_tab_btn.triggered.connect(lambda: self.adicionar_nova_aba(QUrl(''), is_private=True)); navbar.addAction(secret_tab_btn)
        close_tab_btn = QAction('❌ Fechar Aba', self); close_tab_btn.triggered.connect(lambda: self.fechar_aba(self.tabs.currentIndex())); navbar.addAction(close_tab_btn)
        navbar.addSeparator()
        
        # Botões de Favoritos e Recursos
        save_bookmark_btn = QAction('⭐️ Salvar Favorito', self); save_bookmark_btn.triggered.connect(self.adicionar_favorito); navbar.addAction(save_bookmark_btn)
        mini_view_btn = QAction('🖼️ Mini-View', self); mini_view_btn.triggered.connect(self.ativar_mini_view); navbar.addAction(mini_view_btn)
        
        # NOVO: Botão Modo de Leitura
        self.reader_mode_btn = QAction('📖 Modo Leitura', self)
        self.reader_mode_btn.triggered.connect(self.ativar_modo_leitura)
        navbar.addAction(self.reader_mode_btn)
        
        # Botão e Menu para Listar Favoritos
        self.bookmark_menu_btn = QAction('📚 Favoritos', self)
        self.bookmark_menu_btn.setMenu(QMenu(self))
        navbar.addAction(self.bookmark_menu_btn)
        
        # Botões de Histórico e Downloads
        history_btn = QAction('🕒 Histórico', self)
        history_btn.triggered.connect(self.mostrar_janela_historico)
        navbar.addAction(history_btn) 
        
        self.downloads_btn = QAction('📥 Downloads', self)
        self.downloads_btn.triggered.connect(self.abrir_pasta_downloads)
        navbar.addAction(self.downloads_btn)

        # Botão e Menu para Opções/Limpeza
        self.options_menu_btn = QAction('🔧 Opções', self)
        self.options_menu_btn.setMenu(QMenu(self))
        navbar.addAction(self.options_menu_btn)
        
        self.mostrar_menu_favoritos()
        self.mostrar_menu_opcoes()
        
        if not self.carregar_sessao():
            self.adicionar_nova_aba(QUrl(''), 'Página Inicial', is_private=False)

    # ====================================================================
    # --- MÉTODOS DE FAVICON E ABAS ---
    # ====================================================================

    def atualizar_icone_aba(self, icon: QIcon, browser: QWebEngineView):
        """Atualiza o ícone da aba dinamicamente com o favicon do site."""
        
        # Encontra o índice da aba a partir do objeto browser
        index = self.tabs.indexOf(browser)
        if index != -1:
            if not icon.isNull():
                self.tabs.setTabIcon(index, icon)
            else:
                # Volta para o ícone padrão se o favicon for nulo
                self.tabs.setTabIcon(index, QIcon(NOME_ARQUIVO_ICONE))

    def createWindow(self, type):
        """Sobrescreve o método de criação de janelas (pop-ups) para abrir em uma nova aba."""
        
        new_browser = QWebEngineView()
        
        i = self.tabs.addTab(new_browser, "Carregando...")
        self.tabs.setCurrentIndex(i)
        
        # Conecta os sinais para que a nova aba se comporte como uma aba normal
        new_browser.urlChanged.connect(lambda q, browser=new_browser: self.atualizar_url(q, new_browser))
        new_browser.loadProgress.connect(self.atualizar_barra_progresso)
        new_browser.titleChanged.connect(lambda title: self.tabs.setTabText(i, title))
        
        # Conexão do Favicon Dinâmico para pop-ups
        new_browser.iconChanged.connect(lambda icon, browser=new_browser: self.atualizar_icone_aba(icon, browser))
        
        return new_browser
        
    def adicionar_nova_aba(self, qurl=None, label="Nova Aba", is_private=False):
        """Cria e adiciona uma nova aba (normal ou secreta)."""
        
        if is_private:
            # CORREÇÃO: Criar QWebEnginePage com QWebEngineProfile e usar setPage
            profile = QWebEngineProfile()
            page = QWebEnginePage(profile)
            browser = QWebEngineView()
            browser.setPage(page)
            label = "🕵️ Aba Secreta"
        else:
            browser = QWebEngineView()
            
        # Conecta o manipulador de pop-ups na página da nova aba
        browser.page().createWindow = self.createWindow
        
        # Conecta os sinais do navegador
        browser.urlChanged.connect(lambda q, browser=browser: self.atualizar_url(q, browser))
        browser.loadProgress.connect(self.atualizar_barra_progresso)
        browser.titleChanged.connect(lambda title: self.tabs.setTabText(self.tabs.indexOf(browser), title)) # Ajuste o índice aqui
        
        # Conexão do Favicon Dinâmico para Abas Normais
        browser.iconChanged.connect(lambda icon, browser=browser: self.atualizar_icone_aba(icon, browser))
        
        # Conecta a gravação de histórico (somente se não for secreta)
        if not is_private:
             browser.urlChanged.connect(lambda q, browser=browser: self.gravar_historico(q, browser))
        
        if qurl is None or qurl.isEmpty() or qurl == QUrl(''):
            html_para_carregar = self.carregar_pagina_inicial()
            browser.setHtml(html_para_carregar, QUrl('file:///')) 
        else:
            browser.setUrl(qurl)
        
        goiaba_icon = QIcon(NOME_ARQUIVO_ICONE)
        
        i = self.tabs.addTab(browser, label)
        self.tabs.setTabIcon(i, goiaba_icon) 
        self.tabs.setCurrentIndex(i)
        
        # Inicializa o estado do modo de leitura para a nova aba
        self.reader_mode_state[browser] = False
            
    def fechar_aba(self, index):
        widget_to_close = self.tabs.widget(index)
        
        # Remove o estado do modo de leitura ao fechar a aba
        if widget_to_close in self.reader_mode_state:
            del self.reader_mode_state[widget_to_close]
            
        if self.tabs.count() < 2:
            self.close()
            return
            
        self.tabs.removeTab(index)
        widget_to_close.deleteLater() 

    def aba_atual_mudou(self, i):
        current_browser = self.tabs.currentWidget()
        if current_browser:
            self.url_bar.setText(current_browser.url().toString())
            page_title = current_browser.page().title()
            icon = current_browser.icon()
            
            # Garante que o ícone é atualizado ao mudar de aba
            if not icon.isNull():
                self.tabs.setTabIcon(i, icon)
            else:
                self.tabs.setTabIcon(i, QIcon(NOME_ARQUIVO_ICONE))
            
            # Atualização do título da janela principal
            if current_browser.page().profile().isOffTheRecord():
                self.setWindowTitle(f"🕵️ MODO SECRETO: {page_title} - {NOME_NAVEGADOR}")
            else:
                self.setWindowTitle(f"{page_title} - {NOME_NAVEGADOR}")
            
            self.progress_bar.setVisible(False)
            
            # NOVO: Atualiza o texto do botão Modo de Leitura
            self.atualizar_botao_modo_leitura()

    # ====================================================================
    # --- NOVO: MÉTODOS DE MODO DE LEITURA ---
    # ====================================================================
    
    def atualizar_botao_modo_leitura(self):
        """Atualiza o texto do botão Modo de Leitura com base no estado da aba atual."""
        current_browser = self.tabs.currentWidget()
        if current_browser in self.reader_mode_state and self.reader_mode_state[current_browser]:
            self.reader_mode_btn.setText('❌ Sair Leitura')
        else:
            self.reader_mode_btn.setText('📖 Modo Leitura')

    def ativar_modo_leitura(self):
        """Alterna o Modo de Leitura na aba atual usando JavaScript."""
        browser = self.tabs.currentWidget()
        if not browser: return

        # Checa e alterna o estado
        current_state = self.reader_mode_state.get(browser, False)
        new_state = not current_state
        self.reader_mode_state[browser] = new_state
        self.atualizar_botao_modo_leitura()
        
        # Se for para ativar, injeta os estilos de leitura
        if new_state:
            # JavaScript e CSS para o Modo de Leitura
            js_script = """
            (function() {
                var style = document.createElement('style');
                style.id = 'goiaba-reader-mode-style';
                style.innerHTML = `
                    body {
                        background-color: #333 !important;
                        color: #f0f0f0 !important;
                        max-width: none !important;
                        padding: 0 !important;
                        margin: 0 !important;
                        font-family: 'Georgia', serif !important;
                    }
                    /* Remove a maioria das barras de navegação e banners */
                    header, nav, aside, footer, .sidebar, .ad, .advertisement, .related, #comments {
                        display: none !important;
                    }
                    /* Tenta encontrar o conteúdo principal */
                    body > *, .container, .wrapper, .main, article {
                        background-color: #2c2c2c !important; 
                        color: #f0f0f0 !important;
                        max-width: 900px !important;
                        margin: 20px auto !important;
                        padding: 40px !important;
                        line-height: 1.6 !important;
                        font-size: 1.2em !important;
                        box-shadow: 0 0 10px rgba(0,0,0,0.5);
                        border-radius: 8px;
                    }
                    h1, h2, h3, h4, h5 {
                        color: #FF527D !important;
                        font-family: 'Helvetica Neue', sans-serif !important;
                        margin-top: 1.5em;
                        margin-bottom: 0.5em;
                    }
                    p, ul, ol {
                        margin-bottom: 1.2em !important;
                    }
                    a {
                        color: #388E3C !important; /* Verde Goiaba */
                    }
                    img {
                        max-width: 100% !important;
                        height: auto !important;
                        display: block;
                        margin: 20px auto;
                    }
                `;
                document.head.appendChild(style);
            })();
            """
            browser.page().runJavaScript(js_script)
            QMessageBox.information(self, "Modo Leitura", "📖 Ativado: Layout simples para leitura.")
        else:
            # Se for para desativar, remove os estilos injetados e recarrega a página para o estado original
            js_script_remover = """
            (function() {
                var style = document.getElementById('goiaba-reader-mode-style');
                if (style) {
                    style.parentNode.removeChild(style);
                }
            })();
            """
            browser.page().runJavaScript(js_script_remover, 0, lambda: browser.reload())
            QMessageBox.information(self, "Modo Leitura", "❌ Desativado: Página recarregada para o layout normal.")

    # ====================================================================
    # --- MÉTODOS DE HISTÓRICO ---
    # ====================================================================

    def carregar_historico(self):
        """Carrega o histórico do arquivo JSON."""
        if os.path.exists(ARQUIVO_HISTORICO):
            try:
                with open(ARQUIVO_HISTORICO, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception:
                return []
        return []

    def salvar_historico(self):
        """Salva o histórico no arquivo JSON."""
        try:
            with open(ARQUIVO_HISTORICO, 'w', encoding='utf-8') as f:
                json.dump(self.historico, f, indent=4)
        except Exception as e:
            print(f"Erro ao salvar histórico: {e}")

    def gravar_historico(self, qurl: QUrl, browser: QWebEngineView):
        """Adiciona a página visitada ao histórico, se for uma URL HTTP(s) e não for uma aba secreta."""
        
        if qurl.scheme() not in ('http', 'https') or qurl.toString() == 'about:blank':
            return
            
        title = browser.page().title()
        if not title or title.startswith('http'): 
            title = qurl.host()
            
        url_str = qurl.toString()
        
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        self.historico = [h for h in self.historico if h['url'] != url_str]
        
        self.historico.insert(0, {"title": title, "url": url_str, "time": timestamp})
        
        self.historico = self.historico[:500] 
        
    def mostrar_janela_historico(self):
        """Cria e exibe a janela modal com a lista de histórico."""
        
        history_dialog = QDialog(self)
        history_dialog.setWindowTitle("🕒 Histórico de Navegação")
        history_dialog.setWindowIcon(QIcon(NOME_ARQUIVO_ICONE))
        history_dialog.setGeometry(100, 100, 700, 500)
        history_dialog.setStyleSheet(self.get_goiaba_dark_theme())
        
        layout = QVBoxLayout(history_dialog)
        
        history_list = QListWidget()
        history_list.setStyleSheet("QListWidget { background-color: #1a1a1a; color: #e0e0e0; border: 1px solid #333333; } QListWidget::item:selected { background-color: #388E3C; }")
        
        for item in self.historico:
            display_text = f"[{item['time']}] **{item['title']}** - {item['url']}"
            
            list_item = QListWidgetItem(display_text)
            list_item.setData(Qt.UserRole, item['url']) 
            history_list.addItem(list_item)

        def navegar_do_historico(item):
            url_to_open = item.data(Qt.UserRole)
            self.adicionar_nova_aba(QUrl(url_to_open), is_private=False)
            history_dialog.accept()
            
        history_list.itemDoubleClicked.connect(navegar_do_historico)
        
        clear_button = QPushButton("🧹 Limpar Histórico Completo")
        clear_button.setStyleSheet("background-color: #FF527D; color: white; padding: 10px; border-radius: 5px;")
        
        def limpar_historico_completo():
            reply = QMessageBox.question(self, 'Confirmação',
                "Tem certeza que deseja apagar *todo* o Histórico de Navegação?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            
            if reply == QMessageBox.Yes:
                self.historico = []
                self.salvar_historico()
                history_list.clear()
                QMessageBox.information(history_dialog, "Limpeza Concluída", "Histórico apagado.")
                history_dialog.accept()
            
        clear_button.clicked.connect(limpar_historico_completo)

        layout.addWidget(history_list)
        layout.addWidget(clear_button)
        
        history_dialog.exec_()
        
    # ====================================================================
    # --- MÉTODOS DE DOWNLOADS ---
    # ====================================================================

    def handle_download(self, download_item: QWebEngineDownloadItem):
        """Gerencia o pedido de download, solicitando o local e exibindo o progresso."""
        
        if download_item.state() != QWebEngineDownloadItem.DownloadRequested:
            return

        suggested_path = os.path.join(
            os.path.expanduser('~'), 
            'Downloads', 
            download_item.downloadFileName()
        )

        file_path, _ = QFileDialog.getSaveFileName(
            self, 
            "Salvar Arquivo", 
            suggested_path
        )

        if file_path:
            download_item.setPath(file_path)
            download_item.accept()
            self.show_download_progress(download_item)
        else:
            download_item.cancel()
            QMessageBox.information(self.tabs.currentWidget(), "Download Cancelado", 
                                    f"O download de '{download_item.downloadFileName()}' foi cancelado.")

    def show_download_progress(self, download_item: QWebEngineDownloadItem):
        """Cria e mostra um diálogo simples para acompanhar o download."""
        
        progress_dialog = QMessageBox(self)
        progress_dialog.setWindowTitle("📥 Download em Andamento")
        progress_dialog.setWindowIcon(QIcon(NOME_ARQUIVO_ICONE))
        progress_dialog.setStandardButtons(QMessageBox.Cancel)

        vbox = QVBoxLayout()
        progress_bar = QProgressBar()
        progress_bar.setRange(0, 100)
        progress_bar.setFormat(f"Baixando: {download_item.downloadFileName()} (%p%)")
        progress_bar.setAlignment(Qt.AlignCenter)
        
        vbox.addWidget(progress_bar)
        
        container = QWidget()
        container.setLayout(vbox)
        progress_dialog.layout().addWidget(container, 1, 0)
        
        download_item.downloadProgress.connect(progress_bar.setValue)
        
        def update_status():
            if download_item.state() == QWebEngineDownloadItem.DownloadInProgress:
                progress_bar.setFormat(f"Baixando: {download_item.downloadFileName()} ({download_item.receivedBytes()} / {download_item.totalBytes()} bytes)")
            elif download_item.state() == QWebEngineDownloadItem.DownloadCompleted:
                progress_dialog.close()
                QMessageBox.information(self.tabs.currentWidget(), "Download Concluído", 
                                        f"'{download_item.downloadFileName()}' foi salvo com sucesso.")
            elif download_item.state() == QWebEngineDownloadItem.DownloadCancelled:
                progress_dialog.close()
                QMessageBox.warning(self.tabs.currentWidget(), "Download Cancelado", 
                                    f"O download de '{download_item.downloadFileName()}' foi cancelado.")
            elif download_item.state() == QWebEngineDownloadItem.DownloadInterrupted:
                progress_dialog.close()
                QMessageBox.critical(self.tabs.currentWidget(), "Erro de Download", 
                                        f"O download de '{download_item.downloadFileName()}' falhou.")
        
        download_item.stateChanged.connect(update_status)
        
        progress_dialog.button(QMessageBox.Cancel).clicked.connect(download_item.cancel)
        
        progress_dialog.exec_()
    
    def abrir_pasta_downloads(self):
        """Abre a pasta padrão de Downloads do sistema operacional."""
        download_dir = os.path.join(os.path.expanduser('~'), 'Downloads')
        
        os.makedirs(download_dir, exist_ok=True)
        
        if sys.platform == 'win32':
            os.startfile(download_dir)
        elif sys.platform == 'darwin': # macOS
            os.system(f'open "{download_dir}"')
        else: # Linux
            os.system(f'xdg-open "{download_dir}"')
            
    # ====================================================================
    # --- MÉTODOS DE NAVEGAÇÃO E UX ---
    # ====================================================================

    def navegar_inicio(self):
        html_para_carregar = self.carregar_pagina_inicial()
        self.tabs.currentWidget().setHtml(html_para_carregar, QUrl('file:///'))

    def navegar_para_url(self):
        url = self.url_bar.text()
        if url.startswith('http'):
            pass
        elif '.' in url and ' ' not in url: 
            url = 'http://' + url
        else:
            termo_pesquisa = url.replace(' ', '+') 
            url = f'https://duckduckgo.com/?q={termo_pesquisa}'
            
        self.tabs.currentWidget().setUrl(QUrl(url))

    def atualizar_url(self, q, browser):
        if q.scheme() == 'file' and q.path().endswith('.html'): 
            if browser == self.tabs.currentWidget():
                self.url_bar.setText(NOME_NAVEGADOR)
            self.tabs.setTabText(self.tabs.indexOf(browser), 'Página Inicial')
        elif browser == self.tabs.currentWidget():
            self.url_bar.setText(q.toString())

    def atualizar_barra_progresso(self, value):
        if value > 0 and value < 100:
            self.progress_bar.setVisible(True)
            self.progress_bar.setValue(value)
        else:
            self.progress_bar.setVisible(False)
            
    def ativar_mini_view(self):
        current_browser = self.tabs.currentWidget()
        if not current_browser:
            QMessageBox.warning(self, "Mini-View", "Não há aba para visualizar.")
            return

        if self.mini_view is not None:
            self.mini_view.close()
            self.mini_view = None
            
        self.mini_view = MiniViewWindow(current_browser)
        
    # ====================================================================
    # --- MÉTODOS DE FAVORITOS E OPÇÕES ---
    # ====================================================================

    def carregar_pagina_inicial(self):
        try:
            logo_path = QUrl.fromLocalFile(os.path.abspath(NOME_ARQUIVO_ICONE)).toString()
            with open('pagina_inicial.html', 'r', encoding='utf-8') as f:
                html_content = f.read()
            html_final = html_content.replace('$$LOGO_PATH$$', logo_path)
            return html_final
        except Exception as e:
            return f"<html><body style='background-color:#1a1a1a; color:white; font-family:Arial, sans-serif;'><h1>Erro ao carregar a página inicial.</h1><p>Erro: {e}</p></body></html>"

    def mostrar_menu_opcoes(self):
        menu = QMenu(self)
        limpar_cache_action = QAction("🧹 Limpar Cache, Cookies e Histórico", self)
        limpar_cache_action.triggered.connect(self.limpar_dados_navegacao)
        menu.addAction(limpar_cache_action)
        self.options_menu_btn.setMenu(menu)

    def limpar_dados_navegacao(self):
        profile = QWebEngineProfile.defaultProfile()
        remover_tipos = (QWebEngineProfile.MemoryAndDiskCache | QWebEngineProfile.LocalStorage | QWebEngineProfile.ServiceWorkers | QWebEngineProfile.Cookies | QWebEngineProfile.History)
        profile.removePersistentData(remover_tipos, QWebEngineProfile.SinceCreation)
        
        # NOVO: Limpa o histórico de arquivos
        self.historico = []
        self.salvar_historico()
        
        QMessageBox.information(self, "Limpeza Concluída", "Cache, cookies e histórico foram limpos com sucesso.")

    def carregar_sessao(self):
        if os.path.exists(ARQUIVO_SESSAO):
            try:
                with open(ARQUIVO_SESSAO, 'r', encoding='utf-8') as f:
                    urls_sessao = json.load(f)
                for url_str in urls_sessao:
                    if url_str != QUrl(URL_INICIAL).toString():
                        self.adicionar_nova_aba(QUrl(url_str), is_private=False)
                return bool(urls_sessao) 
            except Exception as e:
                return False
        return False
    
    def salvar_sessao(self):
        urls_sessao = []
        for i in range(self.tabs.count()):
            browser = self.tabs.widget(i)
            if not browser.page().profile().isOffTheRecord():
                urls_sessao.append(browser.url().toString())
        try:
            with open(ARQUIVO_SESSAO, 'w', encoding='utf-8') as f:
                json.dump(urls_sessao, f, indent=4)
        except Exception as e:
            print(f"Erro ao salvar a sessão: {e}")

    def closeEvent(self, event):
        self.salvar_sessao()
        self.salvar_historico()
        if self.mini_view:
            self.mini_view.close()
        event.accept()

    def carregar_favoritos(self):
        if os.path.exists(ARQUIVO_FAVORITOS):
            try:
                with open(ARQUIVO_FAVORITOS, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception as e:
                return []
        return []

    def salvar_favoritos(self):
        try:
            with open(ARQUIVO_FAVORITOS, 'w', encoding='utf-8') as f:
                json.dump(self.favoritos, f, indent=4)
        except Exception as e:
            print(f"Erro ao salvar favoritos: {e}")

    def adicionar_favorito(self):
        browser = self.tabs.currentWidget()
        if not browser: return
        url = browser.url().toString()
        title = browser.page().title() or url 
        novo_favorito = {"title": title, "url": url}
        if novo_favorito not in self.favoritos:
            self.favoritos.append(novo_favorito)
            self.salvar_favoritos()
            self.mostrar_menu_favoritos()
            QMessageBox.information(self, "Favorito Salvo", f"'{title}' adicionado aos favoritos!")
        else:
            QMessageBox.information(self, "Aviso", f"'{title}' já está nos favoritos.")

    def mostrar_menu_favoritos(self):
        menu = QMenu(self)
        if not self.favoritos:
            menu.addAction("Nenhum Favorito Salvo").setEnabled(False)
        else:
            # Lista para armazenar as ações, para poder adicionar separadores corretamente
            actions = [] 
            for i, favorito in enumerate(self.favoritos):
                # Ação principal para navegar
                action = QAction(favorito['title'], self)
                action.triggered.connect(lambda checked, url=favorito['url']: self.adicionar_nova_aba(QUrl(url), favorito['title']))
                actions.append(action)
                
                # Ação para remover
                remove_action = QAction(f"Remover '{favorito['title']}' ❌", self)
                # Note o uso de `lambda checked, fav=favorito:` para capturar o valor
                remove_action.triggered.connect(lambda checked, fav=favorito: self.remover_favorito(fav))
                actions.append(remove_action)
                
                if i < len(self.favoritos) - 1:
                    menu.addSeparator()

            for action in actions:
                menu.addAction(action)

        self.bookmark_menu_btn.setMenu(menu)

    def remover_favorito(self, favorito):
        # Ação para remover o favorito
        
        reply = QMessageBox.question(self, 'Confirmação',
            f"Tem certeza que deseja remover o favorito: '{favorito['title']}'?",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        
        if reply == QMessageBox.Yes:
            if favorito in self.favoritos:
                self.favoritos.remove(favorito)
                self.salvar_favoritos()
                QMessageBox.information(self, "Removido", f"'{favorito['title']}' foi removido.")
                self.mostrar_menu_favoritos() 

    # ====================================================================
    # --- MÉTODOS DE ESTILO (QSS) ---
    # ====================================================================

    def get_goiaba_dark_theme(self):
        style = """
            QMainWindow { background-color: #1a1a1a; }
            QToolBar { background-color: #111111; spacing: 10px; padding: 8px 10px; border: none; }
            QToolButton { border: none; padding: 8px 12px; border-radius: 6px; color: #e0e0e0; font-size: 14px; background-color: transparent; margin: 0px 1px; }
            QToolButton:hover { background-color: #388E3C; color: #ffffff; }
            QLineEdit { border: none; border-radius: 18px; padding: 8px 20px; background-color: #2c2c2c; color: #ffffff; font-size: 14px; min-height: 36px; }
            QTabWidget::pane { border-top: none; background-color: #1a1a1a; }
            QTabBar::tab { background: #111111; color: #a0a0a0; padding: 8px 20px; border: none; border-top-left-radius: 8px; border-top-right-radius: 8px; margin-right: 2px; font-weight: 500; }
            QTabBar::tab:selected { background: #1a1a1a; color: #ffffff; border-bottom: 3px solid #FF527D; }
            QTabBar::tab:hover { background: #222222; }
            QProgressBar { border: 1px solid #333333; border-radius: 5px; text-align: center; background-color: #242424; height: 8px; margin: 0px 5px; }
            QProgressBar::chunk { background-color: #FF527D; border-radius: 4px; }
            QMenu { background-color: #1a1a1a; color: #e0e0e0; border: 1px solid #388E3C; border-radius: 5px; }
            QMenu::item:selected { background-color: #388E3C; color: #ffffff; border-radius: 3px; }
        """
        return style


if __name__ == '__main__':
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling) 
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps)
    
    try:
        QApplication.setApplicationName(NOME_NAVEGADOR) 
        app = QApplication(sys.argv)
        window = NavegadorSimples()
        sys.exit(app.exec_())
    except Exception as e:
        print(f"Ocorreu um erro ao iniciar o navegador: {e}")
        sys.exit(1)