"""파닉스 골드 어드벤처: 교사/학생용 실시간 학습 게임.

Python aiohttp + WebSocket 단일 프로세스. 외부 데이터베이스 없이 수업 한 회차를
운영하는 MVP입니다. 서버가 재시작되면 게임 방과 점수는 사라집니다.
"""
from __future__ import annotations

import asyncio
import hmac
import os
import random
import secrets
import time
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit

from aiohttp import WSMsgType, web

from questions import BY_ID, QUESTIONS

ROOT = Path(__file__).resolve().parent
MAX_PLAYERS = 50
MAX_ROOMS = 25
MAX_GOLD = 1_000_000
DURATIONS = {5, 10, 15, 20}
MODES = {"classic", "friendly"}
LEVELS = {"easy", "mixed"}
ROOMS: dict[str, "Room"] = {}
TICKER_KEY = web.AppKey("ticker", asyncio.Task)


def safe_int(value, default=-1):
    if isinstance(value, bool):
        return default
    try:
        return int(value)
    except (TypeError, ValueError, OverflowError):
        return default


def gen_code() -> str:
    for _ in range(500):
        code = str(secrets.randbelow(900000) + 100000)
        if code not in ROOMS:
            return code
    raise RuntimeError("방 코드를 만들 수 없습니다")


def clean_nickname(text: object) -> str:
    if not isinstance(text, str):
        return ""
    name = " ".join(text.strip().split())
    if not 2 <= len(name) <= 12:
        return ""
    if any(ord(ch) < 32 for ch in name) or any(ch in '<>"\\\'' for ch in name):
        return ""
    return name


@dataclass
class Player:
    pid: str
    secret: str
    name: str
    ws: web.WebSocketResponse | None = None
    gold: int = 200
    correct: int = 0
    first_correct: int = 0
    completed: int = 0
    seen: list[str] = field(default_factory=list)
    current: dict | None = None


@dataclass
class Room:
    code: str
    teacher_token: str
    teacher_ws: web.WebSocketResponse | None = None
    status: str = "waiting"
    duration: int = 10
    mode: str = "classic"
    level: str = "easy"
    deadline: float | None = None
    created: float = field(default_factory=time.time)
    players: dict[str, Player] = field(default_factory=dict)
    announcement: str = ""

    def remaining(self) -> int:
        if self.status != "running" or not self.deadline:
            return 0
        return max(0, int(self.deadline - time.time() + 0.999))

    def leaderboard(self) -> list[dict]:
        order = sorted(self.players.values(), key=lambda p: (-p.gold, -p.first_correct, p.name))
        return [
            {"id": p.pid, "name": p.name, "gold": p.gold,
             "correct": p.correct, "firstCorrect": p.first_correct,
             "completed": p.completed, "online": bool(p.ws and not p.ws.closed)}
            for p in order
        ]


def select_question(room: Room, player: Player) -> None:
    bank = [q for q in QUESTIONS if room.level == "mixed" or q["level"] == "easy"]
    remaining = [q for q in bank if q["id"] not in player.seen]
    if not remaining:
        player.seen = []
        remaining = bank[:]
    chosen = random.choice(remaining)
    player.seen.append(chosen["id"])
    options = chosen["options"][:]
    random.shuffle(options)
    player.current = {
        "qid": chosen["id"], "nonce": secrets.token_hex(6), "options": options,
        "attempts": 0, "phase": "question", "wrong": [], "feedback": "",
        "reward": None, "lastReward": ""
    }


def finish_question(player: Player, correct: bool, first: bool) -> None:
    player.completed += 1
    if correct:
        player.correct += 1
        if first:
            player.first_correct += 1


def choose_reward(mode: str) -> str:
    if mode == "friendly":
        return random.choices(["gain", "double", "bonus", "none"], [65, 10, 20, 5])[0]
    return random.choices(["gain", "double", "steal", "swap", "lose", "none"], [45, 10, 15, 15, 10, 5])[0]


