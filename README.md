# MemoCare AI (v2.0) — AI-Based Cognitive Gaming & Memory Assistance for Elderly Dementia Patients

A full-stack **React 18 + FastAPI + Scikit-learn + Multi-Layer Safe-Zone GIS** assistive care platform providing adaptive cognitive memory games, daily routine reminders with voice read-aloud, safe-zone geofencing with 1-tap Google Maps Route-Home navigation, and a PIN-protected Caregiver Analytics Portal.

## Map Reliability & Safe-Zone Architecture
- **OSM Tile Policy Compliance:** Sends `Referrer-Policy: strict-origin-when-cross-origin` so OpenStreetMap and Esri Satellite tile servers load cleanly without `403` blocks.
- **Dual-CDN Leaflet + Built-In Offline Safe-Zone Radar:** Loads Leaflet & React via Cloudflare CDN with jsDelivr fallback, provides a live layer switcher (**OSM Street / Esri Satellite / Offline Safe-Zone Radar**), and automatically fails over to a built-in **Offline Safe-Zone Radar Canvas** (plotting Home, green safe radius, patient pin, and exact Haversine distance vector) if offline or behind a campus firewall.

## Data & ML Transparency (Viva Defense Guide)
- **Swappable Training Dataset (`data/adaptive_training.csv`):** Ships with 1,000 clinically gentle session-adaptation records (`accuracy_pct, reaction_sec, error_rate, current_difficulty, next_difficulty`). Real patient telemetry is never fabricated or exposed; clinical teams can drop in anonymized longitudinal CSV records without changing code.
- **Live Hold-Out Metrics:** On startup, `AdaptiveCognitiveEngine` trains a stratified 80/20 `RandomForestClassifier` and exposes live **Hold-Out Accuracy & Macro-F1** in `/api/health` and the Caregiver Portal, paired with a ±1 tier safety cap so elderly users never face abrupt difficulty jumps.

## Quick Start (Windows 11)
1. Extract the ZIP (or clone the repo) and double-click **`run_windows.bat`**.
2. Open **`http://127.0.0.1:8000`** in Chrome/Edge.
3. Unlock **Caregiver Portal** using default demo Caregiver PIN: **`2026`**.

## Running Automated Red-Hat Edge-Case Tests
```powershell
python test_memocare_edge_cases.py
```
