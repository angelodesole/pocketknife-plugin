"""Splits objects by their top group. Pure Python.

Shared by ``pkAutoLabel`` (a group is one entity) and the ``pkGroupTree``
Grasshopper component (a group is one branch).
"""

from __future__ import annotations


def _root(parents: list[int], item: int) -> int:
    """Returns the union-find root of an item, compressing the path."""
    while parents[item] != item:
        parents[item] = parents[parents[item]]
        item = parents[item]
    return item


def group_components(
    group_lists: list[list[int]],
) -> list[tuple[list[int], int | None]]:
    """Splits objects into components of shared groups.

    Objects sharing a group, directly or through other objects, are one
    component, so a nested group joins its outer group and overlapping
    groups merge. An object with no group is alone.

    Args:
        group_lists: For each object, the indices of its groups.

    Returns:
        ``(object indices, main group)`` per component, ordered by each
        component's first object. The main group is the one with the most
        members in the component (ties: lowest index); None for an object
        with no group.
    """
    parents = list(range(len(group_lists)))
    first_by_group: dict[int, int] = {}
    for index, groups in enumerate(group_lists):
        for group in groups:
            other = first_by_group.setdefault(group, index)
            a, b = _root(parents, index), _root(parents, other)
            if a != b:
                parents[max(a, b)] = min(a, b)
    by_root: dict[int, list[int]] = {}
    components: list[list[int]] = []
    for index in range(len(group_lists)):
        root = _root(parents, index)
        if root not in by_root:
            by_root[root] = []
            components.append(by_root[root])
        by_root[root].append(index)
    result = []
    for members in components:
        counts: dict[int, int] = {}
        for index in members:
            for group in set(group_lists[index]):
                counts[group] = counts.get(group, 0) + 1
        main = min(counts, key=lambda g: (-counts[g], g)) if counts else None
        result.append((members, main))
    return result
