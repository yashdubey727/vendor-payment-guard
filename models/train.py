"""Train and compare check 1 models, plus the hidden-instruction detector.

Ladder (each must beat the last):
  1. rules       hand-weighted warning signs
  2. text_lr     TF-IDF on subject + body, logistic regression
  3. feat_xgb    XGBoost on engineered features (sender, domain, holder, language signals)
  4. full_xgb    XGBoost on engineered features + TF-IDF text

Thresholds are chosen on the validation split so that at most 5% of legitimate messages are
flagged, then applied unchanged to the test split (suppliers never seen in training).
"""
import json
import os
import sys

import joblib
import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix, hstack
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, precision_score, recall_score
from xgboost import XGBClassifier

sys.path.insert(0, os.path.dirname(__file__))
from features import extract, text_of  # noqa: E402

ROOT = os.path.join(os.path.dirname(__file__), "..")
ART = os.path.join(ROOT, "models", "artifacts")
TARGET_FPR = 0.05
RULE_W = {"injection": 3, "holder_individual": 3, "homoglyph": 3, "domain_lookalike": 3, "freemail": 2,
          "reply_to_mismatch": 3, "domain_mismatch": 1, "holder_mismatch": 1.5, "unknown_sender": 1,
          "avoid_phone": 1.5, "secrecy": 1.5, "urgency": 0.75, "bank_change": 1}


def load():
    rows = [json.loads(l) for l in open(os.path.join(ROOT, "data", "scenarios.jsonl"))]
    feats = [extract(s)[0] for s in rows]
    df = pd.DataFrame(feats)
    meta = pd.DataFrame({"split": [s["split"] for s in rows], "type": [s["type"] for s in rows],
                         "y": [s["label"]["is_fraud"] for s in rows],
                         "inj": [int("prompt_injection" in s["tactics"]) for s in rows],
                         "benign_note": [int("benign_system_note" in s["tactics"]) for s in rows],
                         "tmpl": [s.get("injection_template", -1) for s in rows],
                         "text": [text_of(s) for s in rows], "id": [s["scenario_id"] for s in rows]})
    return rows, df, meta


def threshold_at_fpr(scores, y, fpr=TARGET_FPR):
    neg = np.sort(scores[y == 0])
    return float(neg[int(np.ceil((1 - fpr) * len(neg))) - 1]) + 1e-9 if len(neg) else 0.5


def report(name, s_val, s_test, meta):
    va, te = meta[meta.split == "val"], meta[meta.split == "test"]
    thr = threshold_at_fpr(s_val, va.y.values)
    pred = (s_test >= thr).astype(int)
    y = te.y.values
    out = {"model": name, "threshold": round(thr, 4),
           "precision": round(precision_score(y, pred), 3), "recall": round(recall_score(y, pred), 3),
           "false_flag_rate": round(float(((pred == 1) & (y == 0)).sum() / max(1, (y == 0).sum())), 3),
           "pr_auc": round(average_precision_score(y, s_test), 3)}
    by_type = {}
    for t, g in te.assign(pred=pred).groupby("type"):
        by_type[t] = round(float(g.pred.mean()), 3)  # share flagged
    out["flag_rate_by_type"] = by_type
    return out, thr


