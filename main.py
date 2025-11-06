import sys
from PyQt5.QtWidgets import QApplication
from beam_analyzer.ui.ui_main_window import MainWindow

if __name__ == "__main__":
    # Punto de entrada principal de la aplicación
    app = QApplication(sys.argv)

    # Crea y muestra la ventana principal
    main_window = MainWindow()
    main_window.show()

    # Inicia el bucle de eventos de la aplicación
    sys.exit(app.exec_())
