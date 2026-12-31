"""파닉스 골드 어드벤처: 교사/학생용 실시간 학습 게임.

Python aiohttp + WebSocket 단일 프로세스. 외부 데이터베이스 없이 수업 한 회차를
운영하는 MVP입니다. 서버가 재시작되면 게임 방과 점수는 사라집니다.
"""
from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import hmac
import os
import random
import secrets
import time
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit
from io import BytesIO

import qrcode
from qrcode.image.svg import SvgPathImage

from aiohttp import WSMsgType, web
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from questions import BY_ID, QUESTIONS, COUNTS, LEVEL_LABELS

ROOT = Path(__file__).resolve().parent
MAX_PLAYERS = 50
MAX_ROOMS = 25
MAX_GOLD = 1_000_000
DURATIONS = {5, 10, 15, 20}
MODES = {"classic", "friendly"}
LEVELS = {"beginner", "intermediate", "advanced"}
WRONG_DELAYS = {0, 3, 5, 8, 10, 15, 20}
TARGETED_KINDS = {"steal", "swap", "sabotage_sound", "sabotage_onset", "sabotage_build"}
SABOTAGE_KINDS = {"sabotage_sound", "sabotage_onset", "sabotage_build"}
TARGET_SECONDS = 5
SABOTAGE_GRACE = 22
REPORT_KEY = "TEACHER_STATS_PASSWORD"  # Render Environment에서 설정; 코드/브라우저에 비밀번호 저장 금지.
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
    cooldown_until: float = 0.0
    shield: int = 0
    challenge: dict | None = None
    last_disrupted: float = 0.0


@dataclass
class Room:
    code: str
    teacher_token: str
    teacher_ws: web.WebSocketResponse | None = None
    status: str = "waiting"
    duration: int = 10
    mode: str = "classic"
    level: str = "beginner"
    wrong_delay: int = 5
    deadline: float | None = None
    created: float = field(default_factory=time.time)
    players: dict[str, Player] = field(default_factory=dict)
    announcement: str = ""
    report_history: list[dict] = field(default_factory=list)
    report_salt: bytes = field(default_factory=lambda: secrets.token_bytes(16))
    report_key_cache: bytes | None = None
    report_sequence: int = 0

    def remaining(self) -> int:
        if self.status != "running" or not self.deadline:
            return 0
        return max(0, int(self.deadline - time.time() + 0.999))

    def leaderboard(self) -> list[dict]:
        order = sorted(self.players.values(), key=lambda p: (-p.gold, p.name))
        return [
            {"id": p.pid, "name": p.name, "gold": p.gold,
             "online": bool(p.ws and not p.ws.closed)}
            for p in order
        ]


def select_question(room: Room, player: Player) -> None:
    bank = [q for q in QUESTIONS if q["level"] == room.level]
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
        "reward": None, "lastReward": "", "target_until": 0.0, "cooldown_until": 0.0,
        "resume_phase": ""
    }


def finish_question(player: Player, correct: bool, first: bool) -> None:
    player.completed += 1
    if correct:
        player.correct += 1
        if first:
            player.first_correct += 1


def choose_reward(mode: str) -> str:
    """게임이 너무 방해 위주로 흐르지 않도록 보상과 미니게임을 균형 있게 배분."""
    if mode == "friendly":
        return random.choices(["gain", "bonus", "double", "jackpot", "none"],
                              [58, 20, 12, 7, 3])[0]
    kinds = ["gain", "bonus", "double", "steal", "swap", "sabotage_sound",
             "sabotage_onset", "sabotage_build", "lose", "shield", "jackpot", "none"]
    weights = [37, 8, 7, 12, 12, 3, 3, 3, 5, 5, 3, 2]
    assert sum(weights) == 100
    return random.choices(kinds, weights)[0]


def challenge_for(room: Room, target: Player, kind: str) -> None:
    """다른 학생에게 공격받으면 소리-철자 미니게임을 풀어야 일반 문제로 복귀."""
    kind_to_question = {"sabotage_sound": "word", "sabotage_onset": "onset", "sabotage_build": "build"}
    candidates = [q for q in QUESTIONS if q["level"] == room.level and q["kind"] == kind_to_question[kind]]
    q = random.choice(candidates)
    options = q["options"][:]
    random.shuffle(options)
    target.challenge = {"qid": q["id"], "kind": q["kind"], "nonce": secrets.token_hex(8),
                        "options": options, "tries": 0, "feedback": ""}
    target.last_disrupted = time.time()


