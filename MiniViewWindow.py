import sys
from PyQt5.QtWidgets import QWidget, QVBoxLayout, QPushButton
from PyQt5.QtCore import Qt
from PyQt5.QtWebEngineWidgets import QWebEngineView, QWebEngineProfile

# A classe para a janela de visualização flutuante
class MiniViewWindow(QWidget):
    def __init__(self, original_browser):
        super().__init__()
        
        self.setWindowTitle("GOIABA Mini-View")
        self.setWindowIcon(original_browser.icon())
        self.setGeometry(100, 100, 500, 400) # Tamanho padrão
        
        # CHAVE 1: Faz a janela flutuar SEMPRE NO TOPO
        self.setWindowFlags(Qt.WindowStaysOnTopHint | Qt.FramelessWindowHint)
        
        # Clona o perfil para manter a sessão (cookies, login, etc.)
        profile = original_browser.page().profile()
        
        # Cria um novo QWebEngineView que será o "espelho"
        self.browser = QWebEngineView(profile)
        
        # CHAVE 2: Faz o browser clonado navegar para a mesma URL
        self.browser.setUrl(original_browser.url())
        
        # Layout da janela
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self.browser)
        
        # Adiciona um botão de fechar para conveniência (estilo moderno)
        close_btn = QPushButton("❌ Fechar Mini-View")
        close_btn.setStyleSheet("""
            QPushButton {
                background-color: #FF527D; /* Rosa Goiaba */
                color: white;
                border: none;
                padding: 5px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #C74263;
            }
        """)
        close_btn.clicked.connect(self.close)
        
        layout.addWidget(close_btn)
        
        self.setLayout(layout)
        self.show()

# Este bloco só é necessário se você quiser testar a janela isoladamente
if __name__ == '__main__':
    app = QApplication(sys.argv)
    
    # Simula um QWebEngineView para testar
    dummy_browser = QWebEngineView()
    dummy_browser.setUrl(QUrl("https://duckduckgo.com"))
    
    window = MiniViewWindow(dummy_browser)
    sys.exit(app.exec_())