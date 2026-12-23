const { useState, useEffect, useRef } = React;

function speakText(text, enabled) {
  if (!enabled || !("speechSynthesis" in window)) return;
  try {
    window.speechSynthesis.cancel();
    const u = new SpeechSynthesisUtterance(text);
    u.rate = 0.92;
    window.speechSynthesis.speak(u);
  } catch (_) {}
}

async function apiJson(url, opts = {}) {
  const res = await fetch(url, opts);
  const txt = await res.text();
  let data = {};
  try { data = JSON.parse(txt); } catch (_) { data = { detail: txt }; }
  if (!res.ok) throw new Error(data.detail || data.error || `Request failed (${res.status})`);
  return data;
}

/* ==================== GAME 1: MEMORY CARD MATCH ==================== */
const CARD_EMOJIS = ["🌻", "🍎", "🏠", "☕", "🐦", "📚", "🎵", "🌳"];

function MemoryCardGame({ difficulty, voiceOn, onComplete }) {
  const pairCount = difficulty === "hard" ? 6 : difficulty === "medium" ? 4 : 3;
  const [cards, setCards] = useState([]);
  const [flipped, setFlipped] = useState([]);
  const [matchedIds, setMatchedIds] = useState([]);
  const [errors, setErrors] = useState(0);
  const [startTime, setStartTime] = useState(null);
  const [busy, setBusy] = useState(false);

  const setupBoard = () => {
    const chosen = CARD_EMOJIS.slice(0, pairCount);
    const deck = [...chosen, ...chosen]
      .sort(() => Math.random() - 0.5)
      .map((emoji, idx) => ({ id: idx, emoji }));
    setCards(deck);
    setFlipped([]);
    setMatchedIds([]);
    setErrors(0);
    setStartTime(Date.now());
    setBusy(false);
    speakText(`Memory card match started on ${difficulty} difficulty. Find ${pairCount} matching pairs.`, voiceOn);
  };

  useEffect(() => { setupBoard(); }, [difficulty]);

  const handleFlip = (card) => {
    if (busy || flipped.includes(card.id) || matchedIds.includes(card.id)) return;
    const nextFlipped = [...flipped, card.id];
    setFlipped(nextFlipped);

    if (nextFlipped.length === 2) {
      setBusy(true);
      const [c1, c2] = nextFlipped.map((id) => cards.find((c) => c.id === id));
      if (c1.emoji === c2.emoji) {
        const nextMatched = [...matchedIds, c1.id, c2.id];
        setMatchedIds(nextMatched);
        setFlipped([]);
        setBusy(false);
        if (nextMatched.length === cards.length) {
          const totalSec = Math.max(1, (Date.now() - startTime) / 1000);
          const avgRt = +(totalSec / pairCount).toFixed(2);
          const acc = Math.max(20, Math.round((pairCount / (pairCount + errors)) * 100));
          onComplete({ game_type: "card_match", difficulty, score_pct: acc, errors, reaction_time_sec: avgRt, items_total: pairCount });
        }
      } else {
        setErrors((e) => e + 1);
        setTimeout(() => { setFlipped([]); setBusy(false); }, 750);
      }
    }
  };

  return (
    <div>
      <div className="card-head">
        <div><strong>Memory Card Match</strong> — Find all {pairCount} pairs</div>
        <div className="btn-row">
          <span className="badge badge-easy">Matched: {matchedIds.length / 2}/{pairCount}</span>
          <span className="badge badge-medium">Mistakes: {errors}</span>
          <button className="btn btn-secondary btn-sm" onClick={setupBoard}>Restart</button>
        </div>
      </div>
      <div className="game-grid">
        {cards.map((c) => {
          const isOpen = flipped.includes(c.id) || matchedIds.includes(c.id);
          const isDone = matchedIds.includes(c.id);
          return (
            <button
              key={c.id}
              className={`mem-card ${isOpen ? "revealed" : ""} ${isDone ? "matched" : ""}`}
              onClick={() => handleFlip(c)}
              aria-label={isOpen ? c.emoji : "Hidden card"}
            >
              {isOpen ? c.emoji : "?"}
            </button>
          );
        })}
      </div>
    </div>
  );
}

/* ==================== GAME 2: SEQUENCE RECALL ==================== */
const SEQ_TILES = [
  { id: 0, label: "1 • Sun", bg: "#d97706" },
  { id: 1, label: "2 • Sky", bg: "#2563eb" },
  { id: 2, label: "3 • Leaf", bg: "#15803d" },
  { id: 3, label: "4 • Rose", bg: "#be123c" },
];