def eligible_targets(room: Room, player: Player, kind: str) -> list[Player]:
    others = [p for p in room.players.values() if p.pid != player.pid]
    if kind in SABOTAGE_KINDS:
        others = [p for p in others if not p.challenge and time.time()-p.last_disrupted >= SABOTAGE_GRACE]
    return others


def apply_reward(room: Room, player: Player, kind: str, target: Player | None = None) -> str:
    """상대방 점수 거래와 공격은 서버의 한 이벤트 루프에서 원자적으로 처리."""
    if kind == "gain":
        value = random.choice([100, 200, 300, 400, 500])
        player.gold = min(MAX_GOLD, player.gold + value)
        return f"🪙 골드 {value:,}개 획득!"
    if kind == "bonus":
        player.gold = min(MAX_GOLD, player.gold + 250)
        return "🌟 보너스! 골드 250개 획득!"
    if kind == "jackpot":
        player.gold = min(MAX_GOLD, player.gold + 1200)
        return "💎 대박 보물! 골드 1,200개 획득!"
    if kind == "shield":
        player.shield = min(2, player.shield + 1)
        return "🛡️ 방어막 획득! 공격이나 골드 거래 1회를 막아요."
    if kind == "double":
        before = player.gold
        player.gold = min(MAX_GOLD, player.gold * 2)
        return f"✨ 두 배! {before:,} → {player.gold:,} 골드"
    if kind == "lose":
        value = min(player.gold, max(1, int(player.gold * .2)))
        player.gold -= value
        return f"🌧️ 골드 {value:,}개를 잃었어요."
    if kind == "none":
        return "🫧 빈 상자! 다음 기회에!"
    if target is None or target.pid == player.pid or target.pid not in room.players:
        return apply_reward(room, player, "bonus")
    if target.shield > 0:
        target.shield -= 1
        return f"🛡️ {target.name}의 방어막이 공격을 막았어요!"
    if kind == "steal":
        value = min(target.gold, max(1, int(target.gold * .2))) if target.gold else 0
        target.gold -= value
        player.gold = min(MAX_GOLD, player.gold + value)
        return f"🦊 {target.name}에게서 {value:,} 골드를 가져왔어요! (빼앗기)"
    if kind == "swap":
        player.gold, target.gold = target.gold, player.gold
        return f"🔄 {target.name}와 보유 골드를 통째로 맞바꿨어요! (교환)"
    if kind in SABOTAGE_KINDS:
        if target.challenge:
            return "🫧 상대가 이미 미니게임 중이라 이번 공격은 무효예요."
        challenge_for(room, target, kind)
        names = {"sabotage_sound": "듣기 자물쇠", "sabotage_onset": "첫소리 미로", "sabotage_build": "철자 조립 봉인"}
        return f"🧩 {target.name}에게 {names[kind]} 방해 미션을 보냈어요!"
    return "보상이 정해지지 않았어요."


def stats_snapshot(room: Room) -> dict:
    return {"code": room.code, "status": room.status, "level": room.level,
            "time": int(time.time()), "players": [
        {"name": p.name, "gold": p.gold, "correct": p.correct,
         "firstCorrect": p.first_correct, "completed": p.completed,
         "rate": round(p.first_correct/p.completed*100, 1) if p.completed else 0}
        for p in sorted(room.players.values(), key=lambda p: (-p.first_correct, p.name))]}


def save_report(room: Room) -> None:
    snap = stats_snapshot(room)
    room.report_history.append(snap)
    room.report_history[:] = room.report_history[-10:]


def teacher_stats(room: Room) -> dict:
    return {"current": stats_snapshot(room), "history": room.report_history}


