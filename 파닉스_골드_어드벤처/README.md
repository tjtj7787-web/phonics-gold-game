# Phonics Gold Adventure

A small classroom real-time multiplayer phonics game, with teacher-created rooms, student join codes, server-verified answers and real-time gold chest events. Korean interface. See [README_시작하기.md](README_시작하기.md) for full setup and limitations.

## Run

```bash
pip install -r requirements.txt
python app.py
```

Open http://localhost:8000

## Deploy (Render)

- Runtime: Python
- Build: `pip install -r requirements.txt`
- Start: `python app.py`

The server is single-process, in-memory, and intended for trial classroom sessions. Restarting the service clears all rooms.