function SequenceRecallGame({ difficulty, voiceOn, onComplete }) {
  const seqLen = difficulty === "hard" ? 5 : difficulty === "medium" ? 4 : 3;
  const [sequence, setSequence] = useState([]);
  const [litId, setLitId] = useState(null);
  const [showing, setShowing] = useState(false);
  const [userIdx, setUserIdx] = useState(0);
  const [errors, setErrors] = useState(0);
  const [startTs, setStartTs] = useState(null);
  const [statusMsg, setStatusMsg] = useState("Press 'Start Pattern' and watch the colored buttons light up.");

  const startRound = () => {
    const seq = Array.from({ length: seqLen }, () => Math.floor(Math.random() * 4));
    setSequence(seq);
    setUserIdx(0);
    setErrors(0);
    setShowing(true);
    setStatusMsg("Watch the highlighted pattern carefully...");
    speakText(`Watch the ${seqLen} step pattern carefully.`, voiceOn);

    seq.forEach((tileId, step) => {
      setTimeout(() => setLitId(tileId), step * 950 + 250);
      setTimeout(() => setLitId(null), step * 950 + 780);
    });
    setTimeout(() => {
      setShowing(false);
      setStartTs(Date.now());
      setStatusMsg(`Now tap the ${seqLen} buttons in the same order!`);
      speakText("Now tap the buttons in the same order.", voiceOn);
    }, seqLen * 950 + 350);
  };

  const handleTap = (tileId) => {
    if (showing || sequence.length === 0) return;
    if (tileId === sequence[userIdx]) {
      const nextIdx = userIdx + 1;
      setUserIdx(nextIdx);
      if (nextIdx === sequence.length) {
        const totalSec = Math.max(1, (Date.now() - startTs) / 1000);
        const acc = Math.max(20, Math.round((seqLen / (seqLen + errors)) * 100));
        setSequence([]);
        setStatusMsg("Well done! Pattern completed.");
        onComplete({ game_type: "sequence_recall", difficulty, score_pct: acc, errors, reaction_time_sec: +(totalSec / seqLen).toFixed(2), items_total: seqLen });
      }
    } else {
      setErrors((e) => e + 1);
      setStatusMsg("Not quite that button — try again calmly!");
      speakText("Try another button.", voiceOn);
    }
  };

  return (
    <div>
      <div className="card-head">
        <div><strong>Pattern & Sequence Recall</strong> ({seqLen} steps)</div>
        <button className="btn btn-primary btn-sm" onClick={startRound} disabled={showing}>
          {showing ? "Watching..." : "▶ Start Pattern"}
        </button>
      </div>
      <div className="banner banner-info">{statusMsg} {sequence.length > 0 && !showing ? `(Step ${userIdx + 1} of ${seqLen})` : ""}</div>
      <div className="seq-pad">
        {SEQ_TILES.map((t) => (
          <button
            key={t.id}
            className={`seq-tile ${litId === t.id ? "lit" : ""}`}
            style={{ background: t.bg }}
            onClick={() => handleTap(t.id)}
            disabled={showing || sequence.length === 0}
          >
            {t.label}
          </button>
        ))}
      </div>
    </div>
  );
}

/* ==================== GAME 3: DAILY & FAMILY MEMORY QUIZ ==================== */
function DailyMemoryQuiz({ difficulty, questions, voiceOn, onComplete }) {
  const count = Math.min(questions.length, difficulty === "hard" ? 5 : difficulty === "medium" ? 4 : 3);
  const [idx, setIdx] = useState(0);
  const [correct, setCorrect] = useState(0);
  const [errors, setErrors] = useState(0);
  const [showHint, setShowHint] = useState(false);
  const [startTs, setStartTs] = useState(Date.now());
  const [done, setDone] = useState(false);

  useEffect(() => {
    setIdx(0); setCorrect(0); setErrors(0); setShowHint(false); setDone(false); setStartTs(Date.now());
  }, [difficulty, questions.length]);

  if (!questions.length) return <p>No memory questions available yet.</p>;
  const current = questions[idx];

  const choose = (optIdx) => {
    const isRight = optIdx === current.correct_index;
    const nextCorrect = isRight ? correct + 1 : correct;
    const nextErrors = isRight ? errors : errors + 1;
    setCorrect(nextCorrect);
    setErrors(nextErrors);
    setShowHint(false);

    if (idx + 1 >= count) {
      setDone(true);
      const avgRt = +Math.max(1, (Date.now() - startTs) / 1000 / count).toFixed(2);
      const acc = Math.round((nextCorrect / count) * 100);
      onComplete({ game_type: "daily_memory", difficulty, score_pct: acc, errors: nextErrors, reaction_time_sec: avgRt, items_total: count });
    } else {
      setIdx(idx + 1);
    }
  };

  if (done) {
    return (
      <div style={{ textAlign: "center", padding: "20px" }}>
        <h3>Quiz Complete! Score: {correct} / {count}</h3>
        <button className="btn btn-primary" style={{ marginTop: 12 }} onClick={() => { setIdx(0); setCorrect(0); setErrors(0); setDone(false); setStartTs(Date.now()); }}>
          Play Quiz Again
        </button>
      </div>
    );
  }

  return (
    <div>
      <div className="card-head">
        <strong>Question {idx + 1} of {count}</strong>
        <div className="btn-row">
          <button className="btn btn-secondary btn-sm" onClick={() => speakText(current.question, true)}>🔊 Read Aloud</button>
          {current.hint && <button className="btn btn-secondary btn-sm" onClick={() => setShowHint(!showHint)}>💡 Hint</button>}
        </div>
      </div>
      <h3 style={{ marginBottom: 14 }}>{current.question}</h3>
      {showHint && <div className="banner banner-warn">💡 Hint: {current.hint}</div>}
      {current.options.map((opt, oi) => (
        <button key={oi} className="quiz-option" onClick={() => choose(oi)}>
          {String.fromCharCode(65 + oi)}. {opt}
        </button>
      ))}
    </div>
  );
}