def apply_reward(room: Room, player: Player, kind: str, target: Player | None = None) -> str:
    """점수 거래는 단일 이벤트 루프의 동기 코드로 원자적으로 처리합니다."""
    if kind == "gain":
        value = random.choice([100, 200, 300, 400, 500])
        player.gold = min(MAX_GOLD, player.gold + value)
        return f"🪙 골드 {value:,}개를 얻었어요!"
    if kind == "bonus":
        player.gold = min(MAX_GOLD, player.gold + 250)
        return "🌟 반짝 보너스! 골드 250개를 얻었어요."
    if kind == "double":
        before = player.gold
        player.gold = min(MAX_GOLD, player.gold * 2)
        return f"✨ 두 배! {before:,} → {player.gold:,} 골드"
    if kind == "lose":
        value = min(player.gold, max(1, int(player.gold * .2)))
        player.gold -= value
        return f"🌧️ 아쉬워요! 골드 {value:,}개를 잃었어요."
    if kind == "none":
        return "🫧 빈 상자! 다음 문제에 도전해요."
    if target is None or target.pid == player.pid or target.pid not in room.players:
        return apply_reward(room, player, "bonus")
    if kind == "steal":
        value = min(target.gold, max(1, int(target.gold * .2))) if target.gold else 0
        target.gold -= value
        player.gold = min(MAX_GOLD, player.gold + value)
        return f"🦊 {target.name}에게서 {value:,} 골드를 가져왔어요!"
    if kind == "swap":
        player.gold, target.gold = target.gold, player.gold
        return f"🔄 {target.name}와 골드를 맞바꿨어요!"
    return "보상이 정해지지 않았어요."


async def send(ws: web.WebSocketResponse | None, event: str, data: dict) -> None:
    if ws and not ws.closed:
        try:
            await ws.send_json({"event": event, "data": data})
        except (ConnectionResetError, RuntimeError):
            pass


async def error(ws, message: str) -> None:
    await send(ws, "error", {"message": message})


def room_public(room: Room) -> dict:
    return {
        "code": room.code, "status": room.status, "duration": room.duration,
        "mode": room.mode, "level": room.level,
        "remaining": room.remaining(), "deadline": room.deadline,
        "players": room.leaderboard(), "announcement": room.announcement
    }


def student_public(p: Player) -> dict:
    c = p.current
    result = {"id": p.pid, "name": p.name, "gold": p.gold, "correct": p.correct,
              "firstCorrect": p.first_correct, "completed": p.completed}
    if c:
        q = BY_ID[c["qid"]]
        phase = c["phase"]
        result["question"] = {
            "nonce": c["nonce"], "lesson": q["lesson"], "kind": q["kind"],
            "say": q["word"], "options": c["options"], "buildCount": len(q["parts"]) if q["kind"] == "build" else 0,
            "attempts": c["attempts"], "wrong": c["wrong"], "phase": phase,
            "feedback": c["feedback"], "lastReward": c["lastReward"]
        }
        if phase == "ready":
            result["question"]["answer"] = q.get("answer", q["word"])
            result["question"]["tip"] = q["tip"]
        if phase == "target":
            result["question"]["targets"] = [
                {"id": other.pid, "name": other.name, "gold": other.gold}
                for other in sorted(p_room_players(p), key=lambda x: x.name)
                if other.pid != p.pid
            ]
    return result


# student_public requires access to its room for steal/swap selection.
PLAYER_ROOM: dict[str, str] = {}


def p_room_players(p: Player) -> list[Player]:
    room = ROOMS.get(PLAYER_ROOM.get(p.pid, ""))
    return list(room.players.values()) if room else []


async def broadcast(room: Room) -> None:
    public = room_public(room)
    await send(room.teacher_ws, "teacher:state", public)
    for p in list(room.players.values()):
        await send(p.ws, "student:state", {"room": public, "me": student_public(p)})