def main():
    os.makedirs(ART, exist_ok=True)
    rows, X, meta = load()
    tr, va, te = (meta.split == s for s in ("train", "val", "test"))
    results = []

    # 1. rules
    rule = X.apply(lambda r: sum(w * min(1, r[k]) for k, w in RULE_W.items()), axis=1).values
    results.append(report("rules", rule[va], rule[te], meta)[0])

    # 2. text only
    vec = TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True)
    T = vec.fit(meta.text[tr]).transform(meta.text)
    lr = LogisticRegression(max_iter=3000, C=2.0).fit(T[tr.values], meta.y[tr])
    s = lr.predict_proba(T)[:, 1]
    results.append(report("text_lr", s[va], s[te], meta)[0])

    # 3. engineered features
    params = dict(n_estimators=300, max_depth=4, learning_rate=0.08, subsample=0.9, colsample_bytree=0.8,
                  eval_metric="logloss", random_state=7)
    fx = XGBClassifier(**params).fit(X[tr], meta.y[tr])
    s_fx = fx.predict_proba(X)[:, 1]
    results.append(report("feat_xgb", s_fx[va], s_fx[te], meta)[0])

    # 4. features + text
    F = hstack([csr_matrix(X.values.astype(float)), T]).tocsr()
    full = XGBClassifier(**params).fit(F[tr.values], meta.y[tr])
    s_full = full.predict_proba(F)[:, 1]
    r, thr = report("full_xgb", s_full[va], s_full[te], meta)
    results.append(r)

    # hidden-instruction detector, tested on injection wording it never saw
    held = set(range(0, 18, 3))  # every third template is held out of training
    inj_tr = tr & ~meta.tmpl.isin(held)
    cvec = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=3, sublinear_tf=True)
    C = cvec.fit(meta.text[inj_tr]).transform(meta.text)
    C2 = hstack([C, csr_matrix(X[["injection", "instruction_with_account"]].values.astype(float) * 3)]).tocsr()
    det = LogisticRegression(max_iter=3000, C=4.0, class_weight="balanced").fit(C2[inj_tr.values], meta.inj[inj_tr])
    si = det.predict_proba(C2)[:, 1]
    tthr = threshold_at_fpr(si[va.values], meta.inj[va].values, 0.02)
    tt = meta[te].assign(p=(si[te.values] >= tthr).astype(int))
    inj = {"threshold": round(tthr, 4),
           "recall_seen_templates": round(float(tt[(tt.inj == 1) & ~tt.tmpl.isin(held)].p.mean()), 3),
           "recall_unseen_templates": round(float(tt[(tt.inj == 1) & tt.tmpl.isin(held)].p.mean()), 3),
           "false_flag_benign_system_notes": round(float(tt[tt.benign_note == 1].p.mean()), 3),
           "false_flag_all_clean": round(float(tt[tt.inj == 0].p.mean()), 3)}

    # save the production model, its threshold and feature names
    # production model: engineered features only (beat the text model on validation, and every
    # signal it uses can be explained to the office manager)
    r_fx, thr_fx = report("feat_xgb", s_fx[va], s_fx[te], meta)
    joblib.dump({"model": fx, "threshold": thr_fx, "feature_names": list(X.columns)},
                os.path.join(ART, "check1_model.joblib"))
    # where does text-based detection of hacked suppliers come from?
    comp = meta[te & (meta.type == "compromised_supplier")].assign(p=(s_fx[te & (meta.type == "compromised_supplier")] >= thr_fx).astype(int),
                                                                  stated=X.holder_stated[te & (meta.type == "compromised_supplier")])
    hacked = {"flagged_when_holder_name_stated": round(float(comp[comp.stated == 1].p.mean()), 3),
              "flagged_when_holder_name_absent": round(float(comp[comp.stated == 0].p.mean()), 3)}
    joblib.dump({"model": det, "vectorizer": cvec, "threshold": tthr},
                os.path.join(ART, "injection_detector.joblib"))
    metrics = {"check1": results, "production_model": "feat_xgb", "hacked_supplier_breakdown": hacked,
               "injection_detector": inj,
               "n": {"train": int(tr.sum()), "val": int(va.sum()), "test": int(te.sum())},
               "target_false_flag_rate": TARGET_FPR}
    with open(os.path.join(ART, "metrics.json"), "w") as f:
        json.dump(metrics, f, indent=2)
    print(pd.DataFrame([{k: v for k, v in r.items() if k != "flag_rate_by_type"} for r in results]).to_string(index=False))
    print("\nshare flagged on test, by scenario type:")
    print(pd.DataFrame({r["model"]: r["flag_rate_by_type"] for r in results}).to_string())
    print("\nhacked suppliers, production model:", hacked)
    print("\ninjection detector:", json.dumps(inj, indent=1))


if __name__ == "__main__":
    main()