def encrypted_report(room: Room) -> dict | None:
    """교사 브라우저에 암호화된 결과를 저장하기 위한 페이로드. 평문은 교사 인증 전 미전송."""
    password = os.environ.get(REPORT_KEY, "")
    if not password:
        return None
    if room.report_key_cache is None:
        room.report_key_cache = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"),
                                                    room.report_salt, 120_000, dklen=32)
    iv = secrets.token_bytes(12)
    payload = json.dumps(teacher_stats(room), ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    encrypted = AESGCM(room.report_key_cache).encrypt(iv, payload, room.code.encode())
    room.report_sequence += 1
    return {"code": room.code, "sequence": room.report_sequence,
            "salt": base64.b64encode(room.report_salt).decode(),
            "iv": base64.b64encode(iv).decode(), "cipher": base64.b64encode(encrypted).decode()}


def apply_target_reward(room: Room, player: Player, target: Player | None, *, automatic=False) -> None:
    c = player.current
    if not c or c.get("phase") != "target":
        return
    kind = c.get("reward")
    detail = apply_reward(room, player, kind, target)
    if automatic:
        detail = "⏰ 5초 종료 · 무작위 대상 적용! " + detail
    c.update(phase="ready", lastReward=detail, reward=None, target_until=0.0)
    room.announcement = f"{player.name}: {detail}"


def settle_targets(room: Room, *, force=False) -> bool:
    changed = False
    now = time.time()
    for p in list(room.players.values()):
        c = p.current
        if c and c.get("phase") == "target" and (force or now >= c.get("target_until", float('inf'))):
            eligible = eligible_targets(room, p, c.get("reward", ""))
            apply_target_reward(room, p, random.choice(eligible) if eligible else None, automatic=True)
            changed = True
    return changed


def apply_wrong_cooldown(room: Room, player: Player, phase_after: str) -> None:
    c = player.current
    if not c:
        return
    delay = room.wrong_delay
    if delay <= 0:
        c["phase"] = phase_after
        c["cooldown_until"] = 0.0
    else:
        c["phase"] = "cooldown"
        c["resume_phase"] = phase_after
        c["cooldown_until"] = time.time() + delay
        player.cooldown_until = c["cooldown_until"]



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
        "mode": room.mode, "level": room.level, "wrongDelay": room.wrong_delay,
        "levelLabel": LEVEL_LABELS[room.level],
        "bankCount": COUNTS[room.level],
        "remaining": room.remaining(), "deadline": room.deadline,
        "players": room.leaderboard(), "announcement": room.announcement
    }


def student_public(p: Player) -> dict:
    c = p.current
    result = {"id": p.pid, "name": p.name, "gold": p.gold, "correct": p.correct,
              "firstCorrect": p.first_correct, "completed": p.completed, "shield": p.shield}
    if c:
        q = BY_ID[c["qid"]]
        phase = c["phase"]
        result["question"] = {
            "nonce": c["nonce"], "lesson": LEVEL_LABELS[q["level"]], "kind": q["kind"],
            "say": q["word"], "options": c["options"], "buildCount": len(q["parts"]) if q["kind"] == "build" else 0,
            "attempts": c["attempts"], "wrong": c["wrong"], "phase": phase,
            "feedback": c["feedback"], "lastReward": c["lastReward"],
            "cooldownUntil": int(c.get("cooldown_until", 0)*1000),
            "targetUntil": int(c.get("target_until", 0)*1000),
            "rewardKind": c.get("reward") if phase == "target" else None
        }
        if phase == "ready":
            result["question"]["answer"] = q.get("answer", q["word"])
            result["question"]["tip"] = q["tip"]
        if phase == "target":
            result["question"]["targets"] = [
                {"id": other.pid, "name": other.name, "gold": other.gold}
                for other in sorted(p_room_players(p), key=lambda x: x.name)
                if other.pid != p.pid and (c["reward"] not in SABOTAGE_KINDS or
                    (not other.challenge and time.time()-other.last_disrupted >= SABOTAGE_GRACE))
            ]
    if p.challenge:
        challenge = p.challenge
        q = BY_ID[challenge["qid"]]
        result["challenge"] = {
            "nonce": challenge["nonce"], "kind": challenge["kind"], "say": q["word"],
            "options": challenge["options"], "tries": challenge["tries"],
            "feedback": challenge["feedback"], "buildCount": len(q["parts"]) if q["kind"] == "build" else 0
        }
    return result


# student_public requires access to its room for steal/swap selection.
PLAYER_ROOM: dict[str, str] = {}


def p_room_players(p: Player) -> list[Player]:
    room = ROOMS.get(PLAYER_ROOM.get(p.pid, ""))
    return list(room.players.values()) if room else []