/* ==================== RESILIENT SAFE-ZONE MAP + OFFLINE RADAR ==================== */
const TILE_LAYERS = {
  osm: { url: "https://tile.openstreetmap.org/{z}/{x}/{y}.png", attr: "&copy; OpenStreetMap contributors", label: "OSM Street Tiles" },
  satellite: { url: "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}", attr: "Tiles &copy; Esri World Imagery", label: "Esri Satellite" },
};

function drawSafeRadar(canvas, profile, geoResult) {
  if (!canvas || !profile) return;
  const rect = canvas.parentElement.getBoundingClientRect();
  const w = Math.max(320, Math.floor(rect.width));
  const h = Math.max(320, Math.floor(rect.height));
  canvas.width = w;
  canvas.height = h;
  const ctx = canvas.getContext("2d");

  ctx.fillStyle = "#0b132b";
  ctx.fillRect(0, 0, w, h);

  const cx = w / 2;
  const cy = h / 2 - 12;
  const radiusM = Math.max(50, profile.safe_radius_m || 500);
  const maxDistM = Math.max(radiusM * 1.8, (geoResult?.distance_m || 0) * 1.25);
  const maxPx = Math.min(w, h) * 0.39;
  const scale = maxPx / maxDistM;

  // Crosshair & Compass
  ctx.strokeStyle = "rgba(148, 163, 184, 0.22)";
  ctx.lineWidth = 1;
  ctx.beginPath(); ctx.moveTo(cx, 18); ctx.lineTo(cx, h - 42); ctx.moveTo(20, cy); ctx.lineTo(w - 20, cy); ctx.stroke();
  ctx.fillStyle = "#94a3b8";
  ctx.font = "bold 12px Segoe UI, sans-serif";
  ctx.fillText("N", cx - 4, 16);
  ctx.fillText("E", w - 22, cy + 4);
  ctx.fillText("W", 10, cy + 4);

  // Outer warning ring (1.5x radius)
  const outerPx = radiusM * 1.5 * scale;
  if (outerPx < maxPx * 1.25) {
    ctx.beginPath();
    ctx.arc(cx, cy, outerPx, 0, Math.PI * 2);
    ctx.setLineDash([5, 5]);
    ctx.strokeStyle = "rgba(245, 158, 11, 0.4)";
    ctx.stroke();
    ctx.setLineDash([]);
  }

  // Green Safe-Zone Geofence Circle
  const safePx = radiusM * scale;
  ctx.beginPath();
  ctx.arc(cx, cy, safePx, 0, Math.PI * 2);
  ctx.fillStyle = "rgba(34, 197, 94, 0.16)";
  ctx.fill();
  ctx.strokeStyle = "#22c55e";
  ctx.lineWidth = 2.2;
  ctx.stroke();

  // Home Pin at Center
  ctx.beginPath();
  ctx.arc(cx, cy, 8, 0, Math.PI * 2);
  ctx.fillStyle = "#22c55e";
  ctx.fill();
  ctx.fillStyle = "#ffffff";
  ctx.font = "bold 12px Segoe UI, sans-serif";
  ctx.fillText(`🏠 Home (${radiusM}m safe zone)`, cx + 12, cy - 8);

  // Patient Location Pin & Return Vector
  if (geoResult) {
    const dLatM = (geoResult.current_lat - profile.home_lat) * 111320;
    const dLngM = (geoResult.current_lng - profile.home_lng) * 111320 * Math.cos((profile.home_lat * Math.PI) / 180);
    const px = cx + dLngM * scale;
    const py = cy - dLatM * scale;

    ctx.beginPath();
    ctx.moveTo(cx, cy);
    ctx.lineTo(px, py);
    ctx.setLineDash([6, 4]);
    ctx.strokeStyle = geoResult.breached ? "#ef4444" : "#38bdf8";
    ctx.lineWidth = 2;
    ctx.stroke();
    ctx.setLineDash([]);

    ctx.beginPath();
    ctx.arc(px, py, 9, 0, Math.PI * 2);
    ctx.fillStyle = geoResult.breached ? "#ef4444" : "#3b82f6";
    ctx.fill();
    ctx.strokeStyle = "#ffffff";
    ctx.lineWidth = 2;
    ctx.stroke();

    ctx.fillStyle = geoResult.breached ? "#fca5a5" : "#93c5fd";
    ctx.fillText(`📍 Patient (${Math.round(geoResult.distance_m)}m)`, px + 12, py + 4);
  }
}

