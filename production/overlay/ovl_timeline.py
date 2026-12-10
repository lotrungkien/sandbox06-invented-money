"""The overlay timeline: every element anchored to the word in the VO that it illustrates.
Numbers come from the script's data table (Sandbox06 Script v2, 'Đối chiếu số liệu')."""
import json
import os
import re
from ovl_parts import *

HERE = os.path.dirname(os.path.abspath(__file__))
CFG = json.load(open(os.path.join(HERE, "overlay_config.json"), encoding="utf-8"))
BLOCKS = {b["n"]: b for b in json.load(open(os.path.join(HERE, "timing.json"), encoding="utf-8"))}


def _norm(w):
    return re.sub(r"\(\d+\)$", "", w).lower()


def T(n, word=None, k=0, off=0.0):
    """start time (s) of the k-th occurrence of 'word' in VO block n; without a word: the block start"""
    b = BLOCKS[n]
    if word is None:
        return b["start"] + off
    hits = [w for w in b["words"] if _norm(w[0]) == word]
    if not hits:
        raise KeyError(f"VO{n:02d}: no '{word}' in: {' '.join(_norm(w[0]) for w in b['words'])}")
    return hits[min(k, len(hits) - 1)][1] + off


def E(n, off=0.0):
    """end time (s) of VO block n"""
    return BLOCKS[n]["end"] + off


def NEXT(n, off=0.0):
    """start of the following block (keeps an element up through the breath after its line)"""
    return BLOCKS[n + 1]["start"] + off if n + 1 in BLOCKS else E(n, 1.5) + off


END_T = (CFG["last_frame"] - 1) / 24.0


