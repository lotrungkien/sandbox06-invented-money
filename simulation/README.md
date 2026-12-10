# Simulation

Pure Python (numpy + matplotlib). No line of code defines "money": a good counts as money when agents accept it
although they can't eat it (indirect exchange).

```
pip install -r requirements.txt
```

## The world

| Village | Makes | Eats |
|---|---|---|
| fisher | fish (60 % spoils per day) | fruit |
| gardener | fruit (20 % per day) | grain |
| forester | grain (3 % per day) | fish |

Shells: nobody eats them, they never spoil, they can only be found by diving at the reef (70 % per dive), and they have
a little value as jewellery. This is the Kiyotaki–Wright triangle: no two agents ever want each other's goods directly.

Evolution: a separate genetic algorithm per village. Genes are how much an agent values each of the 4 goods and how
often it dives. Fitness = meals eaten in a lifetime + a small jewellery score. An agent dies after 8 days without food.

## Phase 1 - economy only (`sim.py`)

```
python run_batch.py --seeds 100 --gens 300          # or double-click run_batch.bat
python run_batch.py --seeds 50 --gens 300 --shell-find 0.35 --out results_rare_shells
python plot.py results
```
Output in `results/`: `summary.json` (outcome per seed, the sequence of "money eras", first generation each good
became money), `summary_eras.png`, `seed_XXX.csv` / `seed_XXX.png` per seed.
Workers are automatic, capped at 60 (Windows handle limit).

Replay one seed exactly and dump its full event log (trades, shells found, starvation):
```
python replay.py --seed 4 --gens 0 125
python story_moments.py --seed 17 --gens 0 6 8 10 16 27 35 60 71 100
```
Results are only bit-identical on the same numpy version. Agent numbers are slots in a village, not the same person
across generations.

## Phase 2 - prices, inheritance, theft, guards, revolt (`phase2.py`)

```
python run_batch2.py --seeds 100                   # or run_batch2.bat
python plot2.py results2
python story_moments2.py --seeds 21 55 35
```
Each seed re-runs phase 1 (300 generations), then 350 generations of phase 2:

| Stage | Generations | New rules |
|---|---|---|
| 0 | 0–99 | Food is bought with shells at a haggled price (chance + the hungry bargain worse); shells unlimited; children inherit the house's shells, 30 % are buried with the dead |
| 1 | 100–199 | + theft (caught: lose 5 shells, 5 days' penalty) and hiring hungry villagers as guards (only people holding ≥ 3× the average, who can pay 10 days' wages) |
| 2 | 200–349 | + revolt: the poor rise once enough others have risen (evolved threshold, lowered by hunger); only against someone with ≥ 6× the average; a rich house defends itself (strength 10, +4 per guard); revolts at least 30 days apart; joining costs a day's work; losers pay 6 days and half their shells; winners split the target's shells |

Market prices adjust to the money supply (one meal ≈ average shells per person / 5). Genes for rules that aren't
unlocked yet don't mutate before the rule switches on. `story_moments2.py` lists every revolt: generation, day, leader,
target, crowd size, shells split, won or lost, and where the leader's and the target's houses rank 1, 5 and 10
generations later.

## Which village gets rich? (only spoilage changes)

```
python run_rot_experiment.py --name swapped --rot 0.03 0.2 0.6      # fish keeps, grain rots fast
python run_rot_experiment.py --name equal   --rot 0.2 0.2 0.2       # every food spoils alike
python run_rot_experiment.py --name fairhaggle --rot 0.6 0.2 0.03 --hunger-price 0
python mechanism_probe.py
```
Every seed evolves from scratch (money has to appear again). Results in `results_rot_<name>/summary_rot.json`.

Findings used in the video:
- `run_batch.py --seeds 100 --gens 300`: shells became money in 99/100 worlds; the first money was fruit in 44, grain 31, fish 19, shell 6.
- `fairhaggle` (hunger no longer moves prices): the forest village is still richest in 100/100 worlds (median share 61 %), so the bargaining explanation is rejected.
- `mechanism_probe.py`: fishers lose ~25 % of their catch to rot, foresters ~3 %; foresters pay for more meals with grain and spend fewer shells.

`NOTES_vi.md` holds the original working notes (Vietnamese).