async def handle_event(ws, packet: dict, binding: dict) -> None:
    event = packet.get("event")
    data = packet.get("data") or {}
    if not isinstance(event, str) or not isinstance(data, dict):
        await error(ws, "잘못된 메시지입니다.")
        return

    # 인증된 역할은 접속마다 고정. 다른 역할로 바꾸려면 다시 접속해야 합니다.
    role = binding.get("role")
    if role is None:
        if event == "teacher:create":
            if len(ROOMS) >= MAX_ROOMS:
                await error(ws, "활성 방이 많습니다. 나중에 다시 시도해 주세요.")
                return
            room = Room(code=gen_code(), teacher_token=secrets.token_urlsafe(32), teacher_ws=ws)
            ROOMS[room.code] = room
            binding.update(role="teacher", room=room.code)
            await send(ws, "teacher:created", {"code": room.code, "token": room.teacher_token})
            await broadcast(room)
            return
        if event == "teacher:resume":
            code, token = str(data.get("code", "")), str(data.get("token", ""))
            room = ROOMS.get(code)
            if not room or not hmac.compare_digest(room.teacher_token, token):
                await error(ws, "선생님 방을 찾지 못했습니다. 방을 다시 만들어 주세요.")
                return
            if room.teacher_ws and room.teacher_ws != ws and not room.teacher_ws.closed:
                await room.teacher_ws.close(code=1000, message=b"resumed")
            room.teacher_ws = ws
            binding.update(role="teacher", room=code)
            await broadcast(room)
            return
        if event == "student:join":
            code = str(data.get("code", "")).strip()
            name = clean_nickname(data.get("name"))
            room = ROOMS.get(code)
            if not room or room.status == "ended":
                await error(ws, "참가할 수 있는 방이 아닙니다. 방 코드를 확인해 주세요.")
                return
            if not name:
                await error(ws, "별명은 2~12글자로 입력해 주세요.")
                return
            if len(room.players) >= MAX_PLAYERS:
                await error(ws, "방이 가득 찼습니다.")
                return
            if any(p.name.casefold() == name.casefold() for p in room.players.values()):
                await error(ws, "이미 사용 중인 별명입니다. 다른 별명을 골라 주세요.")
                return
            pid = secrets.token_hex(10)
            p = Player(pid=pid, secret=secrets.token_urlsafe(24), name=name, ws=ws)
            room.players[pid] = p
            PLAYER_ROOM[pid] = room.code
            binding.update(role="student", room=code, pid=pid)
            if room.status == "running":
                select_question(room, p)
            await send(ws, "student:joined", {"code": code, "pid": pid, "token": p.secret})
            await broadcast(room)
            return
        if event == "student:resume":
            code, pid, token = (str(data.get(k, "")) for k in ("code", "pid", "token"))
            room = ROOMS.get(code)
            p = room.players.get(pid) if room else None
            if not p or not hmac.compare_digest(p.secret, token):
                await error(ws, "이전 게임 정보를 찾지 못했어요. 다시 참가해 주세요.")
                return
            if p.ws and p.ws != ws and not p.ws.closed:
                await p.ws.close(code=1000, message=b"resumed")
            p.ws = ws
            binding.update(role="student", room=code, pid=pid)
            await broadcast(room)
            return
        await error(ws, "먼저 방을 만들거나 참가해 주세요.")
        return

    room = ROOMS.get(binding.get("room", ""))
    if not room:
        await error(ws, "방이 종료되었습니다.")
        return

    if role == "teacher":
        if room.teacher_ws != ws:
            await error(ws, "관리자 인증이 유효하지 않습니다.")
            return
        if event == "teacher:config" and room.status == "waiting":
            duration = safe_int(data.get("duration"), room.duration)
            mode, level = data.get("mode"), data.get("level")
            if duration not in DURATIONS or mode not in MODES or level not in LEVELS:
                await error(ws, "설정값을 다시 확인해 주세요.")
                return
            room.duration, room.mode, room.level = duration, mode, level
            await broadcast(room)
        elif event == "teacher:start" and room.status == "waiting":
            if not room.players:
                await error(ws, "먼저 학생 한 명 이상이 참가해야 합니다.")
                return
            room.status = "running"
            room.deadline = time.time() + 60 * room.duration
            room.announcement = "게임이 시작되었어요!"
            for p in room.players.values():
                select_question(room, p)
            await broadcast(room)
        elif event == "teacher:end" and room.status in {"waiting", "running"}:
            room.status = "ended"
            room.deadline = None
            room.announcement = "게임이 종료되었어요. 모두 수고했어요!"
            await broadcast(room)
        elif event == "teacher:reset" and room.status == "ended":
            room.status = "waiting"
            room.deadline = None
            room.announcement = "새 게임을 준비하고 있어요."
            for p in room.players.values():
                p.gold = 200
                p.correct = p.first_correct = p.completed = 0
                p.current = None
                p.seen = []
            await broadcast(room)
        else:
            await error(ws, "지금은 이 관리자 작업을 할 수 없습니다.")
        return

    if role == "student":
        p = room.players.get(binding.get("pid", ""))
        if not p or p.ws != ws or room.status != "running" or not p.current:
            await error(ws, "현재 문제를 풀 수 없습니다. 선생님께 확인해 주세요.")
            return
        c = p.current
        if event in {"student:answer", "student:build"}:
            if c["phase"] not in {"question", "retry"} or data.get("nonce") != c["nonce"]:
                await error(ws, "이 문제는 이미 처리되었어요.")
                return
            q = BY_ID[c["qid"]]
            if q["kind"] == "build":
                indices = data.get("indices")
                if event != "student:build" or not isinstance(indices, list) or len(indices) != len(q["parts"]):
                    await error(ws, "글자 조각을 순서대로 선택해 주세요.")
                    return
                if not all(isinstance(i, int) and not isinstance(i, bool) and 0 <= i < len(c["options"]) for i in indices) or len(set(indices)) != len(indices):
                    await error(ws, "올바른 글자 조각을 선택해 주세요.")
                    return
                picked = "".join(c["options"][i] for i in indices)
            else:
                idx = safe_int(data.get("index"))
                if event != "student:answer" or idx < 0 or idx >= 4 or idx in c["wrong"]:
                    await error(ws, "선택지를 다시 확인해 주세요.")
                    return
                picked = c["options"][idx]
            correct_text = q.get("answer", q["word"])
            c["attempts"] += 1
            if picked == correct_text:
                first = c["attempts"] == 1
                finish_question(p, correct=True, first=first)
                c["phase"] = "chest"
                c["feedback"] = "정답이에요! 보물상자를 골라 보세요."
            elif c["attempts"] == 1:
                c["phase"] = "retry"
                c["wrong"].append(picked if q["kind"] == "build" else idx)
                c["feedback"] = "아쉽지만 괜찮아요. 소리를 한 번 더 듣고 골라 보세요."
            else:
                finish_question(p, correct=False, first=False)
                c["phase"] = "ready"
                c["feedback"] = "다음 문제로 넘어가요. 정답도 함께 확인해 보세요."
            await broadcast(room)
            return
        if event == "student:chest":
            if c["phase"] != "chest" or safe_int(data.get("index")) not in {0, 1, 2}:
                await error(ws, "보물상자를 다시 선택해 주세요.")
                return
            kind = choose_reward(room.mode)
            eligible = [x for x in room.players.values() if x.pid != p.pid]
            if kind in {"steal", "swap"} and eligible:
                c["phase"] = "target"
                c["reward"] = kind
                c["feedback"] = "함께 경쟁하는 친구를 선택하세요."
            else:
                if kind in {"steal", "swap"}:
                    kind = "bonus"
                detail = apply_reward(room, p, kind)
                c["phase"] = "ready"
                c["lastReward"] = detail
                room.announcement = f"{p.name}: {detail}"
            await broadcast(room)
            return
        if event == "student:target":
            if c["phase"] != "target":
                await error(ws, "이미 보상이 처리되었어요.")
                return
            target = room.players.get(str(data.get("targetId", "")))
            if not target or target.pid == p.pid:
                await error(ws, "다른 학생을 선택해 주세요.")
                return
            detail = apply_reward(room, p, c["reward"], target)
            c["phase"] = "ready"
            c["lastReward"] = detail
            c["reward"] = None
            room.announcement = f"{p.name}: {detail}"
            await broadcast(room)
            return
        if event == "student:next":
            if c["phase"] != "ready":
                await error(ws, "현재 문제를 먼저 완료해 주세요.")
                return
            select_question(room, p)
            await broadcast(room)
            return
        await error(ws, "사용할 수 없는 명령입니다.")


