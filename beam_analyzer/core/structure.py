import numpy as np


class Node:
    """Define un nodo en la estructura."""

    def __init__(self, id, x_coord):
        self.id = id
        self.x = x_coord
        # Restricciones: [Ux, Uy, Rz] - True si está restringido
        self.restraints = [False, False, False]
        # Mapeo a los Grados de Libertad (GL) globales
        self.dof_map = [-1, -1, -1]
        # Cargas nodales aplicadas [Px, Py, Mz]
        self.nodal_load = np.zeros(3)

    def set_restraints(self, rx, ry, rz):
        """Define las restricciones del nodo."""
        self.restraints = [rx, ry, rz]


class BeamElement:
    """Define un elemento de viga (claro) entre dos nodos."""

    def __init__(self, id, start_node, end_node, E, I, A):
        self.id = id
        self.start_node = start_node
        self.end_node = end_node
        self.E = E  # Módulo de Young
        self.I = I  # Momento de Inercia
        self.A = A  # Área
        self.length = abs(end_node.x - start_node.x)
        if self.length == 0:
            raise ValueError("La longitud del elemento no puede ser cero.")

        self.loads = []  # Lista de cargas distribuidas en este elemento

    def add_distributed_load(self, w):
        """Añade una carga distribuida (w) al elemento."""
        self.loads.append(w)

    def get_local_stiffness_matrix(self):
        """Calcula la matriz de rigidez local (6x6) del elemento."""
        L = self.length
        E = self.E
        I = self.I
        A = self.A

        k = np.zeros((6, 6))

        # Contribución Axial (GL 0 y 3)
        k[0, 0] = k[3, 3] = E * A / L
        k[0, 3] = k[3, 0] = -E * A / L

        # Contribución de Flexión (GL 1, 2, 4, 5)
        L2 = L * L
        L3 = L * L * L

        k[1, 1] = k[4, 4] = 12 * E * I / L3
        k[1, 4] = k[4, 1] = -12 * E * I / L3

        k[1, 2] = k[2, 1] = k[1, 5] = k[5, 1] = 6 * E * I / L2
        k[4, 2] = k[2, 4] = k[4, 5] = k[5, 4] = -6 * E * I / L2

        k[2, 2] = k[5, 5] = 4 * E * I / L
        k[2, 5] = k[5, 2] = 2 * E * I / L

        return k

    def get_fixed_end_forces(self):
        """Calcula el vector de fuerzas de empotramiento perfecto."""
        fem_vector = np.zeros(6)

        for load in self.loads:
            w = load  # Asumimos 'load' es solo el valor 'w' (kgf/m)
            L = self.length
            L2 = L * L

            # GL 1 (Vertical en nodo inicial)
            fem_vector[1] += w * L / 2
            # GL 2 (Momento en nodo inicial)
            fem_vector[2] += w * L2 / 12
            # GL 4 (Vertical en nodo final)
            fem_vector[4] += w * L / 2
            # GL 5 (Momento en nodo final)
            fem_vector[5] -= w * L2 / 12

        return fem_vector


class Structure:
    """Contiene la definición completa de la estructura."""

    def __init__(self):
        self.nodes = {}
        self.elements = {}
        self.dof_count = 0
        self.dof_free = []
        self.dof_restrained = []

    def add_node(self, id, x_coord):
        """Añade un nodo a la estructura."""
        if id not in self.nodes:
            self.nodes[id] = Node(id, x_coord)
            return self.nodes[id]
        return None

    def add_element(self, id, start_node_id, end_node_id, E, I, A):
        """Añade un elemento (claro) a la estructura."""
        if (
            id not in self.elements
            and start_node_id in self.nodes
            and end_node_id in self.nodes
        ):
            start_node = self.nodes[start_node_id]
            end_node = self.nodes[end_node_id]
            self.elements[id] = BeamElement(id, start_node, end_node, E, I, A)
            return self.elements[id]
        return None

    def define_dofs(self):
        """Asigna números de GL globales a cada nodo."""
        self.dof_count = 0
        self.dof_free = []
        self.dof_restrained = []

        # Ordenamos nodos por coordenada X para asignación lógica de GL
        sorted_nodes = sorted(self.nodes.values(), key=lambda n: n.x)

        for node in sorted_nodes:
            for i in range(3):  # 3 GL por nodo (Ux, Uy, Rz)
                if node.restraints[i]:
                    # GL Restringido
                    node.dof_map[i] = -1  # Marcador temporal
                else:
                    # GL Libre
                    node.dof_map[i] = self.dof_count
                    self.dof_free.append(self.dof_count)
                    self.dof_count += 1

        # Ahora asignamos índices a los GL restringidos
        restrained_count = self.dof_count
        for node in sorted_nodes:
            for i in range(3):
                if node.dof_map[i] == -1:
                    node.dof_map[i] = restrained_count
                    self.dof_restrained.append(restrained_count)
                    restrained_count += 1

        self.total_dofs = restrained_count