function SafeZoneMap({ profile, onLocationChecked }) {
  const mapElRef = useRef(null);
  const mapRef = useRef(null);
  const tileRef = useRef(null);
  const patientMarkerRef = useRef(null);
  const radarCanvasRef = useRef(null);
  const tileErrsRef = useRef(0);

  const [layerMode, setLayerMode] = useState("osm");
  const [mapBadge, setMapBadge] = useState("Map: OSM Street Tiles");
  const [geoResult, setGeoResult] = useState(null);
  const [geoErr, setGeoErr] = useState("");
  const [checking, setChecking] = useState(false);

  const attachTiles = (mode, mapInstance) => {
    if (!mapInstance || typeof L === "undefined" || mode === "radar") return;
    if (tileRef.current) { mapInstance.removeLayer(tileRef.current); tileRef.current = null; }
    tileErrsRef.current = 0;
    const prov = TILE_LAYERS[mode] || TILE_LAYERS.osm;
    const tl = L.tileLayer(prov.url, { attribution: prov.attr, maxZoom: 19 });
    tl.on("tileerror", () => {
      tileErrsRef.current += 1;
      if (tileErrsRef.current >= 4) {
        if (mode === "osm") {
          setLayerMode("satellite");
        } else {
          setLayerMode("radar");
          setMapBadge("Map: Offline Safe-Zone Radar (Auto-Fallback)");
        }
      }
    });
    tl.addTo(mapInstance);
    tileRef.current = tl;
    setMapBadge(`Map: ${prov.label}`);
    setTimeout(() => mapInstance.invalidateSize(), 250);
  };

  useEffect(() => {
    if (!profile) return;
    if (typeof L === "undefined") {
      setLayerMode("radar");
      setMapBadge("Map: Offline Safe-Zone Radar");
      return;
    }
    if (!mapElRef.current) return;
    if (mapRef.current) { mapRef.current.remove(); mapRef.current = null; }

    const map = L.map(mapElRef.current, { preferCanvas: true }).setView([profile.home_lat, profile.home_lng], 15);
    L.marker([profile.home_lat, profile.home_lng]).addTo(map).bindPopup(`<b>🏠 Home</b><br/>${profile.home_address}`).openPopup();
    L.circle([profile.home_lat, profile.home_lng], {
      radius: profile.safe_radius_m,
      color: "#15803d",
      fillColor: "#86efac",
      fillOpacity: 0.25,
    }).addTo(map);
    mapRef.current = map;

    if (layerMode !== "radar") attachTiles(layerMode, map);

    const onResize = () => {
      if (mapRef.current) mapRef.current.invalidateSize();
      if (layerMode === "radar") drawSafeRadar(radarCanvasRef.current, profile, geoResult);
    };
    window.addEventListener("resize", onResize);
    return () => {
      window.removeEventListener("resize", onResize);
      if (mapRef.current) { mapRef.current.remove(); mapRef.current = null; }
    };
  }, [profile?.home_lat, profile?.home_lng, profile?.safe_radius_m]);

  useEffect(() => {
    if (layerMode === "radar") {
      setMapBadge("Map: Offline Safe-Zone Radar");
      drawSafeRadar(radarCanvasRef.current, profile, geoResult);
    } else if (mapRef.current) {
      attachTiles(layerMode, mapRef.current);
    }
  }, [layerMode]);

  useEffect(() => {
    if (layerMode === "radar") drawSafeRadar(radarCanvasRef.current, profile, geoResult);
  }, [geoResult]);

  const pingLocation = async (lat, lng) => {
    setChecking(true);
    setGeoErr("");
    try {
      const res = await apiJson("/api/location/check", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ lat, lng }),
      });
      setGeoResult(res);
      if (mapRef.current && typeof L !== "undefined") {
        if (patientMarkerRef.current) patientMarkerRef.current.remove();
        patientMarkerRef.current = L.circleMarker([res.current_lat, res.current_lng], {
          radius: 10,
          color: "#ffffff",
          weight: 2,
          fillColor: res.breached ? "#ef4444" : "#2563eb",
          fillOpacity: 0.92,
        }).addTo(mapRef.current).bindPopup(res.breached ? "⚠️ Outside Safe Zone!" : "📍 Current Location").openPopup();
        mapRef.current.panTo([res.current_lat, res.current_lng]);
      }
      if (onLocationChecked) onLocationChecked(res);
    } catch (e) {
      setGeoErr(e.message);
    } finally {
      setChecking(false);
    }
  };

  const useRealGPS = () => {
    setGeoErr("");
    if (!navigator.geolocation) {
      setGeoErr("Browser geolocation unavailable. Use the Demo buttons or tap Google Maps Route-Home below.");
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (pos) => pingLocation(pos.coords.latitude, pos.coords.longitude),
      () => setGeoErr("GPS permission denied or unavailable on this PC. Test Safe-Zone alerts with the Demo Simulation buttons below or open Google Maps directly."),
      { timeout: 8000 }
    );
  };

  if (!profile) return null;
  const routeUrl = geoResult?.google_maps_route_url || profile.google_maps_home_url;

  return (
    <div className="card">
      <div className="card-head">
        <h2 className="card-title">📍 Safe-Zone Geofencing & Google Maps Route Home</h2>
        <div className="btn-row">
          <span className="badge badge-easy">{mapBadge}</span>
          <select value={layerMode} onChange={(e) => setLayerMode(e.target.value)} style={{ width: "auto" }}>
            <option value="osm">Street Map (OSM)</option>
            <option value="satellite">Satellite (Esri Imagery)</option>
            <option value="radar">Offline Safe-Zone Radar (Built-in)</option>
          </select>
        </div>
      </div>
      <p style={{ marginBottom: 12 }}><strong>🏠 Home Address:</strong> {profile.home_address} (Safe Radius: <strong>{profile.safe_radius_m}m</strong>)</p>

      <div className="btn-row" style={{ marginBottom: 14 }}>
        <a href={routeUrl} target="_blank" rel="noopener noreferrer" className="btn btn-primary">
          🗺️ Open Google Maps — Navigate Me Home
        </a>
        <button className="btn btn-accent" onClick={useRealGPS} disabled={checking}>📡 Check My Live GPS</button>
        <button className="btn btn-secondary" onClick={() => pingLocation(profile.home_lat + 0.0012, profile.home_lng + 0.001)} disabled={checking}>
          ✅ Demo: Safe Walk (Inside)
        </button>
        <button className="btn btn-danger" onClick={() => pingLocation(profile.home_lat + 0.009, profile.home_lng + 0.007)} disabled={checking}>
          ⚠️ Demo: Wandering Alert (Outside)
        </button>
      </div>

      {geoErr && <div className="banner banner-warn">{geoErr}</div>}
      {geoResult && (
        <div className={`banner ${geoResult.breached ? "banner-danger" : geoResult.status === "SAFE" ? "banner-ok" : "banner-warn"}`}>
          {geoResult.message}
        </div>
      )}

      <div className="map-shell">
        <div id="safe-map" ref={mapElRef}></div>
        <div className={`radar-wrap ${layerMode === "radar" ? "active" : ""}`}>
          <canvas ref={radarCanvasRef} className="radar-canvas"></canvas>
          <div className="radar-caption">
            {geoResult
              ? `Offline Safe-Zone Radar: ${geoResult.status} — ${geoResult.distance_m}m from Home (Limit: ${geoResult.safe_radius_m}m)`
              : `Offline Safe-Zone Radar active — Click 'Demo: Safe Walk' or 'Demo: Wandering Alert' to plot live geofence distance.`}
          </div>
        </div>
      </div>
    </div>
  );
}

