"""Règles des parties, indépendantes du rendu et des commandes."""
import time


TOUR = (
    ("seaside", "easy", "prudent", 1.15),
    ("paris", "easy", "démolisseur", 0.85),
    ("tokyo", "normal", "agressif", 1.0),
    ("new_york", "normal", "démolisseur", 0.75),
    ("future", "hard", "agressif", 1.0),
)
PERSONALITIES = ("prudent", "agressif", "démolisseur")
SHOTS = ("classique", "explosive", "rebond")


def daily_key():
    return time.strftime("%Y-%m-%d", time.gmtime())


def next_wind(wind, limits, rng):
    if limits == "storm":
        limits = (-10, -7) if wind < 0 else (7, 10)
    return rng.choice([n for n in (wind - 1, wind + 1) if limits[0] <= n <= limits[1]])


class ShotStats:
    def __init__(self):
        self.shots = self.hits = self.demolitions = 0
        self.best = None
        self.last_hit = None

    def record_hit(self, distance, angle, power):
        self.hits += 1
        self.last_hit = round(distance)
        if self.best is None or distance > self.best[0]:
            self.best = (distance, angle, power)

    @property
    def accuracy(self):
        return round(100 * self.hits / max(1, self.shots))