async def ws_handler(request: web.Request):
    # 다른 사이트가 교실 게임 서버에 마음대로 연결하지 않도록 출처 확인.
    origin = request.headers.get("Origin")
    if origin:
        host = request.headers.get("X-Forwarded-Host") or request.host
        if urlsplit(origin).netloc.lower() != host.lower():
            raise web.HTTPForbidden(text="허용되지 않는 연결입니다.")
    ws = web.WebSocketResponse(heartbeat=25, max_msg_size=4096)
    await ws.prepare(request)
    binding: dict = {}
    requests = deque()
    async for msg in ws:
        if msg.type == WSMsgType.TEXT:
            now = time.monotonic()
            requests.append(now)
            while requests and requests[0] < now - 1:
                requests.popleft()
            if len(requests) > 15:
                await error(ws, "요청이 너무 빠릅니다. 잠시 뒤 시도해 주세요.")
                await ws.close(code=1008)
                break
            try:
                import json
                packet = json.loads(msg.data)
                if not isinstance(packet, dict):
                    raise ValueError("object required")
                await handle_event(ws, packet, binding)
            except (ValueError, TypeError):
                await error(ws, "메시지를 읽을 수 없어요.")
        elif msg.type == WSMsgType.ERROR:
            break
    if binding:
        room = ROOMS.get(binding.get("room", ""))
        if room:
            if binding.get("role") == "teacher" and room.teacher_ws == ws:
                room.teacher_ws = None
            if binding.get("role") == "student":
                p = room.players.get(binding.get("pid", ""))
                if p and p.ws == ws:
                    p.ws = None
            await broadcast(room)
    return ws