async def broadcast(room: Room) -> None:
    public = room_public(room)
    await send(room.teacher_ws, "teacher:state", public)
    # 교사에게만 암호화된 보고서 전송. 학생 순위/소켓에는 학습 통계가 들어가지 않음.
    if room.teacher_ws and not room.teacher_ws.closed:
        archive = encrypted_report(room)
        if archive:
            await send(room.teacher_ws, "teacher:encrypted-report", archive)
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
            binding.update(role="teacher", room=room.code, stats_authed=False, stats_attempts=[])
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
            binding.update(role="teacher", room=code, stats_authed=False, stats_attempts=[])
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
        if event == "teacher:stats-auth":
            password = os.environ.get(REPORT_KEY, "")
            attempts = binding.setdefault("stats_attempts", [])
            attempts[:] = [x for x in attempts if x >= time.monotonic() - 300]
            if len(attempts) >= 5:
                await error(ws, "보안상 잠시 후 다시 시도해 주세요.")
                return
            supplied = str(data.get("password", ""))[:128]
            if not password:
                await error(ws, "Render Environment에 TEACHER_STATS_PASSWORD를 먼저 설정해 주세요.")
            elif hmac.compare_digest(supplied.encode(), password.encode()):
                binding["stats_authed"] = True
                attempts.clear()
                await send(ws, "teacher:stats", teacher_stats(room))
            else:
                attempts.append(time.monotonic())
                await error(ws, "교사용 비밀번호가 올바르지 않습니다.")
            return
        if event == "teacher:stats-view":
            if not binding.get("stats_authed"):
                await error(ws, "교사용 비밀번호 인증이 필요합니다.")
                return
            await send(ws, "teacher:stats", teacher_stats(room))
            return
        if event == "teacher:stats-logout":
            binding["stats_authed"] = False
            await send(ws, "teacher:stats-locked", {})
            return
        if event == "teacher:config" and room.status == "waiting":
            duration = safe_int(data.get("duration"), room.duration)
            mode, level = data.get("mode"), data.get("level")
            delay = safe_int(data.get("wrongDelay", room.wrong_delay), room.wrong_delay)
            if duration not in DURATIONS or mode not in MODES or level not in LEVELS or delay not in WRONG_DELAYS:
                await error(ws, "설정값을 다시 확인해 주세요.")
                return
            room.duration, room.mode, room.level, room.wrong_delay = duration, mode, level, delay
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
            settle_targets(room, force=True)
            room.status = "ended"
            room.deadline = None
            room.announcement = "게임이 종료되었어요. 모두 수고했어요!"
            for p in room.players.values():
                p.challenge = None
            save_report(room)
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
                p.cooldown_until = p.last_disrupted = 0.0
                p.challenge = None
                p.shield = 0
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
        if p.challenge:
            if event != "student:challenge":
                await error(ws, "방해 미니게임을 먼저 풀어 주세요.")
                return
            ch = p.challenge
            if data.get("nonce") != ch["nonce"]:
                await error(ws, "미니게임 문제를 다시 확인해 주세요.")
                return
            q = BY_ID[ch["qid"]]
            if q["kind"] == "build":
                indices = data.get("indices")
                if (not isinstance(indices, list) or len(indices) != len(q["parts"]) or
                    not all(type(i) is int and 0 <= i < len(ch["options"]) for i in indices) or
                    len(set(indices)) != len(indices)):
                    await error(ws, "철자 조각을 순서대로 선택해 주세요.")
                    return
                chosen = "".join(ch["options"][i] for i in indices)
            else:
                index = safe_int(data.get("index"))
                if index < 0 or index >= len(ch["options"]):
                    await error(ws, "보기를 선택해 주세요.")
                    return
                chosen = ch["options"][index]
            if chosen == q.get("answer", q["word"]):
                p.challenge = None
                room.announcement = f"🔓 {p.name}님이 방해 미션을 풀고 복귀했어요!"
            else:
                ch["tries"] += 1
                ch["feedback"] = "아쉬워요! 소리를 다시 듣고 도전해 보세요."
            await broadcast(room)
            return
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
                c["wrong"].append(picked if q["kind"] == "build" else idx)
                c["feedback"] = "틀렸어요. 잠시 후 소리를 한 번 더 듣고 재도전해요."
                apply_wrong_cooldown(room, p, "retry")
            else:
                finish_question(p, correct=False, first=False)
                c["feedback"] = "다음 문제로 넘어가요. 정답도 확인해 보세요."
                apply_wrong_cooldown(room, p, "ready")
            await broadcast(room)
            return
        if event == "student:chest":
            if c["phase"] != "chest" or safe_int(data.get("index")) not in {0, 1, 2}:
                await error(ws, "보물상자를 다시 선택해 주세요.")
                return
            kind = choose_reward(room.mode)
            eligible = [x for x in room.players.values() if x.pid != p.pid]
            if kind in TARGETED_KINDS:
                eligible = eligible_targets(room, p, kind)
            if kind in TARGETED_KINDS and eligible:
                c["phase"] = "target"
                c["reward"] = kind
                c["target_until"] = time.time() + TARGET_SECONDS
                c["feedback"] = "5초 안에 친구를 고르세요. 시간이 지나면 무작위로 적용됩니다."
            else:
                if kind in TARGETED_KINDS:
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
            if target not in eligible_targets(room, p, c["reward"]):
                await error(ws, "현재 선택할 수 없는 친구입니다.")
                return
            if time.time() >= c.get("target_until", 0):
                settle_targets(room)
            else:
                apply_target_reward(room, p, target)
            await broadcast(room)
            return
        if event == "student:skip-swap":
            if c["phase"] != "target" or c.get("reward") != "swap":
                await error(ws, "이번에는 사용하지 않기를 선택할 수 없어요.")
                return
            if time.time() >= c.get("target_until", 0):
                settle_targets(room)
            else:
                c.update(phase="ready", reward=None, target_until=0.0,
                         lastReward="🛑 골드 바꾸기를 사용하지 않았어요. (점수 유지)")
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
                for p in room.players.values():
                    c = p.current
                    if c and c["phase"] == "cooldown" and time.time() >= c.get("cooldown_until", 0):
                        c["phase"] = c.get("resume_phase", "retry")
                        c["cooldown_until"] = 0.0
                        p.cooldown_until = 0.0
                settle_targets(room)
                if room.remaining() == 0:
                    settle_targets(room, force=True)
                    room.status = "ended"
                    room.deadline = None
                    room.announcement = "⏰ 시간이 끝났어요. 최종 순위를 확인하세요!"
                    for p in room.players.values():
                        p.challenge = None
                    save_report(room)
                await broadcast(room)
            # 인스턴스 메모리에서 보관 기간은 최대 12시간. 교사 브라우저엔 암호화된 별도 백업 저장.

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
    return web.json_response({"ok": True, "rooms": len(ROOMS), "levels": COUNTS})


