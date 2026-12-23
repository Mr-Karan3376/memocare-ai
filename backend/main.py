"""Production-hardened FastAPI backend for MemoCare AI v2.0 (Dementia Cognitive Gaming & Memory Aid)."""
import json
import time
from collections import defaultdict, deque
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field

from ai_engine.adaptive_engine import AdaptiveCognitiveEngine, parse_finite_float
from ai_engine.geo_safety import build_google_maps_route_url, evaluate_geofence, validate_coordinates
from backend.database import (
    GameSession,
    MemoryQuestion,
    PatientProfile,
    Reminder,
    SafetyAlert,
    SessionLocal,
    hash_pin,
    init_db,
    verify_pin,
)

ROOT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_CAREGIVER_PIN = "2026"
PIN_MAX_FAILS = 5
PIN_WINDOW_SEC = 60
_pin_fails: dict[str, deque[float]] = defaultdict(deque)

init_db()
adaptive_engine = AdaptiveCognitiveEngine()

app = FastAPI(title="MemoCare AI v2.0 — Cognitive Gaming & Memory Assistance")
app.mount("/static", StaticFiles(directory=str(ROOT_DIR / "frontend" / "static")), name="static")
templates = Jinja2Templates(directory=str(ROOT_DIR / "frontend" / "templates"))


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    # Map-safe Referrer-Policy so OSM & Esri tile servers never return 403 Blocked
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


def _check_pin_rate_limit(client_ip: str) -> None:
    now = time.monotonic()
    bucket = _pin_fails[client_ip]
    while bucket and (now - bucket[0]) > PIN_WINDOW_SEC:
        bucket.popleft()
    if len(bucket) >= PIN_MAX_FAILS:
        raise HTTPException(
            status_code=429,
            detail=f"Too many wrong Caregiver PIN attempts. Please wait {PIN_WINDOW_SEC} seconds.",
        )


def _require_caregiver_pin(db, pin: str | None, client_ip: str) -> PatientProfile:
    _check_pin_rate_limit(client_ip)
    profile = db.query(PatientProfile).first()
    if not profile:
        raise HTTPException(status_code=500, detail="Patient profile not initialized.")
    if not pin or not verify_pin(pin.strip(), profile.caregiver_pin_hash):
        _pin_fails[client_ip].append(time.monotonic())
        db.add(
            SafetyAlert(
                alert_type="PIN_DENIED",
                severity="LOW",
                message="Invalid Caregiver PIN attempt blocked.",
            )
        )
        db.commit()
        raise HTTPException(status_code=401, detail="Invalid Caregiver PIN.")
    _pin_fails.pop(client_ip, None)
    return profile


