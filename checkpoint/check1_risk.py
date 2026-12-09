"""Check 1: read the request for warning signs and hidden instructions.

Wraps the trained XGBoost model and the hidden-instruction detector. Returns a 0 to 100 risk
score, a level, and up to five plain-language reasons ranked by how much each signal pushed
the model's score up (XGBoost per-feature contributions).
"""
import os
import sys

import joblib
import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix, hstack
from xgboost import DMatrix

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(ROOT, "models"))
from features import REASONS, extract, text_of  # noqa: E402

ART = os.path.join(ROOT, "models", "artifacts")


class RiskScorer:
    def __init__(self):
        m = joblib.load(os.path.join(ART, "check1_model.joblib"))
        self.model, self.threshold, self.cols = m["model"], m["threshold"], m["feature_names"]
        d = joblib.load(os.path.join(ART, "injection_detector.joblib"))
        self.det, self.cvec, self.det_thr = d["model"], d["vectorizer"], d["threshold"]

    def score(self, scenario):
        feats, reasons = extract(scenario)
        X = pd.DataFrame([feats])[self.cols]
        p = float(self.model.predict_proba(X)[0, 1])
        contrib = self.model.get_booster().predict(DMatrix(X), pred_contribs=True)[0][:-1]
        ranked = sorted(zip(self.cols, contrib), key=lambda t: -t[1])
        reason_map = dict(reasons)
        top = [reason_map[k] for k, c in ranked if c > 0 and k in reason_map and k != "bank_change"][:5]
        for k, r in reasons:  # keep rule reasons the model did not rank, up to five total
            if r not in top and len(top) < 5 and k != "bank_change":
                top.append(r)

        C = self.cvec.transform([text_of(scenario)])
        C2 = hstack([C, csr_matrix(np.array([[feats["injection"], feats["instruction_with_account"]]], float) * 3)])
        p_inj = float(self.det.predict_proba(C2)[0, 1])
        injection = p_inj > self.det_thr and (feats["injection"] > 0 or feats["instruction_with_account"] > 0)
        if injection and REASONS["injection"] not in top:
            top.insert(0, REASONS["injection"])

        flagged = p >= self.threshold or injection
        level = "high" if p >= max(0.85, self.threshold) or injection else "medium" if flagged else "low"
        return {"score": int(round(p * 100)), "level": level, "passed": not flagged,
                "hidden_instructions": bool(injection), "reasons": top[:5],
                "threshold": int(round(self.threshold * 100))}
