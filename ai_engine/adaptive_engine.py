"""CSV-Driven Scikit-learn Adaptive Difficulty Engine & Cognitive Dip Detector (MemoCare AI v2.0)."""
import csv
import math
from pathlib import Path
from typing import Any

import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, f1_score
from sklearn.model_selection import train_test_split

ROOT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_TRAIN_CSV = ROOT_DIR / "data" / "adaptive_training.csv"

DIFFICULTY_TO_INT = {"easy": 0, "medium": 1, "hard": 2}
INT_TO_DIFFICULTY = {0: "easy", 1: "medium", 2: "hard"}
VALID_GAMES = {"card_match", "sequence_recall", "daily_memory"}


def parse_finite_float(val: Any, name: str, lo: float, hi: float) -> float:
    if isinstance(val, bool):
        raise ValueError(f"'{name}' must be a number, not boolean.")
    try:
        num = float(val)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"'{name}' must be a valid number.") from exc
    if not math.isfinite(num):
        raise ValueError(f"'{name}' must be finite (NaN/Infinity rejected).")
    if num < lo or num > hi:
        raise ValueError(f"'{name}' must be between {lo} and {hi}.")
    return num


class AdaptiveCognitiveEngine:
    """
    Loads `data/adaptive_training.csv` (falls back to seeded synthesis only if CSV is missing),
    trains an 80/20 stratified RandomForestClassifier with live Hold-Out Accuracy & Macro-F1,
    and smoothly adapts Easy/Medium/Hard difficulty while guarding against cognitive dips.
    """

    def __init__(self, csv_path: Path | None = None) -> None:
        self.csv_path = csv_path or DEFAULT_TRAIN_CSV
        self.metrics: dict[str, Any] = {}
        self.model = self._train_adaptive_classifier()

    def _train_adaptive_classifier(self) -> RandomForestClassifier:
        X_rows, y_rows = [], []
        source_label = "synthetic_fallback"

        if self.csv_path.exists():
            with self.csv_path.open("r", encoding="utf-8") as f:
                for row in csv.DictReader(f):
                    cd_str = (row.get("current_difficulty") or "").strip().lower()
                    nd_str = (row.get("next_difficulty") or "").strip().lower()
                    if cd_str not in DIFFICULTY_TO_INT or nd_str not in DIFFICULTY_TO_INT:
                        continue
                    try:
                        acc = float(row["accuracy_pct"])
                        rt = float(row["reaction_sec"])
                        err = float(row["error_rate"])
                        if not (math.isfinite(acc) and math.isfinite(rt) and math.isfinite(err)):
                            continue
                        X_rows.append([acc, rt, err, float(DIFFICULTY_TO_INT[cd_str])])
                        y_rows.append(DIFFICULTY_TO_INT[nd_str])
                    except (KeyError, ValueError):
                        continue
            if len(X_rows) >= 50:
                source_label = f"csv:{self.csv_path.name}"

        if len(X_rows) < 50:
            rng = np.random.default_rng(2026)
            X_rows, y_rows = [], []
            for _ in range(900):
                acc = float(rng.uniform(15.0, 100.0))
                rt = float(rng.uniform(1.0, 20.0))
                err = float(rng.uniform(0.0, 1.0))
                cd = int(rng.integers(0, 3))
                if acc >= 85.0 and rt <= 7.0 and err <= 0.20:
                    nd = min(2, cd + 1)
                elif acc < 55.0 or rt >= 13.0 or err >= 0.55:
                    nd = max(0, cd - 1)
                else:
                    nd = cd
                X_rows.append([acc, rt, err, float(cd)])
                y_rows.append(nd)

        X = np.array(X_rows, dtype=np.float32)
        y = np.array(y_rows, dtype=np.int32)
        X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.2, stratify=y, random_state=2026)

        clf = RandomForestClassifier(n_estimators=100, max_depth=8, random_state=2026)
        clf.fit(X_tr, y_tr)
        preds = clf.predict(X_te)

        self.metrics = {
            "dataset_source": source_label,
            "total_rows": int(len(X)),
            "train_rows": int(len(X_tr)),
            "test_rows": int(len(X_te)),
            "holdout_accuracy_pct": round(float(accuracy_score(y_te, preds)) * 100.0, 2),
            "holdout_macro_f1": round(float(f1_score(y_te, preds, average="macro")), 4),
            "algorithm": "RandomForestClassifier (100 trees, stratified 80/20 split)",
        }
        return clf

    def evaluate_session(
        self,
        game_type: str,
        difficulty: str,
        score_pct: float,
        errors: int,
        reaction_time_sec: float,
        items_total: int,
        recent_scores: list[float] | None = None,
    ) -> dict[str, Any]:
        gtype = str(game_type).strip().lower()
        if gtype not in VALID_GAMES:
            raise ValueError(f"Unsupported game_type '{gtype}'. Choose from: {', '.join(sorted(VALID_GAMES))}.")

        diff = str(difficulty).strip().lower()
        if diff not in DIFFICULTY_TO_INT:
            raise ValueError("Difficulty must be one of: easy, medium, hard.")

        acc = parse_finite_float(score_pct, "score_pct", 0.0, 100.0)
        rt = parse_finite_float(reaction_time_sec, "reaction_time_sec", 0.2, 120.0)
        total = int(round(parse_finite_float(items_total, "items_total", 1, 50)))
        err_cnt = int(round(parse_finite_float(errors, "errors", 0, 100)))

        error_rate = min(1.0, err_cnt / max(1, total))
        curr_idx = DIFFICULTY_TO_INT[diff]

        X = np.array([[acc, min(rt, 20.0), error_rate, curr_idx]], dtype=np.float32)
        pred_idx = int(self.model.predict(X)[0])
        proba = float(np.max(self.model.predict_proba(X)[0]))

        # Safety guardrail: never jump two tiers in a single session
        if pred_idx > curr_idx + 1:
            pred_idx = curr_idx + 1
        elif pred_idx < curr_idx - 1:
            pred_idx = curr_idx - 1
        next_diff = INT_TO_DIFFICULTY[pred_idx]

        # Transparent 0-100 Cognitive Stability Score for this session
        speed_pts = max(0.0, min(20.0, (12.0 - min(rt, 12.0)) / 10.0 * 20.0))
        diff_bonus = curr_idx * 4.0
        cog_score = round(min(100.0, max(10.0, acc * 0.76 + speed_pts + diff_bonus)), 1)

        # Cognitive Dip Detection against patient's historical baseline
        hist = [float(s) for s in (recent_scores or []) if math.isfinite(float(s))]
        baseline = round(float(np.mean(hist)), 1) if hist else cog_score
        dip_detected = False
        dip_reason = ""
        if len(hist) >= 2 and (baseline - cog_score) >= 14.0:
            dip_detected = True
            dip_reason = f"Session score ({cog_score}) dropped {baseline - cog_score:.1f} pts below recent baseline ({baseline})."
        elif acc < 45.0:
            dip_detected = True
            dip_reason = f"Low recall accuracy ({acc:.0f}%). Switching to gentler pace and alerting caregiver."

        if next_diff == "hard" and diff != "hard":
            feedback = "Wonderful focus! You are doing so well that we gently increased the next challenge to Hard."
        elif next_diff == "medium" and diff == "easy":
            feedback = "Great memory work! You are ready to step up gently to Medium difficulty."
        elif pred_idx < curr_idx:
            feedback = "Good effort today! We adjusted the next round to a calmer, easier pace so it stays enjoyable."
        else:
            feedback = f"Nice steady session! Staying at {next_diff.title()} difficulty keeps your mind comfortably active."

        return {
            "game_type": gtype,
            "difficulty": diff,
            "next_difficulty": next_diff,
            "model_confidence": round(proba * 100.0, 1),
            "cognitive_score": cog_score,
            "baseline_score": baseline,
            "dip_detected": dip_detected,
            "dip_reason": dip_reason,
            "encouragement": feedback,
        }