def _bootstrap_seed_data() -> None:
    db = SessionLocal()
    try:
        if db.query(PatientProfile).count() == 0:
            db.add(PatientProfile(caregiver_pin_hash=hash_pin(DEFAULT_CAREGIVER_PIN)))
            db.commit()

        if db.query(Reminder).count() == 0:
            seed_reminders = [
                Reminder(title="Morning Blood Pressure & Memory Tablet", category="medicine", time_label="08:00 AM", notes="Take 1 tablet after breakfast with warm water."),
                Reminder(title="Drink a Full Glass of Water", category="hydration", time_label="11:00 AM", notes="Stay hydrated to support alertness and comfort."),
                Reminder(title="Afternoon Walk Near Garden", category="exercise", time_label="04:30 PM", notes="15-minute gentle walk inside the safe zone."),
                Reminder(title="Evening Dinner & Night Tablet", category="medicine", time_label="08:30 PM", notes="Take evening tablet before resting."),
            ]
            db.add_all(seed_reminders)
            db.commit()

        if db.query(MemoryQuestion).count() == 0:
            seed_questions = [
                MemoryQuestion(
                    question="Who is your primary family caregiver listed in MemoCare?",
                    options_json=json.dumps(["Anitha (Daughter)", "Postal Officer", "Bus Conductor", "Neighbor Ravi"]),
                    correct_index=0,
                    hint="She checks in on you every evening and manages your reminders.",
                ),
                MemoryQuestion(
                    question="Which city is your Home located in?",
                    options_json=json.dumps(["Karimnagar", "Jaipur", "Shimla", "Kochi"]),
                    correct_index=0,
                    hint="It is in Telangana, near Mankammathota.",
                ),
                MemoryQuestion(
                    question="What should you do if you feel unsure about the way back home during a walk?",
                    options_json=json.dumps(["Tap 'Navigate Me Home' or SOS", "Keep walking further away", "Turn off the phone", "Ignore the map"]),
                    correct_index=0,
                    hint="The blue map button opens step-by-step directions home.",
                ),
                MemoryQuestion(
                    question="When should you take your morning tablet?",
                    options_json=json.dumps(["08:00 AM after breakfast", "Midnight", "Only on Sundays", "Never"]),
                    correct_index=0,
                    hint="Check the first card in Daily Reminders.",
                ),
                MemoryQuestion(
                    question="Which fruit is yellow and commonly eaten at breakfast?",
                    options_json=json.dumps(["Banana", "Blueberry", "Brinjal", "Spinach"]),
                    correct_index=0,
                    hint="You peel it before eating.",
                ),
                MemoryQuestion(
                    question="Before leaving the house, what two items are best to carry?",
                    options_json=json.dumps(["Phone & ID/Contact Card", "Frying Pan", "Pillow", "Wall Clock"]),
                    correct_index=0,
                    hint="These help family reach you quickly.",
                ),
            ]
            db.add_all(seed_questions)
            db.commit()

        if db.query(GameSession).count() == 0:
            seed_sessions = [
                GameSession(game_type="card_match", difficulty="easy", score_pct=83.3, errors=1, reaction_time_sec=5.4, items_total=6, cognitive_score=74.3, next_difficulty="easy", dip_detected=False),
                GameSession(game_type="sequence_recall", difficulty="easy", score_pct=90.0, errors=0, reaction_time_sec=4.6, items_total=4, cognitive_score=80.7, next_difficulty="medium", dip_detected=False),
                GameSession(game_type="daily_memory", difficulty="medium", score_pct=80.0, errors=1, reaction_time_sec=6.1, items_total=5, cognitive_score=74.6, next_difficulty="medium", dip_detected=False),
            ]
            db.add_all(seed_sessions)
            db.commit()
    finally:
        db.close()


_bootstrap_seed_data()


class PinVerifyRequest(BaseModel):
    pin: str = Field(..., min_length=4, max_length=12)


class GameSubmitRequest(BaseModel):
    game_type: str
    difficulty: str
    score_pct: Any
    errors: Any = 0
    reaction_time_sec: Any
    items_total: Any = 6


class LocationCheckRequest(BaseModel):
    lat: Any
    lng: Any


class SOSRequest(BaseModel):
    lat: Any = None
    lng: Any = None
    note: str = "Patient pressed the Emergency SOS Help button."


class ReminderCreateRequest(BaseModel):
    title: str = Field(..., min_length=2, max_length=160)
    category: str = "medicine"
    time_label: str = Field(..., min_length=2, max_length=32)
    notes: str = Field(default="", max_length=255)


class ProfileUpdateRequest(BaseModel):
    patient_name: str = Field(..., min_length=2, max_length=120)
    caregiver_name: str = Field(..., min_length=2, max_length=120)
    emergency_phone: str = Field(..., min_length=5, max_length=32)
    home_address: str = Field(..., min_length=4, max_length=255)
    home_lat: Any
    home_lng: Any
    safe_radius_m: Any


class QuestionCreateRequest(BaseModel):
    question: str = Field(..., min_length=5, max_length=255)
    options: list[str] = Field(..., min_length=2, max_length=4)
    correct_index: int = Field(..., ge=0, le=3)
    hint: str = Field(default="", max_length=200)


@app.get("/", response_class=HTMLResponse)
def index(request: Request):
    return templates.TemplateResponse(request, "index.html")