/* ==================== CAREGIVER PORTAL (PIN PROTECTED) ==================== */
function CaregiverPortal({ onProfileUpdated }) {
  const [pin, setPin] = useState("");
  const [unlocked, setUnlocked] = useState(false);
  const [authErr, setAuthErr] = useState("");
  const [dash, setDash] = useState(null);
  const [remTitle, setRemTitle] = useState("");
  const [remTime, setRemTime] = useState("09:00 AM");
  const [remCat, setRemCat] = useState("medicine");
  const [remNotes, setRemNotes] = useState("");
  const [qText, setQText] = useState("");
  const [qOpts, setQOpts] = useState("Option A, Option B, Option C");
  const [qHint, setQHint] = useState("");
  const [statusMsg, setStatusMsg] = useState("");
  const trendRef = useRef(null);
  const gameRef = useRef(null);
  const trendChartInst = useRef(null);
  const gameChartInst = useRef(null);

  const loadDash = async () => {
    const d = await apiJson("/api/dashboard");
    setDash(d);
  };

  useEffect(() => {
    if (!unlocked || !dash || typeof Chart === "undefined") return;
    if (trendRef.current) {
      if (trendChartInst.current) trendChartInst.current.destroy();
      trendChartInst.current = new Chart(trendRef.current.getContext("2d"), {
        type: "line",
        data: {
          labels: dash.sessions.map((_, i) => `Session #${i + 1}`),
          datasets: [{
            label: "Cognitive Stability Score (/100)",
            data: dash.sessions.map((s) => s.cognitive_score),
            borderColor: "#1d4ed8",
            backgroundColor: "rgba(29, 78, 216, 0.14)",
            fill: true,
            tension: 0.25,
          }],
        },
        options: { responsive: true, maintainAspectRatio: false, scales: { y: { min: 0, max: 100 } } },
      });
    }
    if (gameRef.current) {
      if (gameChartInst.current) gameChartInst.current.destroy();
      const labels = Object.keys(dash.game_breakdown).map((k) => k.replace("_", " ").toUpperCase());
      const vals = Object.values(dash.game_breakdown);
      gameChartInst.current = new Chart(gameRef.current.getContext("2d"), {
        type: "bar",
        data: {
          labels: labels.length ? labels : ["No Data"],
          datasets: [{
            label: "Avg Accuracy (%)",
            data: vals.length ? vals : [0],
            backgroundColor: ["#1d4ed8", "#0f766e", "#d97706"],
            borderRadius: 8,
          }],
        },
        options: { responsive: true, maintainAspectRatio: false, scales: { y: { min: 0, max: 100 } } },
      });
    }
  }, [unlocked, dash]);

  const handleUnlock = async (e) => {
    e.preventDefault();
    setAuthErr("");
    try {
      await apiJson("/api/caregiver/verify-pin", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ pin }),
      });
      setUnlocked(true);
      await loadDash();
    } catch (err) {
      setAuthErr(err.message);
    }
  };

  const resolveAlert = async (id) => {
    await apiJson(`/api/alerts/${id}/resolve`, { method: "POST", headers: { "X-Caregiver-Pin": pin } });
    loadDash();
  };

  const addReminder = async (e) => {
    e.preventDefault();
    await apiJson("/api/reminders", {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-Caregiver-Pin": pin },
      body: JSON.stringify({ title: remTitle, time_label: remTime, category: remCat, notes: remNotes }),
    });
    setRemTitle(""); setRemNotes("");
    setStatusMsg("New patient reminder saved!");
    onProfileUpdated();
    loadDash();
  };

  const addQuestion = async (e) => {
    e.preventDefault();
    const opts = qOpts.split(",").map((s) => s.trim()).filter(Boolean);
    await apiJson("/api/games/daily-questions", {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-Caregiver-Pin": pin },
      body: JSON.stringify({ question: qText, options: opts, correct_index: 0, hint: qHint }),
    });
    setQText(""); setQHint("");
    setStatusMsg("Custom family quiz question added (Option 1 is marked correct).");
    onProfileUpdated();
  };

  const resetDemo = async () => {
    if (!confirm("Reset demo game sessions and safety alerts?")) return;
    await apiJson("/api/demo/reset", { method: "POST", headers: { "X-Caregiver-Pin": pin } });
    setStatusMsg("Demo data reset cleanly.");
    onProfileUpdated();
    loadDash();
  };

  if (!unlocked) {
    return (
      <div className="card" style={{ maxWidth: 480, margin: "0 auto" }}>
        <h2 className="card-title">🔐 Caregiver Portal Access</h2>
        <p style={{ color: "var(--muted)", marginBottom: 14, fontSize: "0.9rem" }}>
          Protected by Caregiver PIN to prevent accidental edits to medication reminders, safe zones, or alerts. (See README.md for default viva PIN.)
        </p>
        <form onSubmit={handleUnlock}>
          <div className="field">
            <label htmlFor="cg-pin">Caregiver PIN</label>
            <input id="cg-pin" type="password" value={pin} onChange={(e) => setPin(e.target.value)} placeholder="Enter Caregiver PIN" required />
          </div>
          {authErr && <div className="banner banner-danger">{authErr}</div>}
          <button type="submit" className="btn btn-primary" style={{ width: "100%" }}>🔓 Unlock Caregiver Dashboard</button>
        </form>
      </div>
    );
  }

  if (!dash) return <div className="card">Loading Caregiver Analytics...</div>;

  return (
    <div>
      {statusMsg && <div className="banner banner-ok">{statusMsg}</div>}
      {dash.model_metrics && (
        <div className="metrics-strip">
          <span><strong>Adaptive ML Dataset:</strong> {dash.model_metrics.dataset_source} ({dash.model_metrics.total_rows} rows)</span>
          <span><strong>Hold-out Accuracy:</strong> {dash.model_metrics.holdout_accuracy_pct}%</span>
          <span><strong>Macro-F1:</strong> {dash.model_metrics.holdout_macro_f1}</span>
        </div>
      )}
      <div className="kpi-grid">
        <div className="kpi-card"><div className="kpi-label">Avg Cognitive Stability</div><div className="kpi-val">{dash.kpis.avg_cognitive_score}/100</div></div>
        <div className="kpi-card"><div className="kpi-label">Game Sessions</div><div className="kpi-val">{dash.kpis.sessions_completed}</div></div>
        <div className="kpi-card"><div className="kpi-label">Open Safety Alerts</div><div className="kpi-val" style={{ color: dash.kpis.open_alerts ? "#dc2626" : "#15803d" }}>{dash.kpis.open_alerts}</div></div>
        <div className="kpi-card"><div className="kpi-label">Reminders Today</div><div className="kpi-val">{dash.kpis.reminders_completed} / {dash.kpis.reminders_total}</div></div>
      </div>

      <div className="two-col">
        <div className="card">
          <div className="card-head">
            <h3 className="card-title">📈 Cognitive Stability Progression</h3>
            <button className="btn btn-danger btn-sm" onClick={resetDemo}>Reset Demo</button>
          </div>
          <div className="chart-box"><canvas ref={trendRef}></canvas></div>
        </div>
        <div className="card">
          <h3 className="card-title">🧩 Accuracy by Cognitive Game (%)</h3>
          <div className="chart-box"><canvas ref={gameRef}></canvas></div>
        </div>
      </div>

      <div className="card">
        <div className="card-head">
          <h3 className="card-title">🚨 Safety, Geofence & Cognitive Dip Alerts</h3>
          <button className="btn btn-secondary btn-sm" onClick={loadDash}>Refresh</button>
        </div>
        <table>
          <thead><tr><th>#</th><th>Type</th><th>Severity</th><th>Message</th><th>Status</th><th>Action</th></tr></thead>
          <tbody>
            {dash.alerts.length ? dash.alerts.map((a) => (
              <tr key={a.id}>
                <td>#{a.id}</td>
                <td><code>{a.alert_type}</code></td>
                <td>{a.severity}</td>
                <td>{a.message}</td>
                <td>{a.resolved ? "✅ Resolved" : "🔴 Open"}</td>
                <td>{!a.resolved && <button className="btn btn-accent btn-sm" onClick={() => resolveAlert(a.id)}>Resolve</button>}</td>
              </tr>
            )) : <tr><td colSpan="6" style={{ textAlign: "center" }}>No safety or cognitive dip alerts logged.</td></tr>}
          </tbody>
        </table>
      </div>

      <div className="two-col">
        <div className="card">
          <h3 className="card-title">➕ Add Daily Reminder</h3>
          <form onSubmit={addReminder}>
            <div className="field"><label>Reminder Title</label><input type="text" value={remTitle} onChange={(e) => setRemTitle(e.target.value)} placeholder="e.g., Afternoon Tea & Vitamin D" required /></div>
            <div className="two-col">
              <div className="field"><label>Time</label><input type="text" value={remTime} onChange={(e) => setRemTime(e.target.value)} required /></div>
              <div className="field">
                <label>Category</label>
                <select value={remCat} onChange={(e) => setRemCat(e.target.value)}>
                  <option value="medicine">Medicine</option><option value="hydration">Hydration</option>
                  <option value="meal">Meal</option><option value="exercise">Exercise</option><option value="appointment">Appointment</option>
                </select>
              </div>
            </div>
            <div className="field"><label>Notes</label><input type="text" value={remNotes} onChange={(e) => setRemNotes(e.target.value)} placeholder="Optional caregiver note" /></div>
            <button type="submit" className="btn btn-primary">Save Reminder</button>
          </form>
        </div>

        <div className="card">
          <h3 className="card-title">➕ Add Custom Family Memory Quiz Item</h3>
          <form onSubmit={addQuestion}>
            <div className="field"><label>Question</label><input type="text" value={qText} onChange={(e) => setQText(e.target.value)} placeholder="e.g., What is your grandson's name?" required /></div>
            <div className="field"><label>Options (comma-separated — put Correct Answer FIRST)</label><input type="text" value={qOpts} onChange={(e) => setQOpts(e.target.value)} required /></div>
            <div className="field"><label>Gentle Hint</label><input type="text" value={qHint} onChange={(e) => setQHint(e.target.value)} placeholder="e.g., He visits every Sunday" /></div>
            <button type="submit" className="btn btn-accent">Add Quiz Question</button>
          </form>
        </div>
      </div>
    </div>
  );
}

