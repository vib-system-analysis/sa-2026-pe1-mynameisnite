#!/usr/bin/env python3
"""Recalculate the AI.English connection graph and export its data."""

from __future__ import annotations

import argparse
import csv
from collections import deque
from pathlib import Path


NODES = {
    "USER": "Пользователь",
    "UI": "Интерфейс",
    "ORCH": "Оркестратор диалога",
    "LLM": "Локальная языковая модель",
    "CONTENT": "Локальные сценарии и языковые материалы",
    "ASR": "Локальное распознавание речи",
    "PRON": "Анализ произношения",
    "DB": "Локальная история занятий",
    "BACKUP": "Резервная копия",
}

EDGES = (
    ("USER", "UI", "Команды, текст и аудио; ответы и обратная связь"),
    ("UI", "ORCH", "Настройки и запросы; реплики и объяснения"),
    ("ORCH", "LLM", "Контекст и промпт; сгенерированная реплика"),
    ("ORCH", "CONTENT", "Запрос сценария; сценарии и языковые примеры"),
    ("UI", "ASR", "Записанное аудио; распознанный текст"),
    ("ASR", "PRON", "Аудио и транскрипт; результат анализа"),
    ("PRON", "ORCH", "Оценка произношения и проблемные звуки"),
    ("ORCH", "DB", "Итоги занятия, ошибки и прогресс"),
    ("UI", "DB", "Запрос истории; сохранённые занятия"),
    ("DB", "BACKUP", "Данные истории и аудио для копирования"),
)

MERMAID_LABELS = {
    ("USER", "UI"): "ввод и обратная связь",
    ("UI", "ORCH"): "запрос и реплика",
    ("ORCH", "LLM"): "промпт и ответ",
    ("ORCH", "CONTENT"): "сценарии и примеры",
    ("UI", "ASR"): "аудио и транскрипт",
    ("ASR", "PRON"): "речь и распознавание",
    ("PRON", "ORCH"): "оценка произношения",
    ("ORCH", "DB"): "результаты занятия",
    ("UI", "DB"): "чтение истории",
    ("DB", "BACKUP"): "резервное копирование",
}

CORE_PATH = ("USER", "UI", "ORCH", "LLM")
OUTPUT_DIR = Path(__file__).resolve().parent


def build_adjacency(node_ids: tuple[str, ...]) -> dict[str, set[str]]:
    graph = {node: set() for node in node_ids}
    for left, right, _ in EDGES:
        if left in graph and right in graph:
            graph[left].add(right)
            graph[right].add(left)
    return graph


def connected_components(
    node_ids: tuple[str, ...], graph: dict[str, set[str]]
) -> list[set[str]]:
    unseen = set(node_ids)
    components = []
    while unseen:
        start = min(unseen)
        component = {start}
        queue = deque([start])
        unseen.remove(start)
        while queue:
            current = queue.popleft()
            for neighbor in graph[current] & unseen:
                unseen.remove(neighbor)
                component.add(neighbor)
                queue.append(neighbor)
        components.append(component)
    return components


def shortest_distances(start: str, graph: dict[str, set[str]]) -> dict[str, int]:
    distances = {start: 0}
    queue = deque([start])
    while queue:
        current = queue.popleft()
        for neighbor in graph[current]:
            if neighbor not in distances:
                distances[neighbor] = distances[current] + 1
                queue.append(neighbor)
    return distances


def core_path_available(graph: dict[str, set[str]]) -> bool:
    if any(node not in graph for node in CORE_PATH):
        return False
    distances = shortest_distances(CORE_PATH[0], graph)
    return all(node in distances for node in CORE_PATH)


def write_matrix(path: Path, node_ids: tuple[str, ...], graph: dict[str, set[str]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as output:
        writer = csv.writer(output, lineterminator="\n")
        writer.writerow(("vertex", *node_ids))
        for node in node_ids:
            writer.writerow(
                (node, *(int(neighbor in graph[node]) for neighbor in node_ids))
            )


def write_mermaid(path: Path) -> None:
    lines = ["graph LR"]
    for node, name in NODES.items():
        lines.append(f'    {node}["{name}"]')
    for left, right, _ in EDGES:
        label = MERMAID_LABELS[(left, right)]
        lines.append(f"    {left} ---|{label}| {right}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--remove",
        choices=tuple(NODES),
        default="ORCH",
        help="vertex to remove for the exported reduced matrix (default: ORCH)",
    )
    args = parser.parse_args()

    node_ids = tuple(NODES)
    graph = build_adjacency(node_ids)
    matrix_path = OUTPUT_DIR / "lab4-matrix.csv"
    reduced_path = OUTPUT_DIR / f"lab4-matrix-without-{args.remove}.csv"
    diagram_path = OUTPUT_DIR / "lab4-graph.mmd"

    write_matrix(matrix_path, node_ids, graph)
    reduced_nodes = tuple(node for node in node_ids if node != args.remove)
    reduced_graph = build_adjacency(reduced_nodes)
    write_matrix(reduced_path, reduced_nodes, reduced_graph)
    write_mermaid(diagram_path)

    baseline_components = connected_components(node_ids, graph)
    distances = shortest_distances("USER", graph)
    articulation_points = []

    print("Степени вершин:")
    for node in node_ids:
        print(f"  {node} ({NODES[node]}): {len(graph[node])}")

    print(f"\nКомпоненты исходного графа: {len(baseline_components)}")
    print("Кратчайшие пути от USER:")
    for node in node_ids:
        distance = distances.get(node)
        shown_distance = str(distance) if distance is not None else "нет пути"
        print(f"  USER -> {node}: {shown_distance}")

    print("\nУдаление каждой вершины:")
    for removed in node_ids:
        remaining = tuple(node for node in node_ids if node != removed)
        after_removal = build_adjacency(remaining)
        component_count = len(connected_components(remaining, after_removal))
        has_core_path = core_path_available(after_removal)
        print(
            f"  {removed}: компонентов={component_count}; "
            f"путь USER/UI/ORCH/LLM="
            f"{'сохранён' if has_core_path else 'разорван'}"
        )
        if component_count > len(baseline_components):
            articulation_points.append(removed)

    print(f"\nТочки сочленения: {', '.join(articulation_points) or 'нет'}")
    selected_components = len(connected_components(reduced_nodes, reduced_graph))
    print(
        f"После удаления {args.remove}: "
        f"{len(reduced_nodes)} вершин, {selected_components} компоненты; "
        f"основной путь "
        f"{'сохранён' if core_path_available(reduced_graph) else 'разорван'}."
    )
    print(f"\nСозданы файлы:\n  {matrix_path}\n  {reduced_path}\n  {diagram_path}")


if __name__ == "__main__":
    main()
