from PyQt5.QtWidgets import QWidget, QVBoxLayout
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure
import matplotlib.pyplot as plt
import numpy as np

plt.style.use("seaborn-v0_8-darkgrid")


class MplCanvas(FigureCanvas):
    """Widget de lienzo de Matplotlib para incrustar en PyQt5."""

    def __init__(self, parent=None, width=5, height=4, dpi=100):
        self.fig = Figure(figsize=(width, height), dpi=dpi)
        self.axes = self.fig.add_subplot(111)
        super(MplCanvas, self).__init__(self.fig)
        self.setParent(parent)

    def plot_diagram(self, title, y_label):
        """Configuración básica del gráfico."""
        self.axes.clear()
        self.axes.set_title(title, fontsize=12)
        self.axes.set_ylabel(y_label, fontsize=10)
        self.axes.grid(True, linestyle="--", alpha=0.6)

    def plot_schema(self, elem_limits, node_xs, node_restraints):
        """Dibuja un esquema simple de la viga y sus apoyos."""
        self.axes.clear()

        # Dibujar la viga como una línea horizontal
        min_x, max_x = min(node_xs), max(node_xs)
        self.axes.plot([min_x, max_x], [0, 0], color="black", lw=3)

        # Dibujar símbolos de apoyos
        marker_size = 10
        y_pos = 0

        for x, restraints in zip(node_xs, node_restraints):
            # restraints = [rx, ry, rz]
            if restraints[0] and restraints[1] and restraints[2]:  # Empotrado
                self.axes.plot(
                    [x, x], [-0.1, 0.1], "black", lw=3
                )  # Dibuja una línea vertical
                self.axes.plot(
                    [x, x - (max_x - min_x) * 0.02], [0.05, 0.05], "black", lw=1
                )  # Símbolo de tierra
                self.axes.plot([x, x - (max_x - min_x) * 0.02], [0, 0], "black", lw=1)
                self.axes.plot(
                    [x, x - (max_x - min_x) * 0.02], [-0.05, -0.05], "black", lw=1
                )
            elif restraints[1] and restraints[0]:  # Fijo (Pinned)
                self.axes.plot(
                    x,
                    y_pos,
                    "^",
                    markersize=marker_size,
                    color="red",
                    clip_on=False,
                    zorder=10,
                )
            elif restraints[1]:  # Simple (Roller)
                self.axes.plot(
                    x,
                    y_pos,
                    "o",
                    markersize=marker_size,
                    color="green",
                    fillstyle="none",
                    clip_on=False,
                    zorder=10,
                )

        # Dibujar límites de elementos (apoyos)
        for x_lim in elem_limits:
            self.axes.axvline(
                x_lim, color="gray", linestyle="--", lw=1, ymin=0.3, ymax=0.7
            )

        # Limpiar ejes
        self.axes.set_yticks([])
        self.axes.set_frame_on(False)
        self.axes.set_ylim(-0.5, 0.5)
        self.axes.set_xlabel("Posición (m)")
        self.fig.tight_layout()
        self.draw()

    def plot_data(
        self, x_data_list, y_data_list, elem_limits, node_xs, node_restraints
    ):
        """Dibuja los datos del diagrama."""
        all_y = []
        for x, y in zip(x_data_list, y_data_list):
            self.axes.plot(x, y, color="blue", lw=2)
            all_y.extend(y)

        # --- SE ELIMINA LA INVERSIÓN DEL EJE Y PARA DEFLEXIÓN ---
        # if "Deflexión" in self.axes.get_title():
        #     self.axes.invert_yaxis()

        # Dibujar línea base en y=0
        self.axes.axhline(0, color="black", lw=1.5)

        # Dibujar límites de elementos (apoyos)
        for x_lim in elem_limits:
            self.axes.axvline(x_lim, color="gray", linestyle="--", lw=1)

        # --- SE HA ELIMINADO EL CÓDIGO DE DIBUJO DE APOYOS DE AQUÍ ---

        # Encontrar y anotar max/min
        if all_y:
            y_min, y_max = min(all_y), max(all_y)
            x_min = x_data_list[np.argmin(all_y) // len(x_data_list[0])][
                np.argmin(all_y) % len(x_data_list[0])
            ]
            x_max = x_data_list[np.argmax(all_y) // len(x_data_list[0])][
                np.argmax(all_y) % len(x_data_list[0])
            ]

            if abs(y_max) > 1e-9:
                self.axes.annotate(
                    f"Max: {y_max:.2f}",
                    (x_max, y_max),
                    textcoords="offset points",
                    xytext=(0, 10),
                    ha="center",
                    fontsize=9,
                    color="green",
                )
            if abs(y_min) > 1e-9:
                self.axes.annotate(
                    f"Min: {y_min:.2f}",
                    (x_min, y_min),
                    textcoords="offset points",
                    xytext=(0, -15),
                    ha="center",
                    fontsize=9,
                    color="red",
                )

        self.fig.tight_layout()
        self.draw()


class PlotContainerWidget(QWidget):
    """Un widget contenedor para los 3 gráficos (V, M, delta)."""

    def __init__(self, parent=None):
        super(PlotContainerWidget, self).__init__(parent)
        layout = QVBoxLayout(self)

        # Nuevo Canvas para el Esquema
        self.canvas_schema = MplCanvas(self, height=1.2)

        self.canvas_V = MplCanvas(self, height=2.5)
        self.canvas_M = MplCanvas(self, height=2.5)
        self.canvas_delta = MplCanvas(self, height=2.5)

        layout.addWidget(self.canvas_schema)  # Añadido al TOPE
        layout.addWidget(self.canvas_V)
        layout.addWidget(self.canvas_M)
        layout.addWidget(self.canvas_delta)

        self.setLayout(layout)

    def update_plots(self, results):
        """Actualiza los tres gráficos con los nuevos resultados."""
        if not results or not results.diagram_data:
            return

        # Recopilar datos de todos los elementos
        all_x_V, all_y_V = [], []
        all_x_M, all_y_M = [], []
        all_x_delta, all_y_delta = [], []
        elem_limits = [
            results.structure.nodes[n_id].x for n_id in results.structure.nodes
        ]

        node_xs = []
        node_restraints = []
        for node in sorted(results.structure.nodes.values(), key=lambda n: n.x):
            node_xs.append(node.x)
            node_restraints.append(node.restraints)

        sorted_elements = sorted(
            results.structure.elements.values(), key=lambda e: e.start_node.x
        )

        for elem in sorted_elements:
            data = results.diagram_data[elem.id]
            all_x_V.append(data["x_abs"])
            all_y_V.append(data["V"])

            all_x_M.append(data["x_abs"])
            all_y_M.append(data["M"])

            all_x_delta.append(data["x_abs"])
            all_y_delta.append(data["delta"])

        # --- Plotear ---

        # 1. Esquema
        self.canvas_schema.plot_schema(elem_limits, node_xs, node_restraints)

        # 2. Cortante
        self.canvas_V.plot_diagram("Diagrama de Cortante (V)", "Cortante (kgf)")
        self.canvas_V.plot_data(all_x_V, all_y_V, elem_limits, node_xs, node_restraints)

        # 3. Momento
        self.canvas_M.plot_diagram("Diagrama de Momento (M)", "Momento (kgf-m)")
        self.canvas_M.plot_data(all_x_M, all_y_M, elem_limits, node_xs, node_restraints)

        # 4. Deflexión
        self.canvas_delta.plot_diagram("Diagrama de Deflexión (δ)", "Deflexión (m)")
        self.canvas_delta.plot_data(
            all_x_delta, all_y_delta, elem_limits, node_xs, node_restraints
        )
