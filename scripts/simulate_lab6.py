#!/usr/bin/env python3
"""Reproduce the Lab 6 stock-and-flow scenario charts using only Python stdlib."""

from dataclasses import dataclass
from html import escape
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = ROOT / "docs" / "figures"
TIME_STEP = 0.02
FINAL_TIME = 60.0
SERVICE_TIME = 1.0 / 72.0
BASELINE_CAPACITY = 6.0
TARGET_QUEUE = 0.2
CAPACITY_ADJUSTMENT_TIME = 2.0
CAPACITY_RESPONSE_GAIN = 0.8
MAXIMUM_CAPACITY = 24.0
INITIAL_QUEUE = 2.0
INITIAL_PERCEIVED_QUEUE = 0.2
INITIAL_CAPACITY = 6.0


@dataclass(frozen=True)
class Scenario:
    filename: str
    title: str
    requests_per_day: float
    feedback_delay: float
    equilibrium_queue: float


SCENARIOS = (
    Scenario("lab6-baseline.svg", "Базовый сценарий: 6 запросов/день, задержка 2 дня", 6.0, 2.0, 0.2),
    Scenario("lab6-double-load.svg", "Нагрузка ×2: 12 запросов/день, задержка 2 дня", 12.0, 2.0, 7.7),
    Scenario("lab6-double-delay.svg", "Задержка ×2: 6 запросов/день, задержка 4 дня", 6.0, 4.0, 0.2),
)


def derivatives(state: tuple[float, float, float], scenario: Scenario) -> tuple[float, float, float]:
    queue, perceived_queue, capacity = state
    desired_capacity = min(
        MAXIMUM_CAPACITY,
        max(
            0.0,
            BASELINE_CAPACITY
            + CAPACITY_RESPONSE_GAIN * (perceived_queue - TARGET_QUEUE),
        ),
    )
    completed = min(max(queue, 0.0) / SERVICE_TIME, max(capacity, 0.0))
    return (
        scenario.requests_per_day - completed,
        (queue - perceived_queue) / scenario.feedback_delay,
        (desired_capacity - capacity) / CAPACITY_ADJUSTMENT_TIME,
    )


def add_scaled(
    state: tuple[float, float, float],
    slope: tuple[float, float, float],
    scale: float,
) -> tuple[float, float, float]:
    return tuple(value + scale * change for value, change in zip(state, slope))


def simulate(scenario: Scenario) -> list[tuple[float, float]]:
    state = (INITIAL_QUEUE, INITIAL_PERCEIVED_QUEUE, INITIAL_CAPACITY)
    sample_count = round(FINAL_TIME / TIME_STEP)
    points = []
    for step in range(sample_count + 1):
        time = step * TIME_STEP
        points.append((time, state[0]))

        k1 = derivatives(state, scenario)
        k2 = derivatives(add_scaled(state, k1, TIME_STEP / 2.0), scenario)
        k3 = derivatives(add_scaled(state, k2, TIME_STEP / 2.0), scenario)
        k4 = derivatives(add_scaled(state, k3, TIME_STEP), scenario)
        state = tuple(
            max(0.0, value + TIME_STEP * (a + 2.0 * b + 2.0 * c + d) / 6.0)
            for value, a, b, c, d in zip(state, k1, k2, k3, k4)
        )
    return points


def svg_chart(scenario: Scenario, points: list[tuple[float, float]]) -> str:
    width, height = 1000, 560
    left, right, top, bottom = 92, 40, 100, 82
    plot_width = width - left - right
    plot_height = height - top - bottom
    y_max = max(scenario.equilibrium_queue, max(queue for _, queue in points)) * 1.12
    y_max = max(y_max, 0.25)

    def x_position(time: float) -> float:
        return left + plot_width * time / FINAL_TIME

    def y_position(queue: float) -> float:
        return top + plot_height * (1.0 - queue / y_max)

    grid = []
    for index in range(5):
        fraction = index / 4.0
        y = top + plot_height * fraction
        value = y_max * (1.0 - fraction)
        grid.append(
            f'<line x1="{left}" y1="{y:.1f}" x2="{left + plot_width}" y2="{y:.1f}" '
            'stroke="#d9e0e8" stroke-width="1"/>'
            f'<text x="{left - 12}" y="{y + 5:.1f}" text-anchor="end" '
            f'font-size="14" fill="#334155">{value:.2f}</text>'
        )

    ticks = []
    for day in (0, 15, 30, 45, 60):
        x = x_position(day)
        ticks.append(
            f'<line x1="{x:.1f}" y1="{top + plot_height}" x2="{x:.1f}" '
            f'y2="{top + plot_height + 6}" stroke="#475569"/>'
            f'<text x="{x:.1f}" y="{top + plot_height + 28}" text-anchor="middle" '
            f'font-size="14" fill="#334155">{day}</text>'
        )

    queue_points = " ".join(
        f"{x_position(time):.2f},{y_position(queue):.2f}" for time, queue in points
    )
    equilibrium_y = y_position(scenario.equilibrium_queue)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">
<rect width="100%" height="100%" fill="#ffffff"/>
<g font-family="DejaVu Sans, Arial, sans-serif">
<text x="{left}" y="42" font-size="21" font-weight="700" fill="#172033">{escape(scenario.title)}</text>
<text x="{left}" y="69" font-size="14" fill="#475569">Очередь необработанных запросов (запросы); общий стартовый импульс — 2 запроса</text>
{''.join(grid)}
{''.join(ticks)}
<line x1="{left}" y1="{top}" x2="{left}" y2="{top + plot_height}" stroke="#475569" stroke-width="1.5"/>
<line x1="{left}" y1="{top + plot_height}" x2="{left + plot_width}" y2="{top + plot_height}" stroke="#475569" stroke-width="1.5"/>
<line x1="{left}" y1="{equilibrium_y:.2f}" x2="{left + plot_width}" y2="{equilibrium_y:.2f}" stroke="#c2410c" stroke-width="2" stroke-dasharray="8 6"/>
<polyline points="{queue_points}" fill="none" stroke="#1769aa" stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round"/>
<line x1="{left + 20}" y1="{height - 24}" x2="{left + 58}" y2="{height - 24}" stroke="#1769aa" stroke-width="3"/>
<text x="{left + 68}" y="{height - 19}" font-size="14" fill="#334155">Очередь</text>
<line x1="{left + 190}" y1="{height - 24}" x2="{left + 228}" y2="{height - 24}" stroke="#c2410c" stroke-width="2" stroke-dasharray="8 6"/>
<text x="{left + 238}" y="{height - 19}" font-size="14" fill="#334155">Равновесие: {scenario.equilibrium_queue:g}</text>
<text x="{left + plot_width / 2:.1f}" y="{height - 8}" text-anchor="middle" font-size="15" fill="#172033">Время, дни</text>
<text x="22" y="{top + plot_height / 2:.1f}" text-anchor="middle" font-size="15" fill="#172033" transform="rotate(-90 22 {top + plot_height / 2:.1f})">Запросы</text>
</g>
</svg>
"""


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    for scenario in SCENARIOS:
        points = simulate(scenario)
        if not all(time >= 0.0 and queue >= 0.0 for time, queue in points):
            raise RuntimeError(f"Invalid simulation output for {scenario.filename}")
        (OUTPUT_DIR / scenario.filename).write_text(
            svg_chart(scenario, points),
            encoding="utf-8",
        )
        print(f"Wrote {OUTPUT_DIR / scenario.filename}")


if __name__ == "__main__":
    main()
