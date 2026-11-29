#!/usr/bin/env python3
import argparse
import hashlib
import itertools
import json
import os
import random
import sys
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import score


def row(name, x0, x1, category=1):
    return {"id": name, "box": [x0, 0, x1, 1], "category": category}


class Matching(unittest.TestCase):
    def test_duplicates_use_each_object_once(self):
        refs = [row("g", 0, 1)]
        pred = [row("b", 0, 1), row("a", 0, 1)]
        result = score.score_boxes(pred, refs)
        self.assertEqual(result["localization_pairs"], [["a", "g", 1.0]])
        self.assertEqual(score.metrics([result])["gold_support_yield"]["value"], .5)

    def test_cardinality_precedes_perfect_pair(self):
        refs = [row("1", 0, .4), row("2", .1, .48)]
        pred = [row("1", 0, .4), row("2", 0, .24)]
        pairs = score.match(pred, refs)
        self.assertEqual([(p, g) for p, g, _, _ in pairs], [("1", "2"), ("2", "1")])

    def test_max_sum_after_cardinality_and_separate_category(self):
        refs = [row("g1", 0, .8, 1), row("g2", .1, .9, 2)]
        pred = [row("p1", .1, .9, 1), row("p2", 0, .8, 2)]
        result = score.score_boxes(pred, refs)
        self.assertEqual(result["iou_sum"], 2)
        self.assertEqual(result["class_agree_geometric"], 0)
        self.assertEqual(result["class_matched"], 2)

    def test_threshold_unknowns_and_empty_denominator(self):
        g = row("g", 0, 1, -1)
        self.assertEqual(len(score.match([row("p", 0, .5, -1)], [g])), 1)
        self.assertEqual(score.match([row("p", 0, .499999)], [g]), [])
        self.assertEqual(score.match([row("p", 0, .5, -1)], [g], True), [])
        m = score.metrics([score.score_boxes([], [g])])
        self.assertEqual(m["reviewed_object_recall"]["value"], 0)
        self.assertIsNone(m["gold_support_yield"]["value"])
        self.assertIsNone(m["category_recall_on_mapped_references"]["value"])

    def test_ties_ignore_input_order(self):
        refs = [row("g2", 0, 1), row("g1", 0, 1)]
        pred = [row("p2", 0, 1), row("p1", 0, 1), row("p3", 0, 1)]
        self.assertEqual(score.match(pred, refs), score.match(pred[::-1], refs[::-1]))

    def test_small_graphs_against_permutation_search(self):
        rng = random.Random(295)
        for n, m in itertools.product(range(1, 4), range(1, 5)):
            for trial in range(12):
                ps = [row(str(i), rng.randint(0, 4)/10, rng.randint(6, 10)/10) for i in range(n)]
                gs = [row(str(j), rng.randint(0, 4)/10, rng.randint(6, 10)/10) for j in range(m)]
                overlap = [[score.iou(score.exact_box(p["box"]), score.exact_box(g["box"])) for g in gs] for p in ps]
                best = (0, 0)
                for size in range(1, min(n, m) + 1):
                    for left in itertools.combinations(range(n), size):
                        for right in itertools.permutations(range(m), size):
                            values = [overlap[a][b] for a, b in zip(left, right)]
                            if min(values) >= Fraction(1, 2):
                                best = max(best, (size, sum(values)))
                found = score.match(ps, gs)
                self.assertEqual((len(found), sum(p[2] for p in found)), best)


class SealedIntegration(unittest.TestCase):
    def test_fixture_full_route_and_tamper(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            runtime=root/"runtime"
            score.runner.demo(argparse.Namespace(out=runtime))
            c=json.loads((runtime/"cases.json").read_text())["cases"][0]
            data=dict(schema_version=1,data_kind="synthetic_fixture",category_map_sha256=hashlib.sha256(b"fixture map").hexdigest(),
                      cases=[dict(id=c["id"],frame=c["frame"],pts_us=c["pts_us"],frame_sha256=c["frame_sha256"],
                                  reference_source_sha256=hashlib.sha256(b"fixture review").hexdigest(),
                                  objects=[dict(id="G1",box=[0.2,0.1,0.5,0.8],category=1)])])
            gold=root/"reference.json"
            gold.write_text(json.dumps(data))
            args=argparse.Namespace(gold=gold,lock=runtime/"lock.json",run=[runtime/"C01-run"],runs=[],
                                    out=root/"offline"/"evaluation.json",gold_sha256=hashlib.sha256(gold.read_bytes()).hexdigest())
            score.calculate(args)
            result=json.loads(args.out.read_text())
            self.assertEqual(result["case_rows"][0]["localized"],1)
            self.assertEqual(result["policies"][0]["all_eligible_attempts"]["category_aware_recall"]["numerator"],1)
            self.assertEqual(result["retrospective_gold_oracle"][0]["category_upper_bound"],1)
            args.out=root/"offline"/"tampered.json"
            a=json.loads((runtime/"C01-run/final.json").read_text())
            a["selected_predictions"]=[]
            (runtime/"C01-run/final.json").write_text(json.dumps(a))
            with self.assertRaisesRegex(ValueError,"seal digest"):
                score.calculate(args)

    def test_wrong_frame_and_missing_reference(self):
        c={"id":"C1","kind":"spatial","frame":0,"pts_us":0,"frame_sha256":"a"*64}
        obj={"schema_version":1,"data_kind":"research","category_map_sha256":"b"*64,"cases":[]}
        _, refs=score.gold_cases(json.dumps(obj),{"data_kind":"research"},{"C1":c})
        self.assertEqual(refs,{})
        obj["cases"]=[{"id":"C1","frame":1,"pts_us":0,"frame_sha256":"a"*64,"objects":[],"reference_source_sha256":"c"*64}]
        with self.assertRaisesRegex(ValueError,"wrong case"):
            score.gold_cases(json.dumps(obj),{"data_kind":"research"},{"C1":c})


if __name__ == "__main__":
    unittest.main(verbosity=2)