@app.get("/api/health")
def api_health():
    db = SessionLocal()
    try:
        return {
            "status": "ok",
            "sessions_count": db.query(GameSession).count(),
            "reminders_count": db.query(Reminder).count(),
            "open_alerts": db.query(SafetyAlert).filter(SafetyAlert.resolved.is_(False)).count(),
            "model_metrics": adaptive_engine.metrics,
        }
    finally:
        db.close()


@app.get("/api/profile")
def get_profile():
    db = SessionLocal()
    try:
        prof = db.query(PatientProfile).first()
        if not prof:
            raise HTTPException(status_code=404, detail="Profile not found.")
        data = prof.to_public_dict()
        data["google_maps_home_url"] = build_google_maps_route_url(prof.home_lat, prof.home_lng)
        return data
    finally:
        db.close()


@app.post("/api/caregiver/verify-pin")
def api_verify_pin(body: PinVerifyRequest, request: Request):
    client_ip = request.client.host if request.client else "local"
    db = SessionLocal()
    try:
        _require_caregiver_pin(db, body.pin, client_ip)
        return {"authorized": True}
    finally:
        db.close()


@app.put("/api/profile")
def update_profile(
    body: ProfileUpdateRequest,
    request: Request,
    x_caregiver_pin: str | None = Header(default=None, alias="X-Caregiver-Pin"),
):
    client_ip = request.client.host if request.client else "local"
    db = SessionLocal()
    try:
        prof = _require_caregiver_pin(db, x_caregiver_pin, client_ip)
        try:
            h_lat, h_lng = validate_coordinates(body.home_lat, body.home_lng)
            radius = parse_finite_float(body.safe_radius_m, "safe_radius_m", 50.0, 25_000.0)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

        prof.patient_name = body.patient_name.strip()
        prof.caregiver_name = body.caregiver_name.strip()
        prof.emergency_phone = body.emergency_phone.strip()
        prof.home_address = body.home_address.strip()
        prof.home_lat = h_lat
        prof.home_lng = h_lng
        prof.safe_radius_m = radius
        prof.updated_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(prof)
        return {"status": "updated", "profile": prof.to_public_dict()}
    finally:
        db.close()


@app.get("/api/games/daily-questions")
def list_daily_questions():
    db = SessionLocal()
    try:
        rows = db.query(MemoryQuestion).order_by(MemoryQuestion.id.asc()).all()
        return {"count": len(rows), "questions": [r.to_dict() for r in rows]}
    finally:
        db.close()


@app.post("/api/games/daily-questions")
def add_daily_question(
    body: QuestionCreateRequest,
    request: Request,
    x_caregiver_pin: str | None = Header(default=None, alias="X-Caregiver-Pin"),
):
    client_ip = request.client.host if request.client else "local"
    clean_opts = [o.strip()[:120] for o in body.options if o.strip()]
    if len(clean_opts) < 2 or body.correct_index >= len(clean_opts):
        raise HTTPException(status_code=400, detail="Provide 2-4 non-empty options and a valid correct_index.")

    db = SessionLocal()
    try:
        _require_caregiver_pin(db, x_caregiver_pin, client_ip)
        q = MemoryQuestion(
            question=body.question.strip(),
            options_json=json.dumps(clean_opts),
            correct_index=body.correct_index,
            hint=body.hint.strip(),
        )
        db.add(q)
        db.commit()
        db.refresh(q)
        return {"status": "created", "question": q.to_dict()}
    finally:
        db.close()


