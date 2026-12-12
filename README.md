# Forma Motion Studio

A full-screen, Flask-served motion studio prototype. A simple headphone-wearing mannequin fills the viewer, with live-style IMU overlays around the edges and a three-axis telemetry strip along the bottom.

## Run locally

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Then open [http://127.0.0.1:5000](http://127.0.0.1:5000).

The current readings and connection/session actions are simulated in the browser. The interactive 3D mannequin is rendered with Three.js from a CDN; a static illustration is shown if WebGL or that import is unavailable.
