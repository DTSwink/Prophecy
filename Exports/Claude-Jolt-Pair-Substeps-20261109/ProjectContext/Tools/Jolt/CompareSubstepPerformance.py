"""Compare accepted isolated crowd reports using observed (not requested) substeps."""
import argparse
import gzip
import json
import statistics
from collections import Counter
from pathlib import Path


def stats(values):
    ordered = sorted(values)
    return dict(mean_ms=statistics.fmean(values), median_ms=statistics.median(values),
                p95_ms=ordered[min(len(ordered) - 1, int(.95 * len(ordered)))])


def summarize(path):
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8-sig") as source:
        report = json.load(source)
    if report.get("error") or len(report["passes"]) != 1:
        raise ValueError(f"Unaccepted report {path}: {report.get('error')}")
    run = report["passes"][0]
    validation = run["multi_jolt_validation"]
    nn = run["actual_nn_validation"]
    frames = run["multi_jolt_frames"]
    if len(frames) != report["sample_frames"] or len(run["world_ms"]) != len(frames):
        raise ValueError(f"Incomplete measured window: {path}")
    steps = {f["jolt"]["last_collision_steps"] for f in frames}
    if not validation["success"] or not nn["success"] or len(steps) != 1:
        raise ValueError(f"Incomplete validation: {path}")
    if any(f["jolt"]["faulted"] or f["jolt"]["update_error_bits"] for f in frames):
        raise ValueError(f"Physics fault: {path}")
    # The legacy fixture warms up in Chaos before admitting Jolt. Exclude the
    # first second after that handoff from the steady-state timing comparison.
    steady = frames[60:]
    if not steady:
        raise ValueError("Need more than 60 measured frames for steady-state comparison")
    return dict(report=str(path.resolve()), substeps=steps.pop(), count=report["count"],
                validated_frames=len(frames), measured_frames=len(steady), discarded_handoff_frames=60,
                world=stats(run["world_ms"][60:]), all_frames_world=stats(run["world_ms"]),
                jolt=stats([f["jolt"]["last_step_ms"] for f in steady]),
                physics_update=stats([f["jolt"]["step_parts_ms"]["physics_update_including_servo"] for f in steady]),
                bodies=sorted({f["jolt"]["bodies"] for f in frames}),
                active_bodies=sorted({f["jolt"]["active_bodies"] for f in frames}),
                joints=sorted({f["jolt"]["constraints"] for f in frames}),
                nn_steps=nn["completed_nn_steps"], hits=nn["physical_hit_delegates_delivered"],
                game_thread_processor_control=report["game_thread_processor_control"],
                sampled_begin_processors=dict(Counter(f["processor_provenance"]["begin"]["logical_processor_index"] for f in steady)),
                nn_inference_ms=nn["mean_nn_inference_ms_per_world_frame"],
                max_query_position_error_cm=validation["max_query_bone_position_cm"],
                max_feedback_position_error_cm=validation["max_feedback_render_position_cm"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reports", nargs="+", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    trials = [summarize(path) for path in args.reports]
    groups = {}
    for step in sorted({t["substeps"] for t in trials}):
        rows = [t for t in trials if t["substeps"] == step]
        groups[str(step)] = {"repetitions": len(rows)}
        for scope in ("world", "jolt", "physics_update"):
            means = [r[scope]["mean_ms"] for r in rows]
            groups[str(step)][scope] = dict(mean_ms=statistics.fmean(means),
                                            trial_mean_min_ms=min(means), trial_mean_max_ms=max(means))
    result = dict(trials=trials, groups=groups,
                  scope="CPU wall intervals; no rendered FPS. Trials must use identical workload/settings except substeps.")
    for name, lower, upper in (("four_vs_two", "2", "4"), ("two_vs_one", "1", "2"), ("four_vs_one", "1", "4")):
        if lower not in groups or upper not in groups:
            continue
        result[name] = {}
        for scope in ("world", "jolt", "physics_update"):
            low, high = [groups[s][scope]["mean_ms"] for s in (lower, upper)]
            result[name][scope] = dict(extra_ms=high-low, ratio=high/low, extra_percent=100*(high/low-1))
    encoded = json.dumps(result, indent=2, allow_nan=False)
    if args.output:
        with args.output.open("x", encoding="utf-8") as output:
            output.write(encoded + "\n")
    print(encoded)
