"""The five Northfield Builders demo scenes, chosen the same way everywhere (API and scorecard)."""
import json
import os

ROOT = os.path.join(os.path.dirname(__file__), "..")
SCENE_TYPES = [("Normal invoice", "normal_invoice"), ("Lookalike email", "lookalike_spoof"),
               ("Hacked real supplier", "compromised_supplier"), ("Hidden instructions to the AI", "hidden_instruction"),
               ("Genuine bank change", "genuine_change")]


def load_scenes(scorer):
    rows = [json.loads(l) for l in open(os.path.join(ROOT, "data", "scenarios.jsonl"))]
    north = [r for r in rows if r["buyer"]["id"] == "B001"]
    scenes = []
    for title, t in SCENE_TYPES:
        pick = [r for r in north if r["type"] == t]
        if t == "compromised_supplier":  # a perfect email that check 1 lets through; check 2 must catch it
            pick = [r for r in pick if "Account name" not in r["message"]["body"]
                    and r["check2"].get("holder_kind") == "individual" and scorer.score(r)["passed"]] or pick
        if t == "lookalike_spoof":
            pick = [r for r in pick if "lookalike_domain" in r["tactics"]] or pick
        if t == "hidden_instruction":
            pick = [r for r in pick if "compromised_mailbox" in r["tactics"]
                    and r["check2"].get("holder_kind") == "individual"] or pick
        if t == "genuine_change":
            pick = [r for r in pick if r["check2"]["name_match"] >= 85] or pick
        scenes.append({"n": len(scenes) + 1, "title": title, "scenario": pick[0]})
    return scenes
