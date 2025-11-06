import sys
import numpy as np
from PyQt5.QtWidgets import (
    QMainWindow,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QPushButton,
    QApplication,
    QTabWidget,
    QGridLayout,
    QLabel,
    QLineEdit,
    QSpinBox,
    QGroupBox,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QCheckBox,
    QComboBox,
    QMessageBox,
    QFileDialog,
    QScrollArea,
)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont

from beam_analyzer.ui.plot_widgets import PlotContainerWidget
from beam_analyzer.core.structure import Structure
from beam_analyzer.core.analysis import StiffnessSolver
from beam_analyzer.reporting.pdf_report import create_pdf_report
from beam_analyzer.reporting.html_report import create_html_report


class MainWindow(QMainWindow):
    """Ventana principal de la aplicación."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Analizador de Vigas 2D - Método de Rigideces")
        self.setGeometry(100, 100, 1400, 800)

        self.structure = Structure()
        self.analysis_results = None

        # Configurar widget central y layout
        self.central_widget = QWidget()
        self.setCentralWidget(self.central_widget)
        self.main_layout = QHBoxLayout(self.central_widget)

        # Panel Izquierdo (Entradas)
        self.left_panel = QWidget()
        self.left_layout = QVBoxLayout(self.left_panel)
        self.left_panel.setMinimumWidth(450)
        self.left_panel.setMaximumWidth(600)

        # Panel Derecho (Salidas)
        self.right_panel = QTabWidget()

        self.main_layout.addWidget(self.left_panel, 1)
        self.main_layout.addWidget(self.right_panel, 3)

        # --- Construir Panel Izquierdo ---
        self.build_left_panel()

        # --- Construir Panel Derecho ---
        self.build_right_panel()

    def build_left_panel(self):
        """Construye el panel de entrada de datos."""

        # --- Grupo 1: Definición de Claros (Spans) ---
        group_spans = QGroupBox("1. Definición de Claros")
        layout_spans = QVBoxLayout()

        layout_spans_controls = QHBoxLayout()
        layout_spans_controls.addWidget(QLabel("Número de Claros:"))
        self.spin_num_spans = QSpinBox()
        self.spin_num_spans.setMinimum(1)
        self.spin_num_spans.setValue(2)
        layout_spans_controls.addWidget(self.spin_num_spans)

        self.btn_generate_tables = QPushButton("Generar Tablas")
        self.btn_generate_tables.clicked.connect(self.populate_input_tables)
        layout_spans_controls.addWidget(self.btn_generate_tables)
        layout_spans.addLayout(layout_spans_controls)

        # Tabla de Claros (Elementos)
        self.table_spans = QTableWidget(0, 4)
        self.table_spans.setHorizontalHeaderLabels(
            ["Longitud (m)", "E (kgf/m²)", "Inercia (m⁴)", "Área (m²)"]
        )
        self.table_spans.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        layout_spans.addWidget(self.table_spans)
        group_spans.setLayout(layout_spans)

        # --- Grupo 2: Definición de Apoyos (Nodos) ---
        group_nodes = QGroupBox("2. Definición de Apoyos (Nodos)")
        layout_nodes = QVBoxLayout()

        self.table_nodes = QTableWidget(0, 4)
        self.table_nodes.setHorizontalHeaderLabels(
            ["Nodo ID", "Restr. X (Ux)", "Restr. Y (Uy)", "Restr. Rot (Rz)"]
        )
        self.table_nodes.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table_nodes.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeToContents
        )
        layout_nodes.addWidget(self.table_nodes)
        group_nodes.setLayout(layout_nodes)

        # --- Grupo 3: Definición de Cargas ---
        group_loads = QGroupBox("3. Cargas Distribuidas")
        layout_loads = QVBoxLayout()

        self.table_loads = QTableWidget(0, 2)
        self.table_loads.setHorizontalHeaderLabels(
            ["Claro ID (Elemento)", "Carga (w) (kgf/m)"]
        )
        self.table_loads.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        layout_loads.addWidget(self.table_loads)
        group_loads.setLayout(layout_loads)

        # --- Grupo 4: Acciones ---
        group_actions = QGroupBox("4. Acciones")
        layout_actions = QHBoxLayout()

        self.btn_analyze = QPushButton("Analizar Estructura")
        self.btn_analyze.setFont(QFont("Arial", 12, QFont.Bold))
        self.btn_analyze.clicked.connect(self.run_analysis)
        layout_actions.addWidget(self.btn_analyze)

        self.btn_report = QPushButton("Generar Reporte")
        self.btn_report.clicked.connect(self.generate_report)
        self.btn_report.setEnabled(False)  # Deshabilitado hasta analizar
        layout_actions.addWidget(self.btn_report)
        group_actions.setLayout(layout_actions)

        # Ensamblar panel izquierdo
        self.left_layout.addWidget(group_spans)
        self.left_layout.addWidget(group_nodes)
        self.left_layout.addWidget(group_loads)
        self.left_layout.addStretch(1)
        self.left_layout.addWidget(group_actions)

        # Inicializar tablas con valores por defecto
        self.populate_input_tables()

    def build_right_panel(self):
        """Construye el panel de salida de resultados (pestañas)."""

        # Pestaña 1: Diagramas
        self.tab_diagrams = QWidget()
        layout_diagrams = QVBoxLayout(self.tab_diagrams)
        # Usamos QScrollArea para los gráficos
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        self.plot_widget_container = PlotContainerWidget()
        scroll_area.setWidget(self.plot_widget_container)
        layout_diagrams.addWidget(scroll_area)
        self.right_panel.addTab(self.tab_diagrams, "Diagramas (V, M, δ)")

        # Pestaña 2: Reacciones
        self.tab_reactions = QWidget()
        layout_reactions = QVBoxLayout(self.tab_reactions)
        self.table_reactions = QTableWidget(0, 4)
        self.table_reactions.setHorizontalHeaderLabels(
            ["Nodo ID", "Reacción X (kgf)", "Reacción Y (kgf)", "Momento Z (kgf-m)"]
        )
        self.table_reactions.horizontalHeader().setSectionResizeMode(
            QHeaderView.Stretch
        )
        self.table_reactions.setEditTriggers(QTableWidget.NoEditTriggers)
        layout_reactions.addWidget(self.table_reactions)
        self.right_panel.addTab(self.tab_reactions, "Reacciones")

    def populate_input_tables(self):
        """Llena las tablas de entrada basado en el número de claros."""
        num_spans = self.spin_num_spans.value()
        num_nodes = num_spans + 1

        # --- Tabla de Claros (Elementos) ---
        self.table_spans.setRowCount(num_spans)
        # Valores por defecto (ej. Acero)
        default_E = "2.1e10"  # kgf/m^2
        default_I = "0.0001"  # m^4
        default_A = "0.01"  # m^2
        default_L = "5.0"  # m

        for i in range(num_spans):
            self.table_spans.setItem(i, 0, QTableWidgetItem(default_L))
            self.table_spans.setItem(i, 1, QTableWidgetItem(default_E))
            self.table_spans.setItem(i, 2, QTableWidgetItem(default_I))
            self.table_spans.setItem(i, 3, QTableWidgetItem(default_A))

        # --- Tabla de Nodos (Apoyos) ---
        self.table_nodes.setRowCount(num_nodes)
        for i in range(num_nodes):
            # Columna 0: Nodo ID
            item_id = QTableWidgetItem(f"N{i}")
            item_id.setFlags(item_id.flags() & ~Qt.ItemIsEditable)
            self.table_nodes.setItem(i, 0, item_id)

            # Columnas 1-3: Checkboxes de Restricción
            for j in range(1, 4):
                cb_widget = QWidget()
                cb_layout = QHBoxLayout(cb_widget)
                cb = QCheckBox()
                cb_layout.addWidget(cb)
                cb_layout.setAlignment(Qt.AlignCenter)
                cb_layout.setContentsMargins(0, 0, 0, 0)
                self.table_nodes.setCellWidget(i, j, cb_widget)

            # Setear apoyos por defecto (ESTRUCTURA ESTABLE E INDETERMINADA):
            if i == 0:
                # Nodo 0: Empotrado (Fixed)
                self.get_node_checkbox(0, 1).setChecked(True)  # Rx
                self.get_node_checkbox(0, 2).setChecked(True)  # Ry
                self.get_node_checkbox(0, 3).setChecked(True)  # Rz
            elif i == num_nodes - 1:
                # Nodo final: Articulado (Pinned)
                self.get_node_checkbox(i, 1).setChecked(True)  # Rx
                self.get_node_checkbox(i, 2).setChecked(True)  # Ry
            else:
                # Nodos intermedios: Simple (Roller)
                self.get_node_checkbox(i, 2).setChecked(True)  # Ry

        # --- Tabla de Cargas ---
        self.table_loads.setRowCount(num_spans)
        for i in range(num_spans):
            # Columna 0: Claro ID
            item_id = QTableWidgetItem(f"Claro {i}")
            item_id.setFlags(item_id.flags() & ~Qt.ItemIsEditable)
            self.table_loads.setItem(i, 0, item_id)
            # Columna 1: Carga w
            self.table_loads.setItem(i, 1, QTableWidgetItem("1000.0"))  # 1000 kgf/m

    def get_node_checkbox(self, row, col):
        """Helper para obtener el QCheckBox de la celda de la tabla de nodos."""
        cell_widget = self.table_nodes.cellWidget(row, col)
        return cell_widget.findChild(QCheckBox)

    def parse_inputs(self):
        """Lee los datos de las tablas y crea el objeto Structure."""
        try:
            self.structure = Structure()

            # 1. Leer Nodos y Claros
            num_spans = self.table_spans.rowCount()
            current_x = 0.0

            # Añadir primer nodo
            self.structure.add_node(id=0, x_coord=current_x)

            for i in range(num_spans):
                # Leer datos del claro
                L = float(self.table_spans.item(i, 0).text())
                E = float(self.table_spans.item(i, 1).text())
                I = float(self.table_spans.item(i, 2).text())
                A = float(self.table_spans.item(i, 3).text())

                if L <= 0:
                    raise ValueError(f"La longitud del claro {i} debe ser positiva.")

                # Añadir nodo final del claro
                current_x += L
                self.structure.add_node(id=i + 1, x_coord=current_x)

                # Añadir elemento (claro)
                self.structure.add_element(
                    id=i, start_node_id=i, end_node_id=i + 1, E=E, I=I, A=A
                )

            # 2. Leer Apoyos (Nodos)
            num_nodes = self.table_nodes.rowCount()
            if num_nodes != len(self.structure.nodes):
                raise ValueError("Inconsistencia en el número de nodos.")

            for i in range(num_nodes):
                node = self.structure.nodes[i]
                rx = self.get_node_checkbox(i, 1).isChecked()
                ry = self.get_node_checkbox(i, 2).isChecked()
                rz = self.get_node_checkbox(i, 3).isChecked()
                node.set_restraints(rx, ry, rz)

            # 3. Leer Cargas
            for i in range(num_spans):
                w_str = self.table_loads.item(i, 1).text()
                w = float(w_str) if w_str else 0.0

                if w != 0.0:
                    element = self.structure.elements[i]
                    element.add_distributed_load(w)

            return True

        except Exception as e:
            QMessageBox.critical(
                self, "Error de Entrada", f"Error al leer los datos de entrada:\n{e}"
            )
            return False

    def run_analysis(self):
        """Ejecuta el análisis de la estructura."""

        # 1. Leer y validar datos de entrada
        if not self.parse_inputs():
            return

        # 2. Instanciar y ejecutar el solver
        try:
            solver = StiffnessSolver(self.structure)
            solver.assemble_global_matrices()
            self.analysis_results = solver.solve()

            if self.analysis_results is None:
                raise Exception(
                    "El análisis falló. Revise la estabilidad de la estructura (apoyos)."
                )

        except Exception as e:
            QMessageBox.critical(
                self, "Error de Análisis", f"Ocurrió un error durante el cálculo:\n{e}"
            )
            self.btn_report.setEnabled(False)
            return

        # 3. Mostrar resultados
        self.populate_reaction_table()
        self.plot_widget_container.update_plots(self.analysis_results)

        # 4. Habilitar reporte
        self.btn_report.setEnabled(True)
        self.right_panel.setCurrentIndex(0)  # Cambiar a la pestaña de diagramas
        QMessageBox.information(
            self, "Análisis Completo", "El análisis se completó exitosamente."
        )

    def populate_reaction_table(self):
        """Llena la tabla de reacciones con los resultados."""
        if self.analysis_results is None:
            return

        reactions = self.analysis_results.reactions
        self.table_reactions.setRowCount(len(reactions))

        row = 0
        for node_id, forces in sorted(reactions.items()):
            rx, ry, mz = forces

            self.table_reactions.setItem(row, 0, QTableWidgetItem(f"N{node_id}"))
            self.table_reactions.setItem(row, 1, QTableWidgetItem(f"{rx:.2f}"))
            self.table_reactions.setItem(row, 2, QTableWidgetItem(f"{ry:.2f}"))
            self.table_reactions.setItem(row, 3, QTableWidgetItem(f"{mz:.2f}"))
            row += 1

    def generate_report(self):
        """Genera los reportes PDF y HTML."""
        if not self.analysis_results:
            QMessageBox.warning(
                self, "Sin Resultados", "Debe ejecutar el análisis primero."
            )
            return

        # Pedir al usuario la ubicación base del archivo
        options = QFileDialog.Options()
        fileName, _ = QFileDialog.getSaveFileName(
            self,
            "Guardar Reporte",
            "Reporte_Analisis_Viga",
            "Todos los Archivos (*)",
            options=options,
        )

        if fileName:
            try:
                # Generar PDF
                pdf_filename = fileName + ".pdf"
                create_pdf_report(pdf_filename, self.analysis_results)

                # Generar HTML
                html_filename = fileName + ".html"
                create_html_report(html_filename, self.analysis_results)

                QMessageBox.information(
                    self,
                    "Reporte Generado",
                    f"Reportes guardados como:\n{pdf_filename}\n{html_filename}",
                )

            except Exception as e:
                QMessageBox.critical(
                    self, "Error de Reporte", f"No se pudo generar el reporte:\n{e}"
                )
