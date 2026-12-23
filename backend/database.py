"""SQLAlchemy SQLite models for MemoCare AI (Patient Profile, Sessions, Reminders, Quiz, Alerts)."""
import hashlib
import hmac
import json
import os
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import Boolean, Column, DateTime, Float, Integer, String, Text, create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

ROOT_DIR = Path(__file__).resolve().parent.parent
ARTIFACTS_DIR = ROOT_DIR / "artifacts"
ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)

DB_PATH = ARTIFACTS_DIR / "memocare.db"
engine = create_engine(f"sqlite:///{DB_PATH.as_posix()}", connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def hash_pin(pin: str, salt_hex: str | None = None) -> str:
    salt = bytes.fromhex(salt_hex) if salt_hex else os.urandom(16)
    dk = hashlib.pbkdf2_hmac("sha256", pin.encode("utf-8"), salt, 120_000)
    return f"{salt.hex()}:{dk.hex()}"


def verify_pin(pin: str, stored_hash: str) -> bool:
    if not pin or ":" not in stored_hash:
        return False
    salt_hex, expected_hex = stored_hash.split(":", 1)
    candidate = hash_pin(pin, salt_hex).split(":", 1)[1]
    return hmac.compare_digest(candidate, expected_hex)


class PatientProfile(Base):
    __tablename__ = "patient_profiles"

    id = Column(Integer, primary_key=True, index=True)
    patient_name = Column(String(120), nullable=False, default="Sri Narayana Rao")
    caregiver_name = Column(String(120), nullable=False, default="Anitha (Daughter)")
    emergency_phone = Column(String(32), nullable=False, default="+91-98480-11223")
    home_address = Column(String(255), nullable=False, default="House 4-2-18, Mankammathota, Karimnagar, Telangana")
    home_lat = Column(Float, nullable=False, default=18.4386)
    home_lng = Column(Float, nullable=False, default=79.1288)
    safe_radius_m = Column(Float, nullable=False, default=500.0)
    recommended_difficulty = Column(String(16), nullable=False, default="easy")
    caregiver_pin_hash = Column(String(128), nullable=False)
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)

    def to_public_dict(self) -> dict:
        return {
            "id": self.id,
            "patient_name": self.patient_name,
            "caregiver_name": self.caregiver_name,
            "emergency_phone": self.emergency_phone,
            "home_address": self.home_address,
            "home_lat": self.home_lat,
            "home_lng": self.home_lng,
            "safe_radius_m": self.safe_radius_m,
            "recommended_difficulty": self.recommended_difficulty,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class GameSession(Base):
    __tablename__ = "game_sessions"

    id = Column(Integer, primary_key=True, index=True)
    game_type = Column(String(32), nullable=False)
    difficulty = Column(String(16), nullable=False)
    score_pct = Column(Float, nullable=False)
    errors = Column(Integer, nullable=False, default=0)
    reaction_time_sec = Column(Float, nullable=False)
    items_total = Column(Integer, nullable=False, default=6)
    cognitive_score = Column(Float, nullable=False)
    next_difficulty = Column(String(16), nullable=False)
    dip_detected = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "game_type": self.game_type,
            "difficulty": self.difficulty,
            "score_pct": self.score_pct,
            "errors": self.errors,
            "reaction_time_sec": self.reaction_time_sec,
            "items_total": self.items_total,
            "cognitive_score": self.cognitive_score,
            "next_difficulty": self.next_difficulty,
            "dip_detected": self.dip_detected,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class Reminder(Base):
    __tablename__ = "reminders"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(160), nullable=False)
    category = Column(String(32), nullable=False, default="medicine")
    time_label = Column(String(32), nullable=False, default="08:00 AM")
    notes = Column(String(255), nullable=False, default="")
    completed_date = Column(String(16), nullable=True)

    def to_dict(self) -> dict:
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        return {
            "id": self.id,
            "title": self.title,
            "category": self.category,
            "time_label": self.time_label,
            "notes": self.notes,
            "completed_today": self.completed_date == today,
        }


class MemoryQuestion(Base):
    __tablename__ = "memory_questions"

    id = Column(Integer, primary_key=True, index=True)
    question = Column(String(255), nullable=False)
    options_json = Column(Text, nullable=False)
    correct_index = Column(Integer, nullable=False)
    hint = Column(String(200), nullable=False, default="")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "question": self.question,
            "options": json.loads(self.options_json),
            "correct_index": self.correct_index,
            "hint": self.hint,
        }


class SafetyAlert(Base):
    __tablename__ = "safety_alerts"

    id = Column(Integer, primary_key=True, index=True)
    alert_type = Column(String(32), nullable=False)
    severity = Column(String(16), nullable=False, default="HIGH")
    message = Column(String(300), nullable=False)
    lat = Column(Float, nullable=True)
    lng = Column(Float, nullable=True)
    distance_m = Column(Float, nullable=True)
    resolved = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "alert_type": self.alert_type,
            "severity": self.severity,
            "message": self.message,
            "lat": self.lat,
            "lng": self.lng,
            "distance_m": self.distance_m,
            "resolved": self.resolved,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


def init_db() -> None:
    Base.metadata.create_all(bind=engine)
