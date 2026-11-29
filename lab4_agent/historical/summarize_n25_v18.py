#!/usr/bin/env python3
"""Audit v1.8 historical saved-record coverage using only the original diagnostic archive."""
import argparse
import csv
import hashlib
import io
import json
import re
from pathlib import Path
from zipfile import ZipFile


SOURCE_SHA = "73f7e0bce9b7cc99f0fa0ddeb3f3fd295589162ac654846d35a103fd10a246f3"
BRANCHES = {"sam3_text_sam31": "A", "owl_sam3_sam31": "B"}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def demand(condition, message):
    if not condition:
        raise ValueError(message)


def read_member(archive, manifest, name):
    data = archive.read(name)
    record = manifest[name]
    demand(record["bytes"] == len(data) and record["sha256"] == sha(data), "Invalid archived member")
    return data


def write_csv(path, rows):
    with path.open("x", newline="") as dest:
        writer = csv.DictWriter(dest, rows[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def extract(archive, manifest):
    frames_file = "run/numerical/per_frame.csv"
    viewer_file = "run/export/viewer/viewer_manifest.json"
    status_file = "run/STATUS.json"
    keys = [frames_file, viewer_file, status_file]
    rows = {}
    csv_bytes = read_member(archive, manifest, frames_file)
    for row in csv.DictReader(io.StringIO(csv_bytes.decode())):
        key = (row["scene_id"], row["pipeline"], int(row["frame_index"]))
        demand(key not in rows and row["status"] == "PASS", "Duplicate or invalid saved frame")
        rows[key] = row
    viewer = json.loads(read_member(archive, manifest, viewer_file))
    state = json.loads(read_member(archive, manifest, status_file))["status"]
    demand(viewer["test_fixture"] is False and viewer["gold_used"] is False, "Invalid provenance")
    output, windows, visited = [], [], set()
    for scene_no, scene in enumerate(sorted(viewer["scenes"], key=lambda s: s["scene_id"]), 1):
        scene_id = scene["scene_id"]
        local_id = f"S{scene_no:02d}"
        demand(scene["split"] == "dev" and scene["source_video_verified"], "Unknown source binding")
        demand(set(scene["pipelines"]) == BRANCHES.keys(), "Unexpected branch coverage")
        source_frames = {f["frame_index"]: f for f in scene["frames"]}
        refresh = set(scene["refresh_indices"])
        for name in BRANCHES:
            branch = BRANCHES[name]
            lane = scene["pipelines"][name]
            scheduled = int(lane["scheduled_frames"])
            demand(scheduled == scene["frame_count"] == len(source_frames), "Different source frame schedule")
            frame_ids = {int(i) for i in lane["frame_data"]}
            demand(len(frame_ids) == lane["available_frames"], "Saved ledger mismatch")
            present = set()
            by_frame = {}
            for idx in sorted(frame_ids):
                key = (scene_id, name, idx)
                row = rows[key]
                visited.add(key)
                source = source_frames[idx]
                demand(row["pts_s"] != "" and float(row["pts_s"]) == float(source["pts_s"]), "PTS mismatch")
                demand(bool(re.fullmatch("[0-9a-f]{64}", source["source_frame_sha256"])), "Invalid source frame hash")
                visible = int(row["visible_masks"])
                demand(visible >= 0, "Invalid mask count")
                if visible:
                    present.add(idx)
                by_frame[idx] = (source, visible, row["pts_s"])
            fail_member = f"run/logs/failures/{scene_id}.track.{name}.json"
            oom = False
            if fail_member in manifest:
                fail = json.loads(read_member(archive, manifest, fail_member))
                oom = fail.get("exception") == "OutOfMemoryError"
                keys.append(fail_member)
            output.append(dict(scene=local_id, branch=branch, stream_status=lane["status"],
                               scheduled=scheduled, saved=len(frame_ids), unavailable=scheduled-len(frame_ids),
                               saved_refresh=len(frame_ids & refresh), saved_nonrefresh=len(frame_ids-refresh),
                               saved_refresh_with_masks=len(present & refresh), saved_nonrefresh_with_masks=len(present-refresh),
                               recorded_oom=int(oom)))
            # Fixed first refresh and next two native frames; no evidence from later windows enters the excerpt.
            start = min(refresh)
            demand(set(range(start, start+3)).issubset(frame_ids) and len(refresh.intersection(range(start,start+3))) == 1,
                   "First three-frame causal window unavailable")
            for idx in range(start, start+3):
                source, count, pts = by_frame[idx]
                windows.append(dict(case_id=f"V18_{local_id}_{branch}", scene=local_id, branch=branch,
                                    local_frame_index=idx, native_source_frame_index=source["source_frame_index"],
                                    native_pts_s=pts, source_frame_sha256=source["source_frame_sha256"],
                                    is_refresh=int(idx in refresh), saved=1, visible_mask_count=count))
    demand(visited == rows.keys(), "Primary source and viewer have different saved rows")
    sums = {k:sum(r[k] for r in output) for k in ("scheduled", "saved", "unavailable", "saved_refresh",
            "saved_nonrefresh", "saved_refresh_with_masks", "saved_nonrefresh_with_masks", "recorded_oom")}
    return output, windows, dict(run_version="v1.8", archive_sha256=SOURCE_SHA, reported_run_state=state,
        archive_member_hashes={k:manifest[k]["sha256"] for k in sorted(keys)}, branch_pairs=len(output),
        scenes=len(viewer["scenes"]), totals=sums, complete_streams=sum(r["stream_status"] == "PASS" for r in output),
        partial_streams=sum(r["stream_status"] == "PARTIAL" for r in output),
        saved_means="Frame exists in numerical output and viewer. Legacy records lack an independently checked transactional commit.",
        missing_means="No saved result for that scheduled frame; mask count unknown.",
        reference_scope="Reference-free mechanical coverage only. Physical identity, mask correctness, and tracking accuracy unassessed.")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--diagnostics", required=True, type=Path)
    cli.add_argument("--out", required=True, type=Path, help="Fresh output directory")
    opt = cli.parse_args()
    if opt.out.exists():
        cli.error("Use a new output directory")
    demand(sha(opt.diagnostics.read_bytes()) == SOURCE_SHA, "Unexpected diagnostic archive")
    with ZipFile(opt.diagnostics) as archive:
        manifest = json.loads(archive.read("BUNDLE_MANIFEST.json"))
        rows, windows, summary = extract(archive, manifest)
    opt.out.mkdir(parents=True)
    write_csv(opt.out / "n25_v18_branch_coverage.csv", rows)
    write_csv(opt.out / "n25_v18_saved_window_excerpts.csv", windows)
    (opt.out / "n25_v18_provenance.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary["totals"], sort_keys=True))


if __name__ == "__main__":
    main()