async def ticking(app):
    while True:
        await asyncio.sleep(1)
        for code, room in list(ROOMS.items()):
            if room.status == "running":
                if room.remaining() == 0:
                    room.status = "ended"
                    room.deadline = None
                    room.announcement = "⏰ 시간이 끝났어요. 최종 순위를 확인하세요!"
                await broadcast(room)
            # 종료 후 6시간, 생성 후 12시간이 넘은 방은 서버 메모리에서 삭제.
            if time.time() - room.created > 12 * 3600:
                for p in room.players.values():
                    PLAYER_ROOM.pop(p.pid, None)
                ROOMS.pop(code, None)


async def startup(app):
    app[TICKER_KEY] = asyncio.create_task(ticking(app))


async def cleanup(app):
    app[TICKER_KEY].cancel()
    try:
        await app[TICKER_KEY]
    except asyncio.CancelledError:
        pass


async def index(request):
    return web.FileResponse(ROOT / "public" / "index.html")


async def health(request):
    return web.json_response({"ok": True, "rooms": len(ROOMS)})


def make_app():
    app = web.Application(client_max_size=4096)
    app.router.add_get("/", index)
    app.router.add_get("/ws", ws_handler)
    app.router.add_get("/health", health)
    app.router.add_static("/static/", ROOT / "public", show_index=False)
    app.on_startup.append(startup)
    app.on_cleanup.append(cleanup)
    return app


if __name__ == "__main__":
    port = safe_int(os.environ.get("PORT", "8000"), 8000)
    web.run_app(make_app(), host="0.0.0.0", port=port)
