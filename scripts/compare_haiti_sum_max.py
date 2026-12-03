#!/usr/bin/env python3
"""Compare RF-feasible first-fit, Max, and Sum on the fixed Haiti snapshot."""

import argparse
import csv
import json
import math
import pickle
import sys
from pathlib import Path
from time import perf_counter

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from spectrum_management.greedy_coordinated import _order_satellites
from utils.distance_tools.distance_tools import geodetic2cartesian
from utils.h3_compat import cell_to_latlon, k_ring
from utils.tles.read_tles import read_tles
from workflows.generate_flows import shell_satellite_ranges

CHANNELS = range(8)
REUSE_SLOTS = range(4)
INR_LIMIT = 10 ** (-12 / 10)


def load_scenario(graph_path, peak_fraction, footprint_km):
    with graph_path.open("rb") as snapshot:
        graph = pickle.load(snapshot)
    with (ROOT / "inputs/cells/haiti.txt").open() as source:
        rows = sorted(csv.DictReader(source), key=lambda row: -int(row["population"]))
    cells = [row["h3_index"] for row in rows]
    if len(cells) != 136:
        raise ValueError("The fixed experiment requires 136 Haiti cells")
    constellation = ROOT / "constellation_configurations/configs/starlink_5shells"
    shells = shell_satellite_ranges(constellation)
    cell_index = {cell: index for index, cell in enumerate(cells)}
    neighbors = [{cell_index[n] for n in k_ring(cell, 1) if n in cell_index} for cell in cells]
    centers = np.array([geodetic2cartesian(*cell_to_latlon(cell), 0) for cell in cells])
    visibility = [
        [sat for sat in graph.predecessors(cell)
         if isinstance(sat, int) and 0 <= sat < shells[-1][1]
         and any(isinstance(peer, int) for peer in graph.predecessors(sat))]
        for cell in cells
    ]

    constellation_tles = read_tles(str(constellation / "tles.txt"))
    epoch = str(constellation_tles["epoch"])
    satellites = {sat for candidates in visibility for sat in candidates}
    directions = {}
    ranges = {}
    for sat in satellites:
        orbit = constellation_tles["satellites"][sat]
        orbit.compute(epoch, epoch=epoch)
        position = geodetic2cartesian(
            math.degrees(orbit.sublat), math.degrees(orbit.sublong), orbit.elevation
        )
        rays = centers - position
        ranges[sat] = np.linalg.norm(rays, axis=1)
        directions[sat] = rays / ranges[sat][:, None]

    # Gaussian beam gain in the off-axis angle, with inverse-square range loss.
    angular_width = math.atan(footprint_km / 550)
    leakage = {}
    for index, candidates in enumerate(visibility):
        for sat in candidates:
            rays = directions[sat]
            off_axis = np.arccos(np.clip(rays @ rays[index], -1, 1))
            range_factor = (550_000 / ranges[sat]) ** 2
            leakage[index, sat] = (
                INR_LIMIT * peak_fraction * range_factor * np.exp(-(off_axis / angular_width) ** 2)
            )
    candidates = [_order_satellites(visible, shells, {}, len(shells)) for visible in visibility]
    return neighbors, candidates, leakage


def allocate(scenario, policy):
    neighbors, candidates, leakage = scenario
    mapping = {}
    used_resources = set()
    active = [[] for _ in CHANNELS]
    accumulated = {}
    evaluations = 0
    started = perf_counter()

    # Match the coordinated traversal and its retry pass for unfilled slots.
    for _ in range(2):
        for cell, ordered in enumerate(candidates):
            for channel in CHANNELS:
                if (cell, channel) in mapping:
                    continue
                peers = active[channel]
                peer_cells = np.array([peer[0] for peer in peers], dtype=int)
                incoming = math.fsum(leakage[peer][cell] for peer in peers)
                prior = np.array([accumulated[channel, peer] for peer in peers])
                blocked = {sat for receiver, sat in peers if receiver in neighbors[cell]}
                best = None
                best_score = math.inf
                for sat in ordered:
                    if sat in blocked:
                        continue
                    slots = [reuse for reuse in REUSE_SLOTS
                             if (sat, channel, reuse) not in used_resources]
                    if not slots:
                        continue
                    # Reuse slots have identical RF values in this model.
                    delta = leakage[cell, sat][peer_cells]
                    after = prior + delta
                    if incoming > INR_LIMIT or np.any(after > INR_LIMIT):
                        evaluations += len(slots)
                        continue
                    if policy == "first-feasible":
                        evaluations += 1
                        best = sat, slots[0], after
                        break
                    evaluations += len(slots)
                    existing = after.max(initial=0) if policy == "max" else math.fsum(after)
                    score = (incoming + existing) / INR_LIMIT
                    if score < best_score:
                        best_score = score
                        best = sat, slots[0], after

                if best is None:
                    continue
                sat, reuse, after = best
                mapping[cell, channel] = sat, reuse
                used_resources.add((sat, channel, reuse))
                accumulated[channel, (cell, sat)] = incoming
                for peer, power in zip(peers, after):
                    accumulated[channel, peer] = power
                peers.append((cell, sat))

    elapsed = perf_counter() - started
    violations = 0
    worst_fraction = 0.0
    for channel in CHANNELS:
        for receiver in active[channel]:
            total = math.fsum(leakage[tx][receiver[0]] for tx in active[channel] if tx != receiver)
            if not math.isclose(total, accumulated[channel, receiver], abs_tol=1e-12):
                raise AssertionError("Cached power disagrees with independent final audit")
            violations += total > INR_LIMIT + 1e-12
            worst_fraction = max(worst_fraction, total / INR_LIMIT)
    return {
        "policy": policy,
        "accepted_assignments": len(mapping),
        "served_cells": len({cell for cell, _ in mapping}),
        "nominal_admitted_gbps": round(len(mapping) * 1.28, 2),
        "final_inr_violations": violations,
        "candidate_evaluations": evaluations,
        "allocator_seconds": round(elapsed, 3),
        "worst_budget_fraction": round(worst_fraction, 6),
    }


def check_slide_example():
    incoming = 0.001972142
    existing = {
        5560: (0.162519510, 0.185525107, 0.186084569),
        4318: (0.162541201, 0.185408362, 0.186111348),
    }
    winners = {
        "max": min(existing, key=lambda sat: incoming + max(existing[sat])),
        "sum": min(existing, key=lambda sat: incoming + math.fsum(existing[sat])),
    }
    if winners != {"max": 5560, "sum": 4318}:
        raise AssertionError(f"Unexpected ranking for the slide example: {winners}")
    return winners


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("graph", type=Path, help="Locally generated Haiti t=0 snapshot")
    parser.add_argument("--peak-fraction", type=float, default=0.2)
    parser.add_argument("--footprint-km", type=float, default=30.0)
    args = parser.parse_args()
    if any(not math.isfinite(value) or value <= 0
           for value in (args.peak_fraction, args.footprint_km)):
        parser.error("Model parameters must be finite and positive")
    scenario = load_scenario(args.graph, args.peak_fraction, args.footprint_km)
    result = {
        "graph": str(args.graph),
        "peak_budget_fraction": args.peak_fraction,
        "footprint_km_at_550_km": args.footprint_km,
        "slide_example_winners": check_slide_example(),
        "results": [allocate(scenario, policy) for policy in ("first-feasible", "max", "sum")],
    }
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
