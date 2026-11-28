"""Streamlit entry point for the Mince Pie Archive intake desk."""

import os
import re
from html import escape
from uuid import uuid4

import streamlit as st

from archive import (
    DECISIONS, PICKUP, ROOT, ROUND_SIZE, draw_chart, ingredient_colour,
    load_cards, new_round, proportions, register,
)

st.set_page_config(page_title="The Head Archivist Will See You Now", page_icon="🥧", layout="wide")
st.markdown((ROOT / "desk.css").read_text(), unsafe_allow_html=True)
DATABASE = os.environ.get("MINCE_ARCHIVE_DB", ROOT / "rounds.sqlite3")


def reset_round():
    st.session_state.desk_round = new_round(load_cards())
    st.session_state.chart_view = "Top view"


def stamp(round_id, card_id, decision):
    desk = st.session_state.desk_round
    current = desk["cards"][desk["index"]]["id"] if desk["index"] < ROUND_SIZE else None
    if desk["id"] == round_id and current == card_id:
        desk["stamps"].setdefault(card_id, decision)


def advance(round_id, index):
    desk = st.session_state.desk_round
    if (desk["id"] == round_id and desk["index"] == index
            and desk["cards"][index]["id"] in desk["stamps"]):
        desk["index"] += 1


def show_ingredients(card):
    st.markdown('<div class="section-label">Recipe evidence</div>', unsafe_allow_html=True)
    st.subheader("Ingredients by weight")
    parts = proportions(card["ingredients"])
    if not parts:
        if card["ingredients"]:
            ingredients = ", ".join(item["name"] for item in card["ingredients"])
            st.markdown(f"<p>{escape(ingredients)}</p>", unsafe_allow_html=True)
        else:
            st.write("Ingredient list not supplied.")
        st.info("Quantities not supplied.")
        return

    view = st.radio("Chart view", ("Top view", "Side view"), horizontal=True, key="chart_view")
    st.image(draw_chart(parts, view), width=300)
    legend = []
    for name, share in parts:
        percent = f"{share:.2%}".rstrip("%").rstrip("0").rstrip(".") + "%"
        legend.append(
            f'<li><i style="--swatch:{ingredient_colour(name)}" aria-hidden="true"></i>'
            f'<span>{escape(name)}</span><strong>{percent}</strong></li>'
        )
    st.markdown('<ul class="ingredients">' + "".join(legend) + '</ul>', unsafe_allow_html=True)


def show_form(card):
    ingredients = ", ".join(item["name"] for item in card["ingredients"])
    fields = (
        ("Donor", card["donor"]),
        ("Creator", card["creator"] or "Not supplied"),
        ("Pickup test", PICKUP[card["pickup_test"]]),
        ("Ingredients listed", ingredients or "Not supplied"),
    )
    cells = "".join(f"<div><dt>{label}</dt><dd>{escape(value)}</dd></div>" for label, value in fields)
    st.markdown(
        '<section class="paper" aria-labelledby="deposit"><div class="section-label">'
        f'{escape(card["id"])} · Intake record</div><h3 id="deposit">Deposit form</h3>'
        f'<dl>{cells}</dl><p><strong>Case notes</strong><br>{escape(card["notes"])}</p></section>',
        unsafe_allow_html=True,
    )


def show_results(desk, score, missed):
    st.subheader("Shift report")
    st.markdown(f'<div class="score">{score}<span> / {ROUND_SIZE}</span></div>', unsafe_allow_html=True)
    if score == ROUND_SIZE:
        st.write("Ten correct. We will have to find something else to discuss at supervision.")
    elif score >= 7:
        st.write("A sound shift. The Head Archivist has initialled the margin.")
    elif score >= 4:
        st.write("Several sound decisions. The others have been placed in a small pile.")
    else:
        st.write("The paperwork has been retained for training purposes.")
    if missed:
        st.markdown("#### Cases for review")
        for card in missed:
            with st.expander(card["name"]):
                st.write("Your stamp · " + desk["stamps"][card["id"]])
                st.write("Head Archivist’s ruling · " + card["ruling"])
                st.write(card["explanation"])
    st.button("Start a fresh round", type="primary", on_click=reset_round)


