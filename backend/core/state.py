"""Session state management and anti-data-leakage pipeline container."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
import threading
import time
from typing import Any
import uuid

import pandas as pd


@dataclass
class SessionState:
    """Holds all state for a DataLab session, isolating pre-split and post-split transforms."""

    session_id: str = field(default_factory=lambda: uuid.uuid4().hex)
    dataset_name: str | None = None
    dataset_format: str | None = None
    load_meta: dict[str, Any] = field(default_factory=dict)

    # Working dataset (pre-split)
    raw_df: pd.DataFrame | None = None
    df: pd.DataFrame | None = None

    # Undo snapshots & audit log
    undo_stack: list[dict[str, Any]] = field(default_factory=list)
    history: list[dict[str, Any]] = field(default_factory=list)

    # Split state (anti-data-leakage boundary)
    split_locked: bool = False
    target_col: str | None = None
    test_size: float = 0.2
    stratify: bool = True
    random_state: int = 42

    X_train: pd.DataFrame | None = None
    X_test: pd.DataFrame | None = None
    y_train: pd.Series | None = None
    y_test: pd.Series | None = None

    # Pre-outlier snapshot for Before/After comparison
    X_train_pre_outliers: pd.DataFrame | None = None

    # Schema captured at split time BEFORE encoding/scaling (used for Step 06 prediction form)
    original_feature_schema: list[dict[str, Any]] = field(default_factory=list)
    pre_split_ops: list[dict[str, Any]] = field(default_factory=list)

    # Fitted pipeline artifacts (strictly fit on X_train ONLY)
    pipeline: dict[str, Any] = field(default_factory=lambda: {
        "imputers": {},
        "missing_applied": False,
        "iqr_bounds": {},
        "outliers_applied": False,
        "encoded_cols": [],
        "numeric_non_encoded_cols": [],
        "encoders": {},
        "encoding_applied": False,
        "scaler": None,
        "normalization_applied": False,
        "normalization_proof": [],
        "target_encoder": None,
        "final_feature_columns": [],
    })

    # Trained models & hyperparameter sweeps
    trained_models: dict[str, dict[str, Any]] = field(default_factory=dict)
    last_sweeps: dict[str, Any] = field(default_factory=dict)

    def push_undo(self, phase: str, action: str, detail: str, shape_before: tuple[int, int] | None, shape_after: tuple[int, int] | None) -> None:
        """Save a lightweight snapshot for Undo and append an audit log entry."""
        snapshot = {
            "df": self.df.copy(deep=True) if self.df is not None else None,
            "split_locked": self.split_locked,
            "target_col": self.target_col,
            "test_size": self.test_size,
            "stratify": self.stratify,
            "random_state": self.random_state,
            "X_train": self.X_train.copy(deep=True) if self.X_train is not None else None,
            "X_test": self.X_test.copy(deep=True) if self.X_test is not None else None,
            "y_train": self.y_train.copy(deep=True) if self.y_train is not None else None,
            "y_test": self.y_test.copy(deep=True) if self.y_test is not None else None,
            "X_train_pre_outliers": self.X_train_pre_outliers.copy(deep=True) if self.X_train_pre_outliers is not None else None,
            "original_feature_schema": [dict(x) for x in self.original_feature_schema],
            "pre_split_ops": [dict(x) for x in self.pre_split_ops],
            "pipeline": _clone_pipeline_dict(self.pipeline),
            "trained_models": dict(self.trained_models),
            "last_sweeps": dict(self.last_sweeps),
        }
        self.undo_stack.append(snapshot)
        if len(self.undo_stack) > 10:
            self.undo_stack.pop(0)

        self.history.append({
            "id": len(self.history) + 1,
            "phase": phase,
            "action": action,
            "detail": detail,
            "shape_before": list(shape_before) if shape_before else None,
            "shape_after": list(shape_after) if shape_after else None,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })

    def restore_last(self) -> bool:
        """Restore the most recent undo snapshot."""
        if not self.undo_stack:
            return False
        snap = self.undo_stack.pop()
        self.df = snap["df"]
        self.split_locked = snap["split_locked"]
        self.target_col = snap["target_col"]
        self.test_size = snap["test_size"]
        self.stratify = snap["stratify"]
        self.random_state = snap["random_state"]
        self.X_train = snap["X_train"]
        self.X_test = snap["X_test"]
        self.y_train = snap["y_train"]
        self.y_test = snap["y_test"]
        self.X_train_pre_outliers = snap["X_train_pre_outliers"]
        self.original_feature_schema = snap["original_feature_schema"]
        self.pre_split_ops = snap["pre_split_ops"]
        self.pipeline = snap["pipeline"]
        self.trained_models = snap["trained_models"]
        self.last_sweeps = snap["last_sweeps"]
        if self.history:
            self.history.pop()
        return True

    def reset_pipeline_state(self) -> None:
        """Reset back to raw_df while keeping the loaded dataset."""
        self.df = self.raw_df.copy(deep=True) if self.raw_df is not None else None
        self.undo_stack.clear()
        self.history.clear()
        self.split_locked = False
        self.target_col = None
        self.X_train = None
        self.X_test = None
        self.y_train = None
        self.y_test = None
        self.X_train_pre_outliers = None
        self.original_feature_schema = []
        self.pre_split_ops = []
        self.pipeline = {
            "imputers": {},
            "missing_applied": False,
            "iqr_bounds": {},
            "outliers_applied": False,
            "encoded_cols": [],
            "numeric_non_encoded_cols": [],
            "encoders": {},
            "encoding_applied": False,
            "scaler": None,
            "normalization_applied": False,
            "normalization_proof": [],
            "target_encoder": None,
            "final_feature_columns": [],
        }
        self.trained_models.clear()
        self.last_sweeps.clear()


def _clone_pipeline_dict(p: dict[str, Any]) -> dict[str, Any]:
    import copy

    return copy.deepcopy(p)


class SessionStore:
    """Thread-safe in-memory store with TTL + LRU eviction to bound VPS RAM usage."""

    def __init__(self, max_sessions: int = 20, ttl_seconds: int = 7200) -> None:
        self._sessions: dict[str, SessionState] = {}
        self._last_seen: dict[str, float] = {}
        self._lock = threading.Lock()
        self._default_id = "default"
        self._max_sessions = max_sessions
        self._ttl_seconds = ttl_seconds

    def _evict_locked(self, now: float) -> None:
        expired = [sid for sid, ts in self._last_seen.items() if now - ts > self._ttl_seconds]
        for sid in expired:
            self._sessions.pop(sid, None)
            self._last_seen.pop(sid, None)
        while len(self._sessions) > self._max_sessions:
            oldest_sid = min(self._last_seen, key=self._last_seen.get)
            self._sessions.pop(oldest_sid, None)
            self._last_seen.pop(oldest_sid, None)

    def get(self, session_id: str | None = None) -> SessionState:
        sid = session_id or self._default_id
        now = time.monotonic()
        with self._lock:
            self._evict_locked(now)
            if sid not in self._sessions:
                self._sessions[sid] = SessionState(session_id=sid)
            self._last_seen[sid] = now
            self._evict_locked(now)
            return self._sessions[sid]

    def reset_session(self, session_id: str | None = None) -> SessionState:
        sid = session_id or self._default_id
        now = time.monotonic()
        with self._lock:
            self._sessions[sid] = SessionState(session_id=sid)
            self._last_seen[sid] = now
            self._evict_locked(now)
            return self._sessions[sid]
