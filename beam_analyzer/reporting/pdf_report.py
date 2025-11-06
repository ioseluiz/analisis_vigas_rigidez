from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import inch
import io
import matplotlib.pyplot as plt


def create_pdf_report(filename, results):
    """
    Crea un reporte básico en PDF con los resultados.
    (Esta es una implementación inicial).
    """
    doc = SimpleDocTemplate(filename, pagesize=letter)
    story = []
    styles = getSampleStyleSheet()

    story.append(Paragraph("Reporte de Análisis de Viga 2D", styles["h1"]))
    story.append(Spacer(1, 12))

    # --- 1. Reacciones ---
    story.append(Paragraph("Reacciones en Apoyos", styles["h2"]))

    reactions_data = [["Nodo ID", "Rx (kgf)", "Ry (kgf)", "Mz (kgf-m)"]]
    for node_id, forces in sorted(results.reactions.items()):
        reactions_data.append(
            [f"N{node_id}", f"{forces[0]:.2f}", f"{forces[1]:.2f}", f"{forces[2]:.2f}"]
        )

    # (Aquí se podría usar una Tabla de ReportLab, pero por simplicidad usamos texto)
    for row in reactions_data:
        story.append(
            Paragraph(
                f"{row[0]:<10} | {row[1]:<15} | {row[2]:<15} | {row[3]:<15}",
                styles["Code"],
            )
        )

    story.append(Spacer(1, 24))

    # --- 2. Diagramas (como imágenes) ---
    story.append(Paragraph("Diagramas", styles["h2"]))

    # Re-generar gráficos para el PDF
    diagrams_to_plot = [
        ("Diagrama de Cortante (V)", "V (kgf)", "V"),
        ("Diagrama de Momento (M)", "M (kgf-m)", "M"),
        ("Diagrama de Deflexión (δ)", "δ (m)", "delta"),
    ]

    for title, ylabel, key in diagrams_to_plot:
        fig, ax = plt.subplots(figsize=(7, 3))  # Tamaño para el PDF

        all_y = []
        for elem in sorted(
            results.structure.elements.values(), key=lambda e: e.start_node.x
        ):
            data = results.diagram_data[elem.id]
            ax.plot(data["x_abs"], data[key], "b-")
            all_y.extend(data[key])

        ax.set_title(title)
        ax.set_ylabel(ylabel)
        ax.grid(True)
        ax.axhline(0, color="black", lw=1)

        # --- SE ELIMINA LA INVERSIÓN DE EJES ---
        # if key == 'M' or key == 'delta':
        #     ax.invert_yaxis()

        fig.tight_layout()

        # Guardar gráfico en un buffer de memoria
        img_buffer = io.BytesIO()
        fig.savefig(img_buffer, format="png", dpi=150)
        img_buffer.seek(0)

        story.append(Image(img_buffer, width=6 * inch, height=2.5 * inch))
        story.append(Spacer(1, 12))
        plt.close(fig)  # Cerrar la figura

    try:
        doc.build(story)
    except Exception as e:
        print(f"Error al construir PDF: {e}")
        # Intentar de nuevo con un mensaje de error simple
        story = [
            Paragraph(
                "Error al generar gráficos. Reporte incompleto.", styles["Normal"]
            )
        ]
        doc.build(story)