@app.post("/api/games/submit")
def submit_game_session(body: GameSubmitRequest):
    db = SessionLocal()
    try:
        recent = db.query(GameSession).order_by(GameSession.id.desc()).limit(5).all()
        recent_scores = [s.cognitive_score for s in recent]

        try:
            ev = adaptive_engine.evaluate_session(
                game_type=body.game_type,
                difficulty=body.difficulty,
                score_pct=body.score_pct,
                errors=body.errors,
                reaction_time_sec=body.reaction_time_sec,
                items_total=body.items_total,
                recent_scores=recent_scores,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

        sess = GameSession(
            game_type=ev["game_type"],
            difficulty=ev["difficulty"],
            score_pct=round(float(body.score_pct), 1),
            errors=int(round(float(body.errors))),
            reaction_time_sec=round(float(body.reaction_time_sec), 2),
            items_total=int(round(float(body.items_total))),
            cognitive_score=ev["cognitive_score"],
            next_difficulty=ev["next_difficulty"],
            dip_detected=ev["dip_detected"],
        )
        db.add(sess)

        prof = db.query(PatientProfile).first()
        if prof:
            prof.recommended_difficulty = ev["next_difficulty"]

        if ev["dip_detected"]:
            db.add(
                SafetyAlert(
                    alert_type="COGNITIVE_DIP",
                    severity="MEDIUM",
                    message=f"{ev['game_type'].replace('_', ' ').title()}: {ev['dip_reason']}",
                )
            )

        db.commit()
        db.refresh(sess)
        return {"session": sess.to_dict(), "evaluation": ev}
    finally:
        db.close()


@app.get("/api/reminders")
def list_reminders():
    db = SessionLocal()
    try:
        rows = db.query(Reminder).order_by(Reminder.id.asc()).all()
        return {"count": len(rows), "reminders": [r.to_dict() for r in rows]}
    finally:
        db.close()


@app.post("/api/reminders")
def create_reminder(
    body: ReminderCreateRequest,
    request: Request,
    x_caregiver_pin: str | None = Header(default=None, alias="X-Caregiver-Pin"),
):
    client_ip = request.client.host if request.client else "local"
    cat = body.category.strip().lower()
    if cat not in {"medicine", "hydration", "meal", "exercise", "appointment"}:
        cat = "medicine"

    db = SessionLocal()
    try:
        _require_caregiver_pin(db, x_caregiver_pin, client_ip)
        rem = Reminder(
            title=body.title.strip(),
            category=cat,
            time_label=body.time_label.strip(),
            notes=body.notes.strip(),
        )
        db.add(rem)
        db.commit()
        db.refresh(rem)
        return {"status": "created", "reminder": rem.to_dict()}
    finally:
        db.close()


@app.post("/api/reminders/{rem_id}/toggle")
def toggle_reminder(rem_id: int):
    db = SessionLocal()
    try:
        rem = db.get(Reminder, rem_id)
        if not rem:
            raise HTTPException(status_code=404, detail="Reminder not found.")
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        rem.completed_date = None if rem.completed_date == today else today
        db.commit()
        db.refresh(rem)
        return {"reminder": rem.to_dict()}
    finally:
        db.close()


@app.delete("/api/reminders/{rem_id}")
def delete_reminder(
    rem_id: int,
    request: Request,
    x_caregiver_pin: str | None = Header(default=None, alias="X-Caregiver-Pin"),
):
    client_ip = request.client.host if request.client else "local"
    db = SessionLocal()
    try:
        _require_caregiver_pin(db, x_caregiver_pin, client_ip)
        rem = db.get(Reminder, rem_id)
        if not rem:
            raise HTTPException(status_code=404, detail="Reminder not found.")
        db.delete(rem)
        db.commit()
        return {"status": "deleted", "id": rem_id}
    finally:
        db.close()


@app.post("/api/location/check")
def check_location(body: LocationCheckRequest):
    db = SessionLocal()
    try:
        prof = db.query(PatientProfile).first()
        if not prof:
            raise HTTPException(status_code=404, detail="Profile not initialized.")
        try:
            geo = evaluate_geofence(prof.home_lat, prof.home_lng, prof.safe_radius_m, body.lat, body.lng)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

        if geo["breached"]:
            db.add(
                SafetyAlert(
                    alert_type="GEOFENCE_BREACH",
                    severity="HIGH",
                    message=geo["message"],
                    lat=geo["current_lat"],
                    lng=geo["current_lng"],
                    distance_m=geo["distance_m"],
                )
            )
            db.commit()
        return geo
    finally:
        db.close()


@app.post("/api/sos")
def trigger_sos(body: SOSRequest):
    db = SessionLocal()
    try:
        prof = db.query(PatientProfile).first()
        if not prof:
            raise HTTPException(status_code=404, detail="Profile not initialized.")
        lat_val, lng_val = None, None
        if body.lat is not None and body.lng is not None:
            try:
                lat_val, lng_val = validate_coordinates(body.lat, body.lng)
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc))

        alert = SafetyAlert(
            alert_type="SOS_EMERGENCY",
            severity="HIGH",
            message=body.note.strip()[:280] or "Emergency SOS triggered by patient.",
            lat=lat_val,
            lng=lng_val,
        )
        db.add(alert)
        db.commit()
        db.refresh(alert)

        return {
            "status": "sos_logged",
            "alert": alert.to_dict(),
            "caregiver_name": prof.caregiver_name,
            "emergency_phone": prof.emergency_phone,
            "home_address": prof.home_address,
            "google_maps_route_url": build_google_maps_route_url(prof.home_lat, prof.home_lng, lat_val, lng_val),
        }
    finally:
        db.close()


