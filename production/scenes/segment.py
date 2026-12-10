"""split each VO block into shots of ~3-5 s at sentence/phrase boundaries (word timings from the forced alignment)"""
import json, re
B = json.load(open("blocks.json"))
shots = []
for b in B:
    # sentence boundaries in the block text -> word indices
    sents = [x.strip() for x in re.split(r"(?<=[.?!])\s+", b["text"]) if x.strip()]
    from norm import words
    idx = 0; spans = []
    for s in sents:
        n = len(words(s)); spans.append((idx, idx + n - 1, s)); idx += n
    W = b["words"]
    segs = [(W[i][1], W[j][2], s) for i, j, s in spans]
    # merge short sentences (<2.6 s) with the next while the merged shot stays <= 5.2 s
    merged = []
    for st, en, s in segs:
        if merged and (merged[-1][1] - merged[-1][0] < 2.6) and (en - merged[-1][0] <= 5.2):
            merged[-1] = (merged[-1][0], en, merged[-1][2] + " " + s)
        else:
            merged.append((st, en, s))
    for st, en, s in merged:
        shots.append({"block": b["n"], "vo_start": round(st, 2), "vo_end": round(en, 2), "text": s})
# shot cut points: each shot runs from its VO start (minus a lead) to the next shot's cut
for i, s in enumerate(shots):
    s["cut_in"] = round(max(0.0, s["vo_start"] - 0.25), 2) if i else 0.0
for i, s in enumerate(shots):
    s["cut_out"] = shots[i + 1]["cut_in"] if i + 1 < len(shots) else round(s["vo_end"] + 1.5, 2)
long = [s for s in shots if s["cut_out"] - s["cut_in"] > 5.5]
json.dump(shots, open("shots_auto.json", "w"), indent=1)
d = [s["cut_out"] - s["cut_in"] for s in shots]
print(len(shots), "shots; mean %.1f s, max %.1f s; >5.5 s: %d" % (sum(d) / len(d), max(d), len(long)))
