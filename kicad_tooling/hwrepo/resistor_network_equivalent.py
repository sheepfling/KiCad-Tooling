"""Exact DC equivalent for a bounded set of known resistor edges."""

from fractions import Fraction

ResistorEdge = tuple[str, str, Fraction]
MAX_NETWORK_NODES = 64


def resistor_network_equivalent(
    edges: tuple[ResistorEdge, ...], terminals: tuple[str, str]
) -> Fraction | None:
    """Solve a connected resistor network, or return None outside the bound.

    Zero-ohm edges collapse nodes before nodal analysis. The caller supplies
    only independently verified edges and remains responsible for coverage.
    """
    nodes = {node for first, second, _ in edges for node in (first, second)}
    if not set(terminals) <= nodes or len(nodes) > MAX_NETWORK_NODES:
        return None
    parent = {node: node for node in nodes}

    def root(node: str) -> str:
        while parent[node] != node:
            node = parent[node]
        return node

    for first, second, resistance in edges:
        if resistance < 0:
            return None
        if resistance == 0:
            a, b = sorted((root(first), root(second)))
            parent[b] = a
    source, sink = (root(node) for node in terminals)
    if source == sink:
        return Fraction(0)
    internal = sorted({root(node) for node in nodes} - {source, sink})
    index = {node: i for i, node in enumerate(internal)}
    size = len(internal)
    matrix = [[Fraction(0) for _ in range(size + 1)] for _ in range(size)]
    conductances: list[tuple[str, str, Fraction]] = []
    for first, second, resistance in edges:
        a, b = root(first), root(second)
        if a == b or resistance == 0:
            continue
        conductance = 1 / resistance
        conductances.append((a, b, conductance))
        for node, other in ((a, b), (b, a)):
            if node not in index:
                continue
            row = matrix[index[node]]
            row[index[node]] += conductance
            if other in index:
                row[index[other]] -= conductance
            elif other == source:
                row[-1] += conductance

    # Boundary voltages are 1 V at source and 0 V at sink.
    for column in range(size):
        pivot = next((row for row in range(column, size) if matrix[row][column]), None)
        if pivot is None:
            return None
        matrix[column], matrix[pivot] = matrix[pivot], matrix[column]
        scale = matrix[column][column]
        matrix[column] = [value / scale for value in matrix[column]]
        for row in range(size):
            if row == column or not matrix[row][column]:
                continue
            factor = matrix[row][column]
            matrix[row] = [
                value - factor * pivot_value
                for value, pivot_value in zip(matrix[row], matrix[column], strict=True)
            ]
    voltage = {source: Fraction(1), sink: Fraction(0)}
    voltage.update({node: matrix[i][-1] for node, i in index.items()})
    current = sum(
        (
            conductance * (voltage[source] - voltage[other])
            for a, b, conductance in conductances
            for node, other in ((a, b), (b, a))
            if node == source
        ),
        start=Fraction(0),
    )
    return 1 / current if current > 0 else None
