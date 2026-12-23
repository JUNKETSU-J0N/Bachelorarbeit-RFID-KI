"""Explorativer Aufnahmeplan; kein abschließend festgelegter wissenschaftlicher Versuch."""

from dataclasses import asdict, dataclass
from random import Random


@dataclass(frozen=True)
class Task:
    number: int
    rows: int
    columns: int
    # (Slot, Katalog-ID); echte Belegung wird vom Nutzer bestätigt, nicht automatisch geprüft.
    placements: tuple[tuple[int, int], ...]
    kind: str

    def metadata(self) -> dict:
        return asdict(self)


CAPTURE_CONFIGURATIONS = ((2, 5), (3, 5), (3, 6), (2, 10))


def build_plan(rows: int, columns: int, classes: list[dict]) -> list[Task]:
    slots = rows * columns
    if not 1 <= rows <= 3 or columns < 1 or slots > 20:
        raise ValueError("Aufnahmeregal muss 1 bis 3 Reihen und insgesamt 1 bis 20 Slots enthalten.")
    tasks = []

    def add(placements, kind):
        tasks.append(Task(len(tasks) + 1, rows, columns, tuple(placements), kind))

    add([], "empty")
    # Eigener Generator: gleicher Aufbau liefert gleiche Aufträge, ohne den
    # globalen Zufallszustand oder die feste Klassenreihenfolge zu verändern.
    rng = Random(42 + rows * 100 + columns)
    single = [(slot, colour["catalogue_id"])
              for colour in classes for slot in range(1, slots + 1)]
    rng.shuffle(single)
    for placement in single:
        add([placement], "single")
    # Drei Dichten, je zehn Aufträge. Rotierende Farbauswahl hält bei unseren
    # zehn Klassen deren Häufigkeit gleich; Slotpositionen werden neu gemischt.
    for requested_count in (2, 5, 10):
        count = min(len(classes), slots, requested_count)
        colours = list(classes)
        rng.shuffle(colours)
        for offset in range(10):
            positions = rng.sample(range(1, slots + 1), count)
            selected = [colours[(offset + index) % len(colours)] for index in range(count)]
            rng.shuffle(selected)
            add(sorted((slot, colour["catalogue_id"]) for slot, colour in zip(positions, selected)), "mixed")
    return tasks
