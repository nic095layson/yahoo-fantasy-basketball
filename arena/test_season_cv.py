#!/usr/bin/env python3
"""Season per-game variation (D-ZS-3, owner 2026-10-21: "Adopt the fitted values", then "Season tools only").

arena.SEASON_CV is the per-game coefficient of variation fitted to the 2025-26 game logs (kit record
report/after-reports/zscore-assessment-2026-10-21/gamelogs/gscore_weights_2025-26.json, cv_fit: the board's top 180
with 20+ games). The season tools opt in through a cv= argument (team_week_model, simulate_seasons) and
league_sim.py --season-cv. Every default path keeps arena.CV, the draft engine's hand-set values, so the frozen
draft page (its JavaScript port of team_week_model, checked by scripts/check_parity.py) and every past grade
compute exactly as before; the known answers below were taken on deck 80eecdf before the change.

Run:  python3 arena/test_season_cv.py
"""
import hashlib
import json
import os
import random
import subprocess
import sys
import tempfile
import unittest

DECK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(DECK)
for p in (os.path.join(DECK, "scripts"), os.path.join(DECK, "arena")):
    if p not in sys.path:
        sys.path.insert(0, p)

import hoops  # noqa: E402
import arena  # noqa: E402

POOL = "arena/results/players_v69.csv"
STATE = "arena/data/states/draft_state_100.json"
FIT = {"PTS": 0.395, "REB": 0.445, "AST": 0.496, "3PTM": 0.717, "ST": 0.945, "BLK": 1.072, "TO": 0.668}
# deck 80eecdf, before the change: simulate_seasons(rosters, 600, Random(2026)) and the twelve default weekly models
# re-pinned 2026-11-16 for the owner's availability pick (weekly healthy 0.88 -> 0.80, risk 0.75 -> 0.65); before it:
# champs {1: 92, 2: 10, 3: 97, 4: 20, 5: 37, 6: 88, 7: 14, 8: 17, 9: 5, 10: 155, 11: 65, 12: 0}, models sha 88073a511f9ef895
# re-pinned 2026-11-16 again for the shock 0.06 -> 0.11 (Council); on 0.06: {1: 94, 2: 19, 3: 83, 4: 22, 5: 33, 6: 90, 7: 7,
# 8: 16, 9: 4, 10: 163, 11: 69, 12: 0} (the models sha does not move: the shock is drawn in the season, not the model)
# re-pinned 2026-12-15 for the owner's re-fit (weekly healthy 0.80 -> 0.75, risk 0.65 -> 0.59); before it:
# champs {1: 80, 2: 24, 3: 73, 4: 35, 5: 37, 6: 86, 7: 13, 8: 24, 9: 10, 10: 147, 11: 71, 12: 0}, models sha 3d65e38a2a74c817
# re-pinned 2026-12-15 again for the owner's "Set to 0.75, = healthy" (-mild 0.79 -> 0.75; Lillard and Irving are -mild
# in this state); before it: champs {1: 85, 2: 21, 3: 79, 4: 35, 5: 35, 6: 93, 7: 13, 8: 20, 9: 12, 10: 160, 11: 47, 12: 0},
# models sha 3aaeb258fdf9bb1a
# re-pinned 2026-12-28 for -mild 0.75 -> 0.64 (council 4-1); patching mild back to 0.75 reproduces the pin before it:
# champs {1: 82, 2: 23, 3: 83, 4: 36, 5: 40, 6: 94, 7: 12, 8: 25, 9: 13, 10: 139, 11: 53, 12: 0}, models sha 8a23bf81b0e67a47
# re-pinned 2026-12-28 (for 2027-01-04) for the active-slot availability shares (healthy 0.75 -> 0.89, risk 0.59 -> 0.78; kit
# D-AV-2); patching back to 0.75 / 0.59 / 0.64 reproduces the pin before it: champs {1: 79, 2: 30, 3: 87, 4: 23, 5: 41, 6: 98,
# 7: 12, 8: 25, 9: 17, 10: 126, 11: 62, 12: 0}, models sha 84f7b3997561567d
KNOWN_CHAMPS = {1: 101, 2: 17, 3: 77, 4: 19, 5: 38, 6: 101, 7: 22, 8: 38, 9: 8, 10: 113, 11: 63, 12: 3}
KNOWN_MODELS_SHA = "97e6c202d2ef915d"


def rosters():
    hoops.DATA_PATH = POOL
    by = {p["player"]: p for p in hoops.zscores(hoops.load_players())}
    st = json.load(open(STATE, encoding="utf-8"))
    ros = {s: [] for s in range(1, arena.TEAMS + 1)}
    for pk in st["picks"]:
        ros[pk["slot"]].append(by[pk["player"]])
    return ros


class SeasonCV(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ros = rosters()

    def test_season_cv_is_the_2025_26_fit(self):
        self.assertEqual(arena.SEASON_CV, FIT)

    def test_the_shock_is_the_week_4_fit(self):
        # Council 2026-11-16 (owner: "Have council deliberate the shock fit and proceed"), 4-1: the shared games
        # shock is the level-relative fit of weeks 1-4 (0.107, SE 0.013; kit fit_constants on season/daily), 0.11
        self.assertEqual(arena.TEAM_WEEK_SHOCK, 0.11)

    def test_the_draft_engine_values_are_untouched(self):
        self.assertEqual(arena.CV, {"PTS": 0.30, "REB": 0.35, "AST": 0.40, "3PTM": 0.55, "ST": 0.70, "BLK": 0.75, "TO": 0.50})

    def test_default_paths_compute_exactly_as_before(self):
        models = {s: arena.team_week_model(r) for s, r in self.ros.items()}
        sha = hashlib.sha256(json.dumps(models, sort_keys=True, default=str).encode()).hexdigest()
        self.assertEqual(sha[:16], KNOWN_MODELS_SHA)
        champs, _ = arena.simulate_seasons(self.ros, 600, random.Random(2026))
        self.assertEqual(champs, KNOWN_CHAMPS)
        champs_none, _ = arena.simulate_seasons(self.ros, 600, random.Random(2026), cv=None)
        self.assertEqual(champs_none, KNOWN_CHAMPS)

    def test_the_season_cv_widens_only_the_counting_variances(self):
        r = self.ros[10]
        mu0, var0 = arena.team_week_model(r)
        mu1, var1 = arena.team_week_model(r, cv=arena.SEASON_CV)
        self.assertEqual(mu0, mu1)
        for c in FIT:
            self.assertGreater(var1[c], var0[c], c)
        for c in ("FG%", "FT%"):
            self.assertEqual(var1[c], var0[c], c)

    def test_simulate_seasons_takes_the_season_cv(self):
        a, _ = arena.simulate_seasons(self.ros, 600, random.Random(2026), cv=arena.SEASON_CV)
        self.assertNotEqual(a, KNOWN_CHAMPS)
        self.assertEqual(sum(a.values()), 600)

    def test_league_sim_season_cv_flag_verifies_against_the_house_simulator(self):
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "ls.json")
            p = subprocess.run([sys.executable, "arena/mocks/league_sim.py", STATE, "v69", "300", "2026", out,
                                "--verify", "--season-cv"], capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, p.stderr[-800:])
            rec = json.load(open(out, encoding="utf-8"))
        self.assertEqual(rec.get("cv"), "season")


if __name__ == "__main__":
    unittest.main(verbosity=2)
