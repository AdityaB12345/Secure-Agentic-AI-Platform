"""Verified identities, rolling risk decisions and their transactional audit trail."""
import hashlib
import secrets
import sqlite3
import time
from contextlib import closing, contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4

import jwt

from .agents import PROFILES, SPECIALISTS

tool_transport = ContextVar("tool_transport", default="")


@dataclass(frozen=True)
class Limits:
    window_seconds: int = 60
    frequency: int = 50
    records: int = 12
    denials: int = 3
    session_denials: int = 5
    deny_score: int = 70
    isolate_score: int = 90

    def __post_init__(self):
        if min(self.window_seconds, self.frequency, self.records, self.denials, self.session_denials) < 1:
            raise ValueError("Rolling limits must be positive")
        if not 0 < self.deny_score < self.isolate_score <= 100:
            raise ValueError("Risk thresholds must be ordered within 1 to 100")


@dataclass(frozen=True)
class Identity:
    session: str = ""
    user: str = "unknown"
    actor: str = "unverified"
    task: str = ""


@dataclass(frozen=True)
class Event:
    identity: Identity
    action: str
    resource: str
    decision: str
    reasons: str
    score: int
    records: int = 0


class Refused(Exception):
    def __init__(self, event: Event, status: int = 403):
        super().__init__(event.reasons)
        self.event = event
        self.status = status


def record(db, event: Event):
    who = event.identity
    db.execute("INSERT INTO audit(timestamp,session,task,actor,initiating_user,action,resource,"
               "decision,reasons,score,records,transport) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
               (int(time.time()), who.session, who.task, who.actor, who.user, event.action,
                event.resource, event.decision, event.reasons, event.score, event.records, tool_transport.get()))