player = st.query_params.get("desk", "")
if not re.fullmatch(r"[0-9a-f]{32}", player):
    player = uuid4().hex
    st.query_params["desk"] = player
if "desk_round" not in st.session_state:
    reset_round()

desk = st.session_state.desk_round
index = desk["index"]
stamps = desk["stamps"]
missed = [card for card in desk["cards"] if card["id"] in stamps
          and stamps[card["id"]] != card["ruling"]]
score = len(stamps) - len(missed)
completed = len(stamps) == ROUND_SIZE
snapshot = {card["id"]: {"stamp": stamps[card["id"]], "ruling": card["ruling"]}
            for card in desk["cards"]} if completed else None
result = (desk["id"], score, snapshot) if completed else None
best = register(DATABASE, player, result)

st.markdown('<div class="masthead">Mince Pie Archive <span> / </span> Intake desk</div>', unsafe_allow_html=True)
st.title("The Head Archivist Will See You Now")

if not st.session_state.get("intro_seen", False):
    st.markdown("""
Overnight, a cyberattack knocked the Mince Pie Archive’s catalogue offline and
disabled the cryogenic vault. Staff carried what they could to a
backup freezer. Some pies survived. Others had already thawed by the time anyone
opened the vault.

The 1413 parchment listing the ingredients of Henry V’s coronation pie is safe.
The pies on several shelves will have to be replaced. Yesterday’s public appeal
brought in offers of pie donations. The first donor is already at the desk, holding a hatbox.

You’re the acting intake archivist. Use the collection policy and each
donor’s paperwork to decide what comes into the collection. Stamp **Accept**,
**Return for Details**, or **Refer Elsewhere**.
""")

    if st.button("Open the intake desk", type="primary"):
        st.session_state.intro_seen = True
        st.rerun()

    st.stop()

with st.expander("Collection policy"):
    st.write("**Accept** when the pie lifts as one unit, contains historical meat mincemeat or modern "
             "sweet mincemeat, and has a named creator and a complete ingredient list. Weights are optional.")
    st.write("**Return for Details** when evidence is inconclusive or the donor can fill in a gap.")
    st.write("**Refer Elsewhere** when the evidence establishes that the deposit falls outside the collection.")

best_label = f"{best} / {ROUND_SIZE}" if best is not None else "—"
st.markdown(f'<div class="shift"><span>{len(stamps)} of {ROUND_SIZE} stamped</span>'
            f'<span>Best score <strong>{best_label}</strong></span></div>', unsafe_allow_html=True)
st.progress(len(stamps) / ROUND_SIZE)

if index == ROUND_SIZE:
    show_results(desk, score, missed)
    st.stop()

card = desk["cards"][index]
st.markdown(f'<div class="section-label case">Submission {index + 1} of {ROUND_SIZE}</div>',
            unsafe_allow_html=True)
st.header(card["name"])
photo, recipe = st.columns([1.15, 1], gap="large")
with photo:
    st.image(str(ROOT / card["image"]), width="stretch")
    st.markdown(f'<p class="tasting">“{escape(card["tasting_note"])}”</p>', unsafe_allow_html=True)
with recipe:
    show_ingredients(card)
show_form(card)

st.markdown("#### Stamp the deposit form")
locked = card["id"] in stamps
for column, decision in zip(st.columns(3, gap="small"), DECISIONS):
    with column:
        st.button(decision, width="stretch", disabled=locked, type="primary",
                  on_click=stamp, args=(desk["id"], card["id"], decision))

if locked:
    correct = stamps[card["id"]] == card["ruling"]
    feedback = st.success if correct else st.warning
    feedback(f"Your stamp · {stamps[card['id']]}\n\n"
             f"**Head Archivist’s ruling · {card['ruling']}**\n\n{card['explanation']}")
    st.button("View shift report" if completed else "Next submission",
              on_click=advance, args=(desk["id"], index))