/* ==================== MAIN REACT APP ==================== */
function App() {
  const [tab, setTab] = useState("games");
  const [activeGame, setActiveGame] = useState("card_match");
  const [profile, setProfile] = useState(null);
  const [reminders, setReminders] = useState([]);
  const [questions, setQuestions] = useState([]);
  const [difficulty, setDifficulty] = useState("easy");
  const [lastResult, setLastResult] = useState(null);
  const [sosBanner, setSosBanner] = useState(null);
  const [fontScale, setFontScale] = useState(1);
  const [highContrast, setHighContrast] = useState(false);
  const [voiceOn, setVoiceOn] = useState(false);
  const [showGuide, setShowGuide] = useState(true);

  const loadAll = async () => {
    const [p, r, q] = await Promise.all([
      apiJson("/api/profile"),
      apiJson("/api/reminders"),
      apiJson("/api/games/daily-questions"),
    ]);
    setProfile(p);
    setDifficulty(p.recommended_difficulty || "easy");
    setReminders(r.reminders || []);
    setQuestions(q.questions || []);
  };

  useEffect(() => { loadAll(); }, []);
  useEffect(() => { document.documentElement.style.setProperty("--font-scale", String(fontScale)); }, [fontScale]);
  useEffect(() => { document.documentElement.setAttribute("data-contrast", highContrast ? "high" : "normal"); }, [highContrast]);

  const handleGameComplete = async (payload) => {
    const res = await apiJson("/api/games/submit", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    setLastResult(res.evaluation);
    setDifficulty(res.evaluation.next_difficulty);
    speakText(res.evaluation.encouragement, voiceOn);
  };

  const toggleReminder = async (id) => {
    await apiJson(`/api/reminders/${id}/toggle`, { method: "POST" });
    const r = await apiJson("/api/reminders");
    setReminders(r.reminders || []);
  };

  const handleSOS = async () => {
    const res = await apiJson("/api/sos", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ note: "Patient pressed Emergency SOS button from navbar." }),
    });
    setSosBanner(res);
    speakText(`Emergency alert sent to ${res.caregiver_name}. Please stay calm.`, true);
  };

  return (
    <div>
      <header className="navbar">
        <div className="nav-inner">
          <div className="brand">
            <div className="brand-icon">🧠</div>
            <div>
              <h1>MemoCare AI</h1>
              <p>{profile ? `Welcome, ${profile.patient_name}` : "Cognitive Gaming & Memory Assistance"}</p>
            </div>
          </div>
          <div className="nav-controls">
            <button className={`pill-btn ${fontScale === 1 ? "active" : ""}`} onClick={() => setFontScale(1)}>A</button>
            <button className={`pill-btn ${fontScale === 1.15 ? "active" : ""}`} onClick={() => setFontScale(1.15)}>A+</button>
            <button className={`pill-btn ${fontScale === 1.3 ? "active" : ""}`} onClick={() => setFontScale(1.3)}>A++</button>
            <button className={`pill-btn ${highContrast ? "active" : ""}`} onClick={() => setHighContrast(!highContrast)}>🌓 Contrast</button>
            <button className={`pill-btn ${voiceOn ? "active" : ""}`} onClick={() => setVoiceOn(!voiceOn)}>🔊 Voice: {voiceOn ? "ON" : "OFF"}</button>
            <button className="pill-btn" onClick={() => setShowGuide(!showGuide)}>📖 Guide</button>
            <button className="sos-btn" onClick={handleSOS}>🚨 SOS Help</button>
          </div>
        </div>
      </header>

      <nav className="tab-bar">
        <button className={`tab-big ${tab === "games" ? "active" : ""}`} onClick={() => setTab("games")}>🧩 Cognitive Games</button>
        <button className={`tab-big ${tab === "reminders" ? "active" : ""}`} onClick={() => setTab("reminders")}>⏰ Daily Reminders</button>
        <button className={`tab-big ${tab === "maps" ? "active" : ""}`} onClick={() => setTab("maps")}>📍 Route Home & Map</button>
        <button className={`tab-big ${tab === "caregiver" ? "active" : ""}`} onClick={() => setTab("caregiver")}>🩺 Caregiver Portal</button>
      </nav>

      <main className="container">
        {sosBanner && (
          <div className="banner banner-danger" style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 10 }}>
            <div>
              🚨 <strong>SOS Alert Logged!</strong> Call Caregiver <strong>{sosBanner.caregiver_name}</strong> ({sosBanner.emergency_phone}) • Home: {sosBanner.home_address}
            </div>
            <div className="btn-row">
              <a href={sosBanner.google_maps_route_url} target="_blank" rel="noopener noreferrer" className="btn btn-primary btn-sm">🗺️ Navigate Home</a>
              <button className="btn btn-secondary btn-sm" onClick={() => setSosBanner(null)}>Dismiss</button>
            </div>
          </div>
        )}

        {showGuide && (
          <div className="card" style={{ borderColor: "#93c5fd" }}>
            <div className="card-head" style={{ marginBottom: 4 }}>
              <strong style={{ color: "var(--primary)" }}>📖 How to Use MemoCare AI (Supportive Care Tool — Not a Clinical Diagnosis)</strong>
              <button className="btn btn-secondary btn-sm" onClick={() => setShowGuide(false)}>Hide ✕</button>
            </div>
            <div className="guide-grid">
              <div className="guide-item"><strong>1. Cognitive Games</strong>Play Card Match, Sequence Recall, or Daily Memory Quiz. Our CSV-trained ML engine adapts difficulty and flags cognitive dips.</div>
              <div className="guide-item"><strong>2. Daily Reminders</strong>View medicine, hydration, and walk reminders with voice read-aloud and 1-tap completion.</div>
              <div className="guide-item"><strong>3. Route Home & Map</strong>Switch OSM Street, Esri Satellite, or built-in Offline Safe-Zone Radar, and open 1-tap Google Maps walking directions home.</div>
              <div className="guide-item"><strong>4. Caregiver Portal</strong>Unlock with Caregiver PIN to view Chart.js cognitive trends, ML accuracy metrics, resolve alerts, and add reminders/quiz items.</div>
            </div>
          </div>
        )}

        {tab === "games" && (
          <div className="card">
            <div className="card-head">
              <h2 className="card-title">🧩 Adaptive Cognitive Gaming Arena</h2>
              <div className="btn-row">
                <span className={`badge badge-${difficulty}`}>ML Difficulty: {difficulty.toUpperCase()}</span>
                <select value={difficulty} onChange={(e) => setDifficulty(e.target.value)} style={{ width: "auto" }}>
                  <option value="easy">Easy</option><option value="medium">Medium</option><option value="hard">Hard</option>
                </select>
              </div>
            </div>

            <div className="btn-row" style={{ marginBottom: 18 }}>
              <button className={`btn ${activeGame === "card_match" ? "btn-primary" : "btn-secondary"}`} onClick={() => setActiveGame("card_match")}>🃏 Memory Card Match</button>
              <button className={`btn ${activeGame === "sequence_recall" ? "btn-primary" : "btn-secondary"}`} onClick={() => setActiveGame("sequence_recall")}>🔢 Sequence Recall</button>
              <button className={`btn ${activeGame === "daily_memory" ? "btn-primary" : "btn-secondary"}`} onClick={() => setActiveGame("daily_memory")}>👨‍👩‍👧 Daily & Family Quiz</button>
            </div>

            {lastResult && (
              <div className={`banner ${lastResult.dip_detected ? "banner-warn" : "banner-ok"}`}>
                <strong>Cognitive Score: {lastResult.cognitive_score}/100</strong> • ML Next Recommended Difficulty: <strong>{lastResult.next_difficulty.toUpperCase()}</strong> ({lastResult.model_confidence}% confidence)<br />
                {lastResult.encouragement} {lastResult.dip_detected ? ` — ⚠️ Caregiver Dip Alert logged: ${lastResult.dip_reason}` : ""}
              </div>
            )}

            {activeGame === "card_match" && <MemoryCardGame difficulty={difficulty} voiceOn={voiceOn} onComplete={handleGameComplete} />}
            {activeGame === "sequence_recall" && <SequenceRecallGame difficulty={difficulty} voiceOn={voiceOn} onComplete={handleGameComplete} />}
            {activeGame === "daily_memory" && <DailyMemoryQuiz difficulty={difficulty} questions={questions} voiceOn={voiceOn} onComplete={handleGameComplete} />}
          </div>
        )}

        {tab === "reminders" && (
          <div className="card">
            <h2 className="card-title">⏰ Today's Memory & Medicine Reminders</h2>
            {reminders.map((r) => (
              <div key={r.id} className={`rem-card ${r.completed_today ? "done" : ""}`}>
                <div>
                  <div style={{ fontWeight: 800, fontSize: "1.05rem" }}>{r.time_label} — {r.title}</div>
                  <div style={{ color: "var(--muted)", fontSize: "0.9rem" }}>{r.notes}</div>
                </div>
                <div className="btn-row">
                  <button className="btn btn-secondary btn-sm" onClick={() => speakText(`${r.time_label}. ${r.title}. ${r.notes}`, true)}>🔊 Speak</button>
                  <button className={`btn ${r.completed_today ? "btn-accent" : "btn-primary"}`} onClick={() => toggleReminder(r.id)}>
                    {r.completed_today ? "✅ Completed" : "Mark Done"}
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}

        {tab === "maps" && <SafeZoneMap profile={profile} />}
        {tab === "caregiver" && <CaregiverPortal onProfileUpdated={loadAll} />}
      </main>
    </div>
  );
}

ReactDOM.createRoot(document.getElementById("root")).render(<App />);
