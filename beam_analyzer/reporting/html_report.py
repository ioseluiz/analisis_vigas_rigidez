from jinja2 import Environment, FileSystemLoader, select_autoescape
import os
import base64
import io
import matplotlib.pyplot as plt


def create_html_report(filename, results):
    """
    Crea un reporte básico en HTML con los resultados.
    (Esta es una implementación inicial).
    """

    # Generar gráficos y convertirlos a base64
    images_base64 = {}
    diagrams_to_plot = [
        ("Diagrama de Cortante (V)", "V (kgf)", "V"),
        ("Diagrama de Momento (M)", "M (kgf-m)", "M"),
        ("Diagrama de Deflexión (δ)", "δ (m)", "delta"),
    ]

    for title, ylabel, key in diagrams_to_plot:
        fig, ax = plt.subplots(figsize=(8, 4))
        for elem in sorted(
            results.structure.elements.values(), key=lambda e: e.start_node.x
        ):
            data = results.diagram_data[elem.id]
            ax.plot(data["x_abs"], data[key], "b-")
        ax.set_title(title)
        ax.set_ylabel(ylabel)
        ax.grid(True)
        ax.axhline(0, color="black", lw=1)

        # --- SE ELIMINA LA INVERSIÓN DE EJES ---
        # if key == 'M' or key == 'delta':
        #     ax.invert_yaxis()

        fig.tight_layout()

        img_buffer = io.BytesIO()
        fig.savefig(img_buffer, format="png", dpi=100)
        img_buffer.seek(0)

        images_base64[key] = base64.b64encode(img_buffer.getvalue()).decode("utf-8")
        plt.close(fig)

    # Datos para la plantilla
    context = {
        "reactions": sorted(results.reactions.items()),
        "images": images_base64,
        "structure": results.structure,
    }

    # Plantilla HTML (simple, incrustada)
    html_template_str = """
    <!DOCTYPE html>
    <html lang="es">
    <head>
        <meta charset="UTF-8">
        <title>Reporte de Análisis de Viga</title>
        <style>
            body { font-family: Arial, sans-serif; margin: 20px; line-height: 1.6; }
            h1, h2 { color: #333; border-bottom: 2px solid #0056b3; padding-bottom: 5px; }
            table { border-collapse: collapse; width: 60%; margin-top: 20px; }
            th, td { border: 1px solid #ddd; padding: 8px; text-align: right; }
            th { background-color: #f2f2f2; text-align: center; }
            .content { max-width: 1000px; margin: auto; }
            .diagram { margin-top: 20px; }
            img { max-width: 100%; height: auto; border: 1px solid #ccc; }
        </style>
    </head>
    <body>
        <div class="content">
            <h1>Reporte de Análisis de Viga 2D</h1>
            
            <h2>Reacciones en Apoyos</h2>
            <table>
                <tr>
                    <th>Nodo ID</th>
                    <th>Reacción X (kgf)</th>
                    <th>Reacción Y (kgf)</th>
                    <th>Momento Z (kgf-m)</th>
                </tr>
                {% for node_id, forces in reactions %}
                <tr>
                    <td style="text-align:center;">N{{ node_id }}</td>
                    <td>{{ "%.2f"|format(forces[0]) }}</td>
                    <td>{{ "%.2f"|format(forces[1]) }}</td>
                    <td>{{ "%.2f"|format(forces[2]) }}</td>
                </tr>
                {% endfor %}
            </table>
            
            <h2>Diagramas</h2>
            <div class="diagram">
                <h3>Diagrama de Cortante (V)</h3>
                <img src="data:image/png;base64,{{ images.V }}" alt="Diagrama de Cortante">
            </div>
            <div class="diagram">
                <h3>Diagrama de Momento (M)</h3>
                <img src="data:image/png;base64,{{ images.M }}" alt="Diagrama de Momento">
            </div>
            <div class="diagram">
                <h3>Diagrama de Deflexión (δ)</h3>
                <img src="data:image/png;base64,{{ images.delta }}" alt="Diagrama de Deflexión">
            </div>
        </div>
    </body>
    </html>
    """

    # Usar Jinja2 para renderizar la plantilla
    # (FileSystemLoader no es necesario si la plantilla está incrustada)
    env = Environment(loader=None, autoescape=select_autoescape(["html"]))
    template = env.from_string(html_template_str)

    html_output = template.render(context)

    with open(filename, "w", encoding="utf-8") as f:
        f.write(html_output)