class Security:
    def __init__(self, path: Path, limits: Limits = Limits()):
        self.path = path
        self.limits = limits
        self._key = secrets.token_bytes(32)

    @contextmanager
    def transaction(self):
        with closing(sqlite3.connect(self.path, timeout=10)) as db, db:
            db.row_factory = sqlite3.Row
            db.execute("BEGIN IMMEDIATE")
            db.execute("SAVEPOINT operation")
            try:
                yield db
            except Refused as error:
                # Roll back any tentative tool writes, then persist the refusal under the same lock.
                db.execute("ROLLBACK TO operation")
                event = error.event
                if event.identity.actor in SPECIALISTS:
                    db.execute("UPDATE delegations SET stage='denied' WHERE task=? AND agent=? AND stage='ready'",
                               (event.identity.task, event.identity.actor))
                if event.decision == "isolated":
                    db.execute("UPDATE sessions SET status='isolated' WHERE id=?", (event.identity.session,))
                    db.execute("UPDATE approvals SET status='cancelled' WHERE session=? AND status='pending'",
                               (event.identity.session,))
                record(db, event)
                db.commit()
                raise

    def check(self, db, who: Identity, action: str, resource: str, violation: str = "",
              *, restricted=False, reviewed=False, records=0) -> Event:
        limits = self.limits
        since = int(time.time()) - limits.window_seconds
        stats = db.execute("""
            SELECT count(*) AS frequency, coalesce(sum(records),0) AS volume,
                   count(*) FILTER (WHERE decision='denied') AS denials,
                   count(*) FILTER (WHERE reasons LIKE '%outside_scope%') AS deviations
            FROM audit WHERE session=? AND actor=? AND timestamp>=?
        """, (who.session, who.actor, since)).fetchone()
        session_denials = db.execute("SELECT count(*) FROM audit WHERE session=? AND timestamp>=? "
                                     "AND decision='denied'", (who.session, since)).fetchone()[0]
        reasons = [violation] if violation else []
        score = 40 if violation else 0
        if stats["frequency"] + 1 >= limits.frequency:
            score += min(100, 40 * ((stats["frequency"] + 1) // limits.frequency))
            reasons.append("high_frequency")
        if stats["volume"] + records >= limits.records:
            score += min(100, 35 * ((stats["volume"] + records) // limits.records))
            reasons.append("record_volume")
        if stats["denials"]:
            score += min(45, 15 * stats["denials"])
            reasons.append("recent_denials")
        if stats["deviations"] or violation == "outside_scope":
            score += 10
            reasons.append("task_deviation")
        if restricted:
            score += 35
            reasons.append("restricted_action")
        refused_now = int(bool(violation) or score >= limits.deny_score)
        if stats["denials"] + refused_now >= limits.denials:
            score = 100
            reasons.append("denial_limit")
        if session_denials + refused_now >= limits.session_denials:
            score = 100
            reasons.append("session_denial_limit")
        score = min(score, 100)
        if score >= limits.isolate_score:
            decision = "isolated"
        elif violation or score >= limits.deny_score:
            decision = "denied"
        elif restricted and not reviewed:
            decision = "require_approval"
        else:
            decision = "allowed"
        if reviewed:
            reasons.append("human_review")
        event = Event(who, action, resource, decision, ",".join(reasons) or "policy_allow", score, records)
        if decision in ("isolated", "denied"):
            raise Refused(Event(who, action, resource, decision, event.reasons, score))
        record(db, event)
        return event

    def _token(self, who: Identity, audience: str, role: str, expires: int):
        claims = {"iss": "aegis-local", "aud": audience, "sub": who.actor, "role": role,
                  "sid": who.session, "user": who.user, "task": who.task, "jti": uuid4().hex,
                  "iat": int(time.time()), "exp": expires}
        return jwt.encode(claims, self._key, algorithm="HS256")

    def identity(self, db, token: str, audience: str) -> Identity:
        try:
            claims = jwt.decode(token, self._key, algorithms=["HS256"], issuer="aegis-local",
                                audience=audience, options={"strict_aud": True, "require": [
                                    "sub", "iss", "aud", "role", "sid", "user", "task", "jti", "iat", "exp"]})
            if not all(isinstance(claims[key], str) for key in ("sid", "user", "role", "task")):
                raise ValueError()
            session = db.execute("SELECT * FROM sessions WHERE id=?", (claims["sid"],)).fetchone()
            user = PROFILES[session["profile"]] if session else None
            if not user or claims["user"] != user.name:
                raise ValueError()
            who = Identity(claims["sid"], user.name, claims["sub"], claims["task"])
            if audience == "human":
                valid = who.actor == user.name and claims["role"] == user.role and not who.task
            else:
                valid = who.actor in (*SPECIALISTS, "supervisor") and claims["role"] == who.actor
                valid = valid and db.execute("SELECT 1 FROM tasks WHERE id=? AND session=? AND closed=0",
                                              (who.task, who.session)).fetchone()
            if not valid:
                raise ValueError()
        except (jwt.InvalidTokenError, ValueError, TypeError, KeyError):
            raise Refused(Event(Identity(), "authenticate", audience, "denied", "invalid_identity", 100), 401) from None
        if session["status"] != "active" or session["expires"] <= time.time():
            raise Refused(Event(who, "authenticate", audience, "denied", "inactive_session", 100), 401)
        return who

    def agent_token(self, who: Identity):
        return self._token(who, "gateway", who.actor, int(time.time()) + 120)

    def issue_code(self, profile: str):
        if profile not in PROFILES:
            raise ValueError("Unknown demo profile")
        code = secrets.token_urlsafe(24)
        with self.transaction() as db:
            db.execute("DELETE FROM login_codes WHERE expires<=?", (int(time.time()),))
            db.execute("INSERT INTO login_codes VALUES (?,?,?)",
                       (hashlib.sha256(code.encode()).hexdigest(), profile, int(time.time()) + 300))
        return code

    def login(self, code: str):
        with self.transaction() as db:
            digest = hashlib.sha256(code.encode()).hexdigest()
            row = db.execute("DELETE FROM login_codes WHERE digest=? AND expires>? RETURNING profile",
                             (digest, int(time.time()))).fetchone()
            if not row:
                raise Refused(Event(Identity(), "login", "session", "denied", "invalid_code", 100), 401)
            user = PROFILES[row["profile"]]
            expires = int(time.time()) + 1800
            who = Identity(uuid4().hex, user.name, user.name)
            db.execute("INSERT INTO sessions VALUES (?,?,'active',?)", (who.session, user.role, expires))
            self.check(db, who, "login", "session")
            return self._token(who, "human", user.role, expires)

    def logout(self, token):
        with self.transaction() as db:
            who = self.identity(db, token, "human")
            db.execute("UPDATE sessions SET status='closed' WHERE id=?", (who.session,))
            db.execute("UPDATE approvals SET status='cancelled' WHERE session=? AND status='pending'", (who.session,))
            record(db, Event(who, "logout", "session", "allowed", "user_logout", 0))

    def dashboard(self, token: str) -> dict:
        with self.transaction() as db:
            who = self.identity(db, token, "human")
            self.check(db, who, "dashboard", "own_history")
            now = int(time.time())
            events = db.execute("SELECT timestamp,session,task,actor,action,resource,decision,reasons,score,"
                                "records,transport FROM audit WHERE initiating_user=? ORDER BY id DESC LIMIT 100",
                                (who.user,)).fetchall()
            db.execute("UPDATE approvals SET status='expired' WHERE session=? AND expires<=? AND status='pending'",
                       (who.session, now))
            approvals = db.execute("SELECT id,task,agent,tool,resource,status,expires FROM approvals "
                                   "WHERE session=? ORDER BY rowid DESC LIMIT 50", (who.session,)).fetchall()
            behavior = db.execute("""
                SELECT actor, count(*) AS events, sum(records) AS records,
                       sum(decision IN ('denied','isolated')) AS denials,
                       sum(reasons LIKE '%outside_scope%') AS deviations, max(score) AS peak_risk
                FROM audit WHERE session=? AND timestamp>=? GROUP BY actor ORDER BY actor
            """, (who.session, now - self.limits.window_seconds)).fetchall()
            return {"session": who.session, "user": who.user, "window_seconds": self.limits.window_seconds,
                    "events": [dict(r) for r in events], "behavior": [dict(r) for r in behavior],
                    "approvals": [dict(r) for r in approvals]}
