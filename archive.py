"""Donation deck, weight calculations and the completed-round register."""

import json
import math
import random
import sqlite3
from contextlib import closing
from hashlib import sha256
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parent
ROUND_SIZE = 10
DECISIONS = ("Accept", "Return for Details", "Refer Elsewhere")
PICKUP = {
    "passed": "Passed · lifted in one piece",
    "failed": "Failed · did not lift as one unit",
    "pending": "Pending · no result recorded",
}
COLOURS = {
    "Pastry": "#d7a35c", "Apple": "#648254", "Raisins": "#563743",
    "Currants": "#6a3f64", "Orange peel": "#db7746", "Lemon peel": "#e0bd4b",
    "Sugar": "#d5c5d6", "Spices": "#8b5543", "Suet": "#e8d6a9",
    "Beef": "#934639", "Lamb": "#ae6270", "Raspberries": "#b5465c",
    "Cheddar": "#d89c32", "Onion": "#907997", "Egg": "#f1ce69",
    "Prunes": "#443c65", "Chocolate": "#614336", "Cream": "#eadacd",
    "Quince": "#c36c39", "Pear": "#96a65d",
}


def load_cards():
    return json.loads((ROOT / "donations.json").read_text(encoding="utf-8"))


def new_round(cards):
    deck = []
    for decision in DECISIONS:
        pool = [card for card in cards if card["ruling"] == decision]
        deck.extend(random.sample(pool, min(2, len(pool))))
    selected = {card["id"] for card in deck}
    deck.extend(random.sample(
        [card for card in cards if card["id"] not in selected],
        ROUND_SIZE - len(deck),
    ))
    random.shuffle(deck)
    return {"id": uuid4().hex, "cards": deck, "index": 0, "stamps": {}}


def proportions(ingredients):
    if not ingredients:
        return []
    weights = [item.get("weight") for item in ingredients]
    if any(weight is None or not math.isfinite(weight) or weight <= 0 for weight in weights):
        return []
    total = sum(weights)
    return [(item["name"], weight / total) for item, weight in zip(ingredients, weights)]


def ingredient_colour(name):
    if name in COLOURS:
        return COLOURS[name]
    return "#" + sha256(name.casefold().encode()).hexdigest()[:6]


def draw_chart(parts, view):
    """Draw a diagram with exactly the supplied proportions."""
    if view == "Side view":
        y = 29
        bands = []
        for name, share in parts:
            height = 106 * share
            bands.append(f'<rect x="36" y="{y:.6f}" width="228" height="{height:.6f}" '
                         f'fill="{ingredient_colour(name)}"/>')
            y += height
        drawing = (
            '<defs><clipPath id="slice"><rect x="36" y="25" width="228" height="110"/>'
            '</clipPath></defs>'
            '<path d="M26 21H274L269 143H31Z" fill="#e2b981" stroke="#976438" stroke-width="2"/>'
            '<g clip-path="url(#slice)">' + "".join(bands) + '</g>'
            '<path d="M27 22Q23 16 35 14H270Q282 17 275 24L264 28H37Z" '
            'fill="#e5ba7b" stroke="#976438" stroke-width="2"/>'
        )
    else:
        cx, cy, radius = 150, 80, 60
        outline = []
        for step in range(144):
            angle = math.tau * step / 144
            edge = 69 + 3 * math.cos(angle * 24)
            outline.append(f"{cx + edge * math.cos(angle):.2f},{cy + edge * math.sin(angle):.2f}")
        wedges = []
        start = -math.pi / 2

        def point(angle):
            return f"{cx + radius * math.cos(angle):.6f},{cy + radius * math.sin(angle):.6f}"

        for name, share in parts:
            fill = ingredient_colour(name)
            end = start + math.tau * share
            if len(parts) == 1:
                wedges.append(f'<circle cx="{cx}" cy="{cy}" r="{radius}" fill="{fill}"/>')
            else:
                wedges.append(
                    f'<path d="M{cx},{cy} L{point(start)} A{radius},{radius} 0 '
                    f'{int(share > .5)} 1 {point(end)} Z" fill="{fill}"/>'
                )
            start = end
        drawing = (
            f'<polygon points="{" ".join(outline)}" fill="#eac490" stroke="#a26d3c" stroke-width="2"/>'
            + "".join(wedges)
        )
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 300 160">{drawing}</svg>'


def register(database, player, result=None):
    """Save a round if supplied, then read the best completed score."""
    with closing(sqlite3.connect(database)) as connection, connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS completed_rounds (
                id TEXT PRIMARY KEY,
                player TEXT NOT NULL,
                score INTEGER NOT NULL CHECK(score BETWEEN 0 AND 10),
                stamps TEXT NOT NULL,
                completed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)
        if result is not None:
            round_id, score, stamps = result
            connection.execute("""
                INSERT INTO completed_rounds (id, player, score, stamps)
                VALUES (?, ?, ?, ?) ON CONFLICT(id) DO NOTHING
            """, (round_id, player, score, json.dumps(stamps)))
        return connection.execute(
            "SELECT MAX(score) FROM completed_rounds WHERE player = ?", (player,)
        ).fetchone()[0]
