"""Prospective planning for a fixed-size paired first-pass quality experiment."""
import argparse
import json
from functools import cache
from math import comb, fsum
from pathlib import Path


@cache
def critical(discordant):
    """Least wins with exact one-sided null tail <= 1/20; D+1 if impossible."""
    tail = 0
    for w in range(discordant, -1, -1):
        tail += comb(discordant, w)
        if 20 * tail > (1 << discordant):
            return w + 1
    raise AssertionError("null probabilities sum to one")


def advance(row, p):
    return [x * (1-p) + y * p for x, y in zip([*row, 0.0], [0.0, *row])]


def power_series(rescue, harm, max_n):
    q = rescue + harm
    if not (0 <= rescue <= 1 and 0 <= harm <= 1 and q <= 1 and 0 <= max_n <= 1000):
        raise ValueError("invalid discordance probabilities or study size")
    p_win = rescue/q if q else 0.5
    discordant, wins, reject_given_d = [1.0], [1.0], [0.0]
    yield 0.0
    for n in range(1, max_n + 1):
        discordant = advance(discordant, q)
        wins = advance(wins, p_win)
        reject_given_d.append(fsum(wins[critical(n):]))
        yield fsum(mass * reject for mass, reject in zip(discordant, reject_given_d, strict=True))


def plan(rescue, harm, cap=1000):
    inspected = {}
    first = None
    for n, power in enumerate(power_series(rescue, harm, cap)):
        if n in {6, 24, 60}:
            inspected[n] = power
        if first is None and power >= 0.90:
            first = dict(meetings=n, per_comparison_power=power,
                         both_power_lower_bound=max(0, 2*power-1), scheduled_model_calls=9*n)
        if first and n >= 60:
            break
    return dict(rescue=rescue, harm=harm, net=rescue-harm, fixed_n_examples=inspected, first=first)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dest", type=Path)
    args = parser.parse_args()
    report = dict(design="One preselected to-do per independent meeting; same assumed discordance versus each baseline.",
                  alpha_one_sided=0.05, power_each=0.90, joint_lower_bound_target=0.80,
                  interpretation="Planning scenarios only, not fitted rates, not observed wins, not a positive-margin test.",
                  rows=[plan(r,h) for r,h in [(0.25,0.05),(0.15,0.05),(0.25,0.15),(0.10,0.05)]])
    with args.dest.open("x",encoding="utf-8") as f:
        json.dump(report, f, indent=2, allow_nan=False)