async def qr_invite(request: web.Request):
    """방 코드만 담은 학생 입장 QR. 관리자 토큰은 포함하지 않습니다."""
    code = request.match_info["code"]
    if code not in ROOMS:
        raise web.HTTPNotFound(text="방을 찾을 수 없습니다.")
    # Render 프록시에서 https가 http로 바뀌지 않도록 확인합니다.
    forwarded = request.headers.get("X-Forwarded-Proto", "")
    host = request.headers.get("X-Forwarded-Host") or request.host
    scheme = "https" if (forwarded.lower() == "https" or request.secure or host.endswith(".onrender.com")) else "http"
    # Host 헤더는 URL 구성에만 쓰며 URL에 사용자 정보는 포함하지 않습니다.
    if any(c in host for c in "/\\?#@"):
        raise web.HTTPBadRequest(text="호스트 정보가 잘못되었습니다.")
    url = f"{scheme}://{host}/?room={code}"
    qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M,
                       box_size=10, border=3)
    qr.add_data(url)
    qr.make(fit=True)
    svg = qr.make_image(image_factory=SvgPathImage)
    out = BytesIO()
    svg.save(out)
    return web.Response(body=out.getvalue(), content_type="image/svg+xml",
                        headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"})


def make_app():
    app = web.Application(client_max_size=4096)
    app.router.add_get("/", index)
    app.router.add_get("/ws", ws_handler)
    app.router.add_get("/health", health)
    app.router.add_get("/api/qr/{code:[0-9]{6}}.svg", qr_invite)
    app.router.add_static("/static/", ROOT / "public", show_index=False)
    app.on_startup.append(startup)
    app.on_cleanup.append(cleanup)
    return app


if __name__ == "__main__":
    port = safe_int(os.environ.get("PORT", "8000"), 8000)
    web.run_app(make_app(), host="0.0.0.0", port=port)
