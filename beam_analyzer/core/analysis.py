import numpy as np
from .structure import Structure


class AnalysisResults:
    """
    Clase contenedora para los resultados del análisis.
    """

    def __init__(
        self, structure, displacements, reactions, element_forces, diagram_data
    ):
        self.structure = structure
        self.displacements = displacements  # Desplazamientos nodales [Ux, Uy, Rz]
        self.reactions = reactions  # Reacciones nodales [Fx, Fy, Mz]
        self.element_forces = element_forces  # Fuerzas en extremos de elementos
        self.diagram_data = diagram_data  # Puntos (x, y) para V, M, delta


class StiffnessSolver:
    """
    Implementa el Método de Rigideces para analizar la estructura.
    """

    def __init__(self, structure: Structure):
        self.structure = structure
        self.K_global = None
        self.F_global = None
        self.FEM_global = None
        self.U_global = None
        self.Reactions = None
        self.total_dofs = 0

    def assemble_global_matrices(self):
        """
        Ensambla la matriz de rigidez global (K) y el vector de fuerzas global (F)
        a partir de los elementos de la estructura.
        """
        # 1. Asignar Grados de Libertad (GL)
        self.structure.define_dofs()
        self.total_dofs = self.structure.total_dofs

        # 2. Inicializar K y F globales
        self.K_global = np.zeros((self.total_dofs, self.total_dofs))
        self.F_global = np.zeros(
            self.total_dofs
        )  # Vector de Cargas Nodales Equivalentes
        self.FEM_global = np.zeros(
            self.total_dofs
        )  # Vector de Fuerzas de Empotramiento

        # 3. Ensamblar K y F para cada elemento
        for elem in self.structure.elements.values():
            k_local = elem.get_local_stiffness_matrix()
            fem_local = elem.get_fixed_end_forces()

            # Mapeo de GL locales a globales
            dof_map = [*elem.start_node.dof_map, *elem.end_node.dof_map]

            # Ensamblaje (scatter)
            for i in range(6):
                global_i = dof_map[i]

                # Sumar al vector FEM global
                self.FEM_global[global_i] += fem_local[i]

                for j in range(6):
                    global_j = dof_map[j]
                    # Sumar a la matriz K global
                    self.K_global[global_i, global_j] += k_local[i, j]

        # 4. Crear vector de cargas global F = P - FEM
        #    (Asumiendo P = 0 por ahora, F = -FEM)
        # TODO: Añadir cargas nodales P

        # F_global es el vector de cargas nodales equivalentes (P_equiv = P_nodal - FEM)
        # Por ahora P_nodal = 0, así que F_global = -FEM_global
        self.F_global = -self.FEM_global

    def solve(self):
        """
        Resuelve el sistema de ecuaciones [K]{U} = {F}
        para encontrar desplazamientos y reacciones.
        """
        if self.K_global is None:
            raise Exception(
                "Se debe ensamblar las matrices primero (call assemble_global_matrices())."
            )

        free_dofs = self.structure.dof_free
        restr_dofs = self.structure.dof_restrained

        # Particionamiento de la matriz
        # [ K_ff  K_fr ] [ U_f ] = [ F_f ]
        # [ K_rf  K_rr ] [ U_r ] = [ F_r + R_r ]

        K_ff = self.K_global[np.ix_(free_dofs, free_dofs)]
        K_fr = self.K_global[np.ix_(free_dofs, restr_dofs)]
        K_rf = self.K_global[np.ix_(restr_dofs, free_dofs)]
        K_rr = self.K_global[np.ix_(restr_dofs, restr_dofs)]

        F_f = self.F_global[np.ix_(free_dofs)]
        F_r = self.F_global[np.ix_(restr_dofs)]

        # Asumimos U_r (desplazamientos en apoyos) = 0
        # 1. Resolver para desplazamientos libres (U_f)
        # K_ff * U_f = F_f
        try:
            U_f = np.linalg.solve(K_ff, F_f)
        except np.linalg.LinAlgError:
            print("Error: Matriz de rigidez singular. La estructura es inestable.")
            return None

        # 2. Resolver para Reacciones (R_r)
        # K_rf * U_f = F_r + R_r  =>  R_r = K_rf * U_f - F_r

        # El F_r ya tiene el signo negativo de los FEMs
        # R + F_r = K_rf @ U_f  (Donde F_r es la carga nodal aplicada, que es -FEM)
        # R = K_rf @ U_f - F_r
        self.Reactions = K_rf @ U_f - F_r  # CORREGIDO (era +)

        # 3. Ensamblar vector de desplazamientos global U
        self.U_global = np.zeros(self.total_dofs)
        np.put(self.U_global, free_dofs, U_f)
        # np.put(self.U_global, restr_dofs, 0.0) # Ya es cero por defecto

        # --- Post-Procesamiento ---

        # Mapear desplazamientos globales a nodos
        displacements_map = {}
        for node in self.structure.nodes.values():
            dof_map = node.dof_map
            displacements_map[node.id] = self.U_global[dof_map]

        # Mapear reacciones globales a nodos
        reactions_map = {}
        # Inicializar todas las reacciones a 0
        for node in self.structure.nodes.values():
            reactions_map[node.id] = np.zeros(3)
        # Asignar las reacciones calculadas (solo existen en GL restringidos)
        restr_dof_indices = {dof: i for i, dof in enumerate(restr_dofs)}
        for node in self.structure.nodes.values():
            for i in range(3):  # Ux, Uy, Rz
                if node.restraints[i]:  # Si está restringido
                    global_dof = node.dof_map[i]
                    if global_dof in restr_dof_indices:
                        reac_index = restr_dof_indices[global_dof]
                        reactions_map[node.id][i] = self.Reactions[reac_index]

        # Calcular fuerzas en extremos de elementos y datos de diagramas
        element_forces_map = {}
        diagram_data_map = {}

        for elem in self.structure.elements.values():
            dof_map = [*elem.start_node.dof_map, *elem.end_node.dof_map]

            # u_elem = Desplazamientos locales del elemento
            u_elem = self.U_global[dof_map]

            # q = k * u
            q_elem = elem.get_local_stiffness_matrix() @ u_elem

            # fem = Fuerzas de empotramiento perfecto
            fem_elem = elem.get_fixed_end_forces()

            # P = q + fem (Fuerzas finales en extremos, convención ingeniero)
            # P = [P1, V1, M1, P2, V2, M2]
            P_elem = q_elem + fem_elem

            element_forces_map[elem.id] = P_elem

            # Generar datos para diagramas (V, M, delta)
            diagram_data_map[elem.id] = self.generate_diagram_data(elem, u_elem, P_elem)

        return AnalysisResults(
            self.structure,
            displacements_map,
            reactions_map,
            element_forces_map,
            diagram_data_map,
        )

    def generate_diagram_data(self, elem, u_elem, forces_at_ends, num_points=20):
        """
        Calcula los puntos (x, y) para los diagramas de V, M y deflexión
        usando las fuerzas en los extremos (forces_at_ends) y
        los desplazamientos (u_elem).
        """
        L = elem.length
        E = elem.E
        I = elem.I

        # Carga (asumimos una sola carga 'w' por simplicidad)
        w = elem.loads[0] if elem.loads else 0.0

        # Fuerzas en extremos (convención local: V y M positivos hacia arriba y CCW)
        V1 = forces_at_ends[1]
        M1 = forces_at_ends[2]

        # Coordenadas X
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

        # Desplazamientos nodales locales (solo grados de flexión)
        v1 = u_elem[1]
        theta1 = u_elem[2]
        v2 = u_elem[4]
        theta2 = u_elem[5]

        # Funciones de forma de Hermite H1, H2, H3, H4
        H1 = 1 - 3 * x_norm**2 + 2 * x_norm**3
        H2 = L * (x_norm - 2 * x_norm**2 + x_norm**3)
        H3 = 3 * x_norm**2 - 2 * x_norm**3
        H4 = L * (-(x_norm**2) + x_norm**3)

        # v(x) = H1*v1 + H2*theta1 + H3*v2 + H4*theta2
        delta_x = H1 * v1 + H2 * theta1 + H3 * v2 + H4 * theta2

        return {"x_abs": x_abs, "V": V_x, "M": M_x, "delta": delta_x}