def build():
    L = []
    add = L.append

    # ---------------------------------------------------------------- opening + set-up
    add(title_card(E(1, 0.05), NEXT(1, -0.05), "MY AI SOCIETY INVENTED MONEY.", "THEN THE POOR REVOLTED."))
    add(triangle(T(2, "three"), NEXT(2, -0.1),
                 t_nodes=(T(2, "three", 0, 0.15), T(2, "three", 0, 0.45), T(2, "three", 0, 0.75)),
                 t_arrows=(T(2, "foresters", 0, 0.5), T(2, "gardeners", 0, 0.5), T(2, "fishers", 0, 0.5))))
    add(spoil_row(T(3, "fish"), NEXT(3, -0.1), [
        dict(icon="fish", name="fish", life="1 day", keep=0.05, t=T(3, "fish")),
        dict(icon="fruit", name="fruit", life="few days", keep=0.45, t=T(3, "fish", 0, 0.6)),
        dict(icon="grain", name="grain", life="weeks", keep=0.92, t=T(3, "grain")),
        dict(icon="shell", name="shell", life="never", keep=1.0, t=T(3, "shells"))]))
    add(villager_ai(T(4, "each"), NEXT(4, -0.1), T(4, "each", 0, 0.3), T(4, "eight"), T(4, "best")))
    add(worlds(T(5, "one"), NEXT(5, -0.1), 500, 25, "WORLDS RUN",
               counters=[(T(5, "five"), 0, 500, 1.0, "worlds", 0),
                         (T(5, "over"), 0, 215000, 1.6, "generations", 0),
                         (T(5, "millions"), 0, 21.3, 1.4, "million AI lives", 1)],
               t_fill=T(5, "five")))
    add(chapter(T(6), E(6, 0.4), "GENERATION 0", "99 villagers · no money"))

    # ---------------------------------------------------------------- part 1: no money
    add(stats(T(7, "this"), NEXT(7, -0.1), [
        dict(t=T(7, "twenty"), count=(1, 22, T(7, "twenty", 1) - T(7, "twenty") + 0.6), small="offers turned down", color=RED, icon="fish")],
        corner="bl", width=720))
    add(term(T(8, "double"), T(8, "we", 0, -0.2), "DOUBLE COINCIDENCE OF WANTS", "Kiyotaki & Wright, 1989", T(8, "nineteen")))
    add(triangle(T(8, "double"), E(8, 0.2), t_nodes=(T(8, "double"),) * 3, t_arrows=(T(8, "double", 0, 0.3),) * 3,
                 broken=T(8, "coincidence")))
    add(stats(T(8, "not"), E(8, 0.2), [dict(t=T(8, "not"), big="not chatbots", small="a handful of numbers each", color=MINT)],
              corner="bl", width=900))
    add(stats(T(9, "eighth"), NEXT(9, -0.1), [
        dict(t=T(9, "eighth"), big="DAY 8", small="survivors 0", color=RED),
        dict(t=T(9, "next"), count=(0, 9, T(9, "ten") - T(9, "next")), prefix="GEN ", small="trades 0", color=AMBER)], corner="bl", width=640))

    add(chapter(T(10, "generation"), T(10, "moss", 0, 1.2), "GENERATION 10"))
    add(name_tag(T(10, "moss"), T(10, "anyway", 0, 0.8), "MOSS", "gardener · eats grain", GARDENER))
    add(term(T(11, "first"), NEXT(11, -0.1), "FIRST MONEY: A FISH", None, None, FISH))
    add(stats(T(13, "thirty"), NEXT(13, -0.1), [
        dict(t=T(13, "thirty"), count=(0, 33, 1.2), small="of Moss's fish rotted", color=FORESTER, icon="fish"),
        dict(t=T(13, "nobody"), big="0", small="survivors", color=RED)], corner="bl", width=760))
    add(name_tag(T(14, "ash"), NEXT(14, -0.1), "ASH", "forester · eats fish", FORESTER))
    add(stats(T(15, "thirty"), NEXT(15, -0.1), [
        dict(t=T(15, "thirty"), count=(0, 32, 1.0), small="days diving", color=FISHER),
        dict(t=T(15, "twenty"), count=(0, 23, 0.9), small="shells · most alive", color=MINT, icon="shell"),
        dict(t=T(15, "nothing"), big="0", small="what a shell buys", color=RED)], corner="bl", width=760))

    # ---------------------------------------------------------------- part 2: money is born
    add(network(T(17), NEXT(17, -0.1), [(T(17), AMBER, 0.15, "grain changes hands"), (T(17, "prefer"), AMBER, 0.75, "grain changes hands")],
                caption_rows=[(T(17, "by"), "65", "survive · gen 15", MINT)]))
    add(name_tag(T(18, "clover"), T(18, "next", 0, -0.1), "CLOVER", "gardener · eats grain", GARDENER))
    add(chapter(T(18, "next"), NEXT(18, -0.1), "DAY 0 → DAY 1"))
    add(stats(T(19), NEXT(19, 2.0), [dict(t=T(19, "exactly"), big="1", small="shell trade in the whole world", color=MINT, icon="shell")],
              corner="bl", width=820))
    add(network(T(20, "about"), E(20, 0.3), [(T(20, "about"), AMBER, 0.5, "grain changes hands"), (T(20, "shells"), MINT, 0.85, "shells change hands")],
                caption_rows=[(T(20, "shells"), "1,636", "shell trades · gen 39", MINT),
                              (T(20, "twenty", 1), "5,003", "shell trades · gen 60", MINT)]))
    add(term(T(21, "medium"), NEXT(21, -0.1), "MEDIUM OF EXCHANGE", "cheapest to keep → becomes money · Kiyotaki & Wright, 1989", T(21, "good")))
    add(term(T(22, "cowrie"), NEXT(22, -0.1), "COWRIE SHELLS", "used as money in Africa & Asia for centuries", T(22, "across"), SHELL))
    fm = [FRUIT] * 44 + [GRAIN] * 31 + [FISH] * 19 + [SHELL] * 6         # first money in 100 worlds
    add(worlds(T(23, "we"), NEXT(23, -0.1), 100, 10, "100 WORLDS · FIRST MONEY", colours=fm, t_fill=T(23, "we"),
               legend=[("fruit 44", FRUIT, T(23, "fruit")), ("grain 31", GRAIN, T(23, "grain")), ("fish 19", FISH, T(23, "fish")),
                       ("shell 6", SHELL, T(23, "fish", 0, 0.4))],
               recolour=(T(23, "ninety"), MINT, 99),
               counters=[(T(23, "ninety"), 0, 99, 0.9, "of 100 ended in shells", 0)]))

    # ---------------------------------------------------------------- part 3: rich and poor
    add(tag(T(25, "second"), NEXT(25, -0.1), "EXPERIMENT 2", "generation 0", MUTED, 0))
    add(tag(T(25, "prices"), NEXT(25, -0.1), "ADDED", "bargaining", AMBER, 1))
    add(tag(T(25, "dies"), NEXT(25, -0.1), "ADDED", "inheritance", AMBER, 2))
    add(hbars_simple(T(26, "two"), NEXT(26, -0.1), "SHELLS · GENERATION 5", [("house 74", 216, FORESTER), ("average household", 38, MUTED)],
                     [T(26, "two"), T(26, "almost")], corner="tr"))
    add(stats(T(27, "one"), NEXT(27, -0.1), [
        dict(t=T(27, "one"), big="216 → 46", small="shells · house 74", color=FORESTER),
        dict(t=T(27, "thirty"), big="#1 → #38", small="rank", color=RED)], corner="bl", width=760))
    add(bars(T(28, "foresters"), NEXT(28, -0.1), "SHARE OF ALL SHELLS",
             [("foresters", FORESTER, "grain"), ("gardeners", GARDENER, "fruit"), ("fishers", FISHER, "fish")],
             [(T(28, "foresters"), [58, 22, 18], ""), (T(28, "ninety"), [58, 22, 18], "forest richest in 99 / 100 worlds")], maxv=100))
    add(tag(T(30, "theft"), E(31, 0.4), "ADDED", "theft", AMBER, 0))
    add(stats(T(30, "caught"), NEXT(30, -0.1), [
        dict(t=T(30, "caught"), big="−5", small="shells and 5 days' work if caught", color=RED),
        dict(t=T(30, "hundred"), count=(0, 132, 1.0), small="attempts · first generation", color=AMBER),
        dict(t=T(30, "fewer"), big="37", small="worked", color=MINT)], corner="bl", width=900))
    add(stats(T(31, "hundred"), NEXT(31, -0.1), [dict(t=T(31, "hundred"), count=(132, 35, 1.4), small="theft attempts · 100 generations later", color=AMBER)],
              corner="bl", width=900))
    add(stats(T(32, "nearly"), NEXT(32, -0.1), [dict(t=T(32, "nearly"), count=(0, 374, 1.4), small="working days spent on guard · one lifetime", color=AMBER)],
              corner="bl", width=1040))

    # ---------------------------------------------------------------- part 4: the decade of revolutions
    add(tag(T(34), E(35, 0.3), "ADDED", "revolt", RED, 0))
    add(tag(T(34, "classic"), NEXT(34, -0.1), "MODEL", "threshold model · Granovetter, 1978", MUTED, 1))
    add(thresholds(T(34, "everyone"), NEXT(34, -0.1), T(34, "everyone"), T(34, "alone"), T(34, "half"), T(34, "hunger")))
    add(revolt_rule(T(35), NEXT(35, -0.1), T(35, "only"), T(35, "six"), T(35, "bigger"), T(35, "win"), T(35, "lose")))
    add(stats(T(36), NEXT(36, -0.1), [dict(t=T(36), count=(200, 217, E(36) - T(36) + 1.0), prefix="GEN ", small="nothing happens", color=MUTED)],
              corner="bl", width=760))
    add(chapter(T(37, "generation"), T(37, "fisher", 0, -0.2), "GEN 218 · DAY 36"))
    add(stats(T(37, "stands"), E(37, 0.6), [dict(t=T(37, "stands"), count=(1, 35, E(37) - T(37, "stands") + 0.6), small="on their feet", color=AMBER, icon="torch")],
              corner="bl", width=640))
    add(stats(T(38, "thirty"), NEXT(38, -0.1), [
        dict(t=T(38, "thirty"), big="35", small="rebels", color=AMBER, icon="torch"),
        dict(t=T(38, "sixty"), big="67", small="shells · one forester", color=FORESTER, icon="shell"),
        dict(t=T(38, "no"), big="0", small="guards", color=MUTED),
        dict(t=T(38, "win"), big="WON", small="", color=MINT)], corner="bl", width=700))
    add(stats(T(40, "forty"), NEXT(40, -0.1), [
        dict(t=T(40, "forty"), count=(0, 43, 1.0), small="shells at the end of that life", color=FORESTER, icon="shell"),
        dict(t=T(40, "seventh"), big="#7", small="richest in the world", color=AMBER)], corner="bl", width=820))
    add(name_tag(T(41, "oakes"), T(41, "seven", 0, -0.1), "THE OAKES", "foresters · next door", FORESTER))
    add(stats(T(41, "seven"), NEXT(41, -0.1), [
        dict(t=T(41, "seven"), big="GEN 219", small="7 rebels", color=AMBER),
        dict(t=T(41, "lose"), big="LOST", small="losers pay half their shells", color=RED),
        dict(t=T(41, "richest"), big="#1", small="the Oakes", color=FORESTER)], corner="bl", width=820))
    add(stats(T(42), NEXT(42, -0.1), [dict(t=T(42), big="GEN 220", small="6 rebels", color=AMBER),
                                      dict(t=T(42, "same"), big="LOST", small="Oakes still #1", color=RED)], corner="bl", width=700))
    add(big_number(T(43, "five"), NEXT(43, -0.1), "5", "GEN 221 · five fishers"))
    add(chapter(T(44), NEXT(44, -0.1), "THE OAKES FALL", None, RED))
    add(name_tag(T(45, "marlin"), T(45, "thirty", 0, -0.2), "MARLIN", "fisher · leads three revolutions", FISHER))
    add(stats(T(45, "thirty"), NEXT(45, -0.1), [
        dict(t=T(45, "thirty", 0), big="38", small="rebels · day 2", color=AMBER, icon="torch"),
        dict(t=T(45, "thirty", 1), big="30", small="rebels · day 32", color=AMBER, icon="torch"),
        dict(t=T(45, "thirty", 2), big="35", small="rebels · day 66", color=AMBER, icon="torch"),
        dict(t=T(45, "three", 1), big="3", small="rich houses down", color=MINT, icon="house")], corner="bl", width=700))
    add(stats(T(47, "four"), NEXT(47, -0.1), [
        dict(t=T(47, "four"), big="4", small="shells · Marlin, end of life", color=MINT, icon="shell"),
        dict(t=T(47, "seventy"), big="76th", small="of 99", color=RED),
        dict(t=T(47, "in"), big="never", small="in the top 10 · 350 generations", color=MUTED)], corner="bl", width=900))
    add(revolt_timeline(T(48, "fourteen"), NEXT(48, -0.1), T(48, "fourteen"), T(48, "won"), T(48, "then")))

    # ---------------------------------------------------------------- the shock
    add(bars(T(49, "before"), NEXT(49, -0.1), "FOREST VILLAGE · SHARE OF SHELLS",
             [("before the revolts", FORESTER, "grain"), ("after 10 won", FORESTER, "torch")],
             [(T(49, "before"), [58, 0], ""), (T(49, "even"), [58, 70], "the forest got richer")], corner="c", width=1100, maxv=100))
    add(stats(T(50, "number"), NEXT(50, -0.1), [
        dict(t=T(50, "number"), big="0.02", small="correlation: revolts vs forest share · 100 worlds", color=MUTED),
        dict(t=T(50, "even"), big="≈ 62%", small="forest share where they rose most (60+ revolts)", color=FORESTER)], corner="bl", width=1240))
    add(leaderboard(T(51, "forty"), NEXT(51, -0.1), T(51, "forty"), T(51, "every"), T(51, "fisher")))

    # ---------------------------------------------------------------- part 5: the answer
    add(hypothesis(T(53, "first"), E(54, 0.6), "HYPOTHESIS 1", "hungry sellers sell cheap", T(54, "wrong")))
    add(stats(T(54, "switched"), NEXT(54, -0.1), [
        dict(t=T(54, "switched"), big="TEST", small="hunger switched off in every deal", color=AMBER),
        dict(t=T(54, "forest"), big="100 / 100", small="worlds: forest still richest (61%)", color=FORESTER)], corner="bl", width=1000))
    add(hbars_simple(T(55, "quarter"), NEXT(55, -0.1), "CATCH LOST TO ROT", [("fishers", 25, FISHER), ("foresters", 3, FORESTER)],
                     [T(55, "quarter"), T(55, "forester")], unit="%", corner="tr"))
    add(edge_tree(T(56), NEXT(56, -0.1), T(56, "accept"), T(56, "keep"), T(56, "everyone"), T(56, "small")))
    add(hypothesis(T(57), NEXT(58, -0.1), "HYPOTHESIS 2", "it's how fast your food spoils", None, MINT))
    add(spoil_row(T(57, "fish"), NEXT(57, -0.1), [
        dict(icon="fish", name="fish", life="1 day", keep=0.05, t=T(57, "fish", 0, -0.6), swap=(T(57, "fish"), "weeks", 0.92)),
        dict(icon="grain", name="grain", life="weeks", keep=0.92, t=T(57, "fish", 0, -0.6), swap=(T(57, "grain"), "1 day", 0.05))],
        title="THE ONE CHANGE"))
    add(stats(T(57, "hundred"), NEXT(57, -0.1), [dict(t=T(57, "hundred"), big="100", small="new worlds", color=AMBER)], corner="br", width=560))
    add(bars(T(58), NEXT(58, -0.1), "FOREST VILLAGE · SHARE OF SHELLS",
             [("normal spoiling", FORESTER, "grain"), ("spoiling swapped", FORESTER, "fish")],
             [(T(58), [58, 58], ""), (T(58, "richest"), [58, 7], "poorest in 100 / 100 worlds")], corner="c", width=1100, maxv=100))
    add(spoil_row(T(59), NEXT(59, -0.1), [
        dict(icon="fish", name="fish", life="same", keep=0.5, t=T(59)),
        dict(icon="fruit", name="fruit", life="same", keep=0.5, t=T(59, off=0.15)),
        dict(icon="grain", name="grain", life="same", keep=0.5, t=T(59, off=0.3))], title="EVERY FOOD SPOILS AT THE SAME SPEED"))
    add(bars(T(60), NEXT(60, -0.1), "SHARE OF ALL SHELLS",
             [("foresters", FORESTER, "grain"), ("gardeners", GARDENER, "fruit"), ("fishers", FISHER, "fish")],
             [(T(60), [33, 33, 33], "a third each · no rich village")], corner="c", width=1100, maxv=100))

    # ---------------------------------------------------------------- what this is
    chosen = ["how fast food spoils", "how easy shells are to find", "bargaining", "inheritance", "theft", "guards", "revolt"]
    t_ch = [T(62, w) for w in ("how", "how", "bargaining", "inheritance", "theft", "guards", "revolt")]
    t_ch[1] = T(62, "how", 1)
    worked = ["who traded", "what became money", "who got rich", "who rose up"]
    t_wk = [T(63, "who"), T(63, "what"), T(63, "who", 1), T(63, "who", 2)]
    add(two_columns(T(62, "we"), NEXT(63, -0.1), chosen, worked, (T(62, "we"), t_ch), (T(63, "everything"), t_wk), T(63, "code"),
                    CFG["github_url"], ["Kiyotaki & Wright (1989) · On Money as a Medium of Exchange",
                                        "Granovetter (1978) · Threshold Models of Collective Behavior"]))
    add(which_village(T(64), END_T))
    return L


ELEMENTS = build()