@app.get("/api/dashboard")
def caregiver_dashboard():
    db = SessionLocal()
    try:
        prof = db.query(PatientProfile).first()
        sessions = db.query(GameSession).order_by(GameSession.id.asc()).limit(30).all()
        reminders = db.query(Reminder).all()
        alerts = db.query(SafetyAlert).order_by(SafetyAlert.id.desc()).limit(20).all()

        rem_dicts = [r.to_dict() for r in reminders]
        completed_rem = sum(1 for r in rem_dicts if r["completed_today"])
        avg_cog = round(sum(s.cognitive_score for s in sessions) / len(sessions), 1) if sessions else 0.0

        by_game: dict[str, list[float]] = defaultdict(list)
        for s in sessions:
            by_game[s.game_type].append(s.score_pct)
        game_breakdown = {k: round(sum(v) / len(v), 1) for k, v in by_game.items()}

        return {
            "profile": prof.to_public_dict() if prof else None,
            "model_metrics": adaptive_engine.metrics,
            "kpis": {
                "avg_cognitive_score": avg_cog,
                "sessions_completed": len(sessions),
                "open_alerts": sum(1 for a in alerts if not a.resolved),
                "reminders_completed": completed_rem,
                "reminders_total": len(rem_dicts),
                "recommended_difficulty": prof.recommended_difficulty if prof else "easy",
            },
            "game_breakdown": game_breakdown,
            "sessions": [s.to_dict() for s in sessions],
            "alerts": [a.to_dict() for a in alerts],
        }
    finally:
        db.close()


@app.post("/api/alerts/{alert_id}/resolve")
def resolve_alert(
    alert_id: int,
    request: Request,
    x_caregiver_pin: str | None = Header(default=None, alias="X-Caregiver-Pin"),
):
    client_ip = request.client.host if request.client else "local"
    db = SessionLocal()
    try:
        _require_caregiver_pin(db, x_caregiver_pin, client_ip)
        alert = db.get(SafetyAlert, alert_id)
        if not alert:
            raise HTTPException(status_code=404, detail="Alert not found.")
        alert.resolved = True
        db.commit()
        return {"status": "resolved", "id": alert_id}
    finally:
        db.close()


@app.post("/api/demo/reset")
def reset_demo(
    request: Request,
    x_caregiver_pin: str | None = Header(default=None, alias="X-Caregiver-Pin"),
):
    client_ip = request.client.host if request.client else "local"
    db = SessionLocal()
    try:
        _require_caregiver_pin(db, x_caregiver_pin, client_ip)
        db.query(SafetyAlert).delete()
        db.query(GameSession).delete()
        db.commit()
        _bootstrap_seed_data()
        return {"status": "reset_complete"}
    finally:
        db.close()
