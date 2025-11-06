import numpy as np
from .structure import Structure, BeamElement, Node


class AnalysisResults:
    """Almacena todos los resultados del análisis."""

    def __init__(self):
        self.global_displacements = None
        self.reactions = None
        self.element_forces = {}  # {elem_id: {"forces": [P1, V1, M1, P2, V2, M2]}}
        self.diagram_data = {}  # {elem_id: {"x": [], "V": [], "M": [], "delta": []}}
        self.structure = None


class StiffnessSolver:
    """Implementa el método de rigideces para analizar la estructura."""

    def __init__(self, structure):
        self.structure = structure
        self.structure.define_dofs()  # Asigna GL

        self.total_dofs = self.structure.total_dofs
        self.num_free_dofs = len(self.structure.dof_free)

        self.K_global = np.zeros((self.total_dofs, self.total_dofs))
        self.F_global = np.zeros(self.total_dofs)
        self.U_global = np.zeros(self.total_dofs)
        self.Reactions = np.zeros(self.total_dofs)

    def assemble_global_matrices(self):
        """Ensambla la Matriz de Rigidez Global (K) y el Vector de Cargas (F)."""

        for elem in self.structure.elements.values():
            k_local = elem.get_local_stiffness_matrix()
            fem_local = elem.get_fixed_end_forces()

            # Mapeo de GL locales a globales
            dof_map = [*elem.start_node.dof_map, *elem.end_node.dof_map]

            for i in range(6):
                global_i = dof_map[i]
                if global_i == -1:
                    continue  # GL no válido (debería estar asignado)

                # Ensamblar Vector de Cargas Global (F = -FEM)
                # Las cargas equivalentes son opuestas a las fuerzas de empotramiento
                self.F_global[global_i] += -fem_local[i]

                for j in range(6):
                    global_j = dof_map[j]
                    if global_j == -1:
                        continue

                    # Ensamblar Matriz de Rigidez Global
                    self.K_global[global_i, global_j] += k_local[i, j]

        # Añadir cargas nodales (si las hubiera)
        for node in self.structure.nodes.values():
            for i in range(3):
                global_dof = node.dof_map[i]
                self.F_global[global_dof] += node.nodal_load[i]

    def solve(self):
        """Resuelve el sistema de ecuaciones para encontrar desplazamientos."""

        # Particionamiento de matrices
        free = self.structure.dof_free
        restr = self.structure.dof_restrained

        # K_ff * U_f = F_f
        K_ff = self.K_global[np.ix_(free, free)]
        F_f = self.F_global[np.ix_(free)]

        # Resolver para desplazamientos libres (U_f)
        try:
            U_f = np.linalg.solve(K_ff, F_f)
        except np.linalg.LinAlgError:
            print(
                "Error: La matriz de rigidez es singular. La estructura puede ser inestable."
            )
            return None

        # Reconstruir el vector de desplazamientos global
        for i, dof in enumerate(free):
            self.U_global[dof] = U_f[i]

        # Calcular Reacciones (R_r = K_rf * U_f - F_r)
        # F_r es el vector de cargas equivalentes en los apoyos
        K_rf = self.K_global[np.ix_(restr, free)]
        F_r = self.F_global[np.ix_(restr)]

        self.Reactions = K_rf @ U_f + F_r  # F_r ya es -FEM_r

        # Creamos objeto de resultados
        results = AnalysisResults()
        results.global_displacements = self.U_global

        # Mapeamos reacciones a nodos
        reactions_map = {}
        idx = 0
        for dof in restr:
            # Encontrar a qué nodo y GL pertenece este 'dof'
            for node in self.structure.nodes.values():
                if dof in node.dof_map:
                    dof_local_idx = node.dof_map.index(dof)
                    if node.id not in reactions_map:
                        reactions_map[node.id] = [0, 0, 0]

                    # Guardamos la reacción. Multiplicamos por -1 porque
                    # R = K_rf*U_f + F_r, pero F_r = -FEM_r.
                    # La reacción física es opuesta a la fuerza interna del apoyo.
                    # O más simple: self.Reactions ya es R = K_rf*U_f + F_eq_r
                    reactions_map[node.id][dof_local_idx] = self.Reactions[idx]
            idx += 1

        results.reactions = reactions_map
        results.structure = self.structure  # Guardamos la estructura

        self.calculate_element_forces(results)
        self.generate_diagram_data(results)

        return results

    def calculate_element_forces(self, results):
        """Calcula las fuerzas internas (P, V, M) en los extremos de cada elemento."""

        for elem in self.structure.elements.values():
            dof_map = [*elem.start_node.dof_map, *elem.end_node.dof_map]

            # Obtener vector de desplazamiento local del elemento
            u_local = np.array([self.U_global[dof] for dof in dof_map])

            # Calcular fuerzas internas: f = k * u
            f_internal = elem.get_local_stiffness_matrix() @ u_local

            # Sumar fuerzas de empotramiento: F_total = f + FEM
            fem_local = elem.get_fixed_end_forces()

            F_total = f_internal + fem_local

            results.element_forces[elem.id] = {"forces": F_total}

    def generate_diagram_data(self, results, num_points=50):
        """Genera puntos (x, y) para los diagramas de V, M y deflexión."""

        for elem in self.structure.elements.values():
            L = elem.length
            E = elem.E
            I = elem.I

            # Carga distribuida (simplificado a la primera carga)
            w = elem.loads[0] if elem.loads else 0.0

            # Fuerzas en extremos (en coordenadas locales del elemento)
            # F_total = [P1, V1, M1, P2, V2, M2]
            forces = results.element_forces[elem.id]["forces"]
            V1 = forces[1]
            M1 = forces[2]

            # Desplazamientos en extremos (locales del elemento)
            dof_map = [*elem.start_node.dof_map, *elem.end_node.dof_map]
            u_global = results.global_displacements
            v1 = u_global[dof_map[1]]
            theta1 = u_global[dof_map[2]]
            v2 = u_global[dof_map[4]]
            theta2 = u_global[dof_map[5]]

            x_abs_start = elem.start_node.x
            x_rel = np.linspace(0, L, num_points)
            x_abs = x_rel + x_abs_start

            # Ecuaciones de viga
            V_x = V1 - w * x_rel

            # CORRECCIÓN: El momento interno M(x) es -M1 + V1*x - (w*x^2)/2
            # M1 (forces[2]) es el momento externo CCW+ en el nodo.
            # Un M1 externo positivo (CCW) causa un momento interno negativo (hogging).
            M_x = -M1 + V1 * x_rel - (w * x_rel**2) / 2

            # Ecuación de deflexión (usando funciones de forma cúbicas)
            x_norm = x_rel / L
            N1 = 1 - 3 * x_norm**2 + 2 * x_norm**3
            N2 = L * (x_norm - 2 * x_norm**2 + x_norm**3)
            N3 = 3 * x_norm**2 - 2 * x_norm**3
            N4 = L * (-(x_norm**2) + x_norm**3)

            delta_x = N1 * v1 + N2 * theta1 + N3 * v2 + N4 * theta2

            results.diagram_data[elem.id] = {
                "x_abs": x_abs,
                "x_rel": x_rel,
                "V": V_x,
                "M": M_x,
                "delta": delta_x,
            }
