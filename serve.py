import http.server
import base64
import hashlib
import hmac
import json
import os
import socketserver
import subprocess
import sys
import threading
import time
import uuid
from datetime import datetime, timedelta, timezone
from http import cookies
from urllib.parse import parse_qs, quote, urlparse

import requests

from mx_skill_bridge import call_skill
from ai_mock_trader import (
    get_status as get_ai_mock_status,
    run_strategy as run_ai_mock_strategy,
    set_enabled as set_ai_mock_enabled,
    update_decision_config as update_ai_mock_decision_config,
)


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PORT = 8082
UPDATE_SCRIPT = os.path.join(BASE_DIR, "daily_update.py")
LOG_PATH = os.path.join(BASE_DIR, "logs", "intraday_update.log")
AGENT_DASHBOARD_CONFIG_PATH = os.path.join(BASE_DIR, "agent_dashboard_config.json")
APP_UPDATE_CONFIG_PATH = os.path.join(BASE_DIR, "app_update_config.json")
APP_UPDATE_SIGN_PATH = os.environ.get("CHIPMONITOR_SIGN_PATH", "/opt/phonefinder-server/ota/chipmonitor_sign.json")
ANNOUNCEMENT_PATH = os.path.join(BASE_DIR, "announcement.json")
PANEL_CORE_DATA_PATH = os.path.join(BASE_DIR, "panel_core_data.json")
PANEL_SNAPSHOTS_DATA_PATH = os.path.join(BASE_DIR, "panel_snapshots_data.json")
PANEL_DETAIL_KLINES_PATH = os.path.join(BASE_DIR, "panel_detail_klines.json")
AUTH_STORE_PATH = os.path.join(BASE_DIR, "auth_store.json")
AUTH_ADMIN_CONFIG_PATH = os.path.join(BASE_DIR, "auth_admin_config.json")
AUTH_SESSION_COOKIE = "mx_session"
AUTH_SESSION_TTL_SECONDS = 60 * 60 * 24 * 30
TRIAL_DAYS = 7

PUBLIC_EXACT_PATHS = {
    "/login.html",
    "/favicon.ico",
    "/api/auth/register",
    "/api/auth/login",
    "/api/auth/logout",
    "/api/auth/me",
    "/api/app-update-info",
}
PROTECTED_HTML_PATHS = {
    "/",
    "/admin.html",
    "/index.html",
    "/panel.html",
    "/mx.html",
    "/news.html",
    "/morning.html",
}

MX_SKILL_CAPS = {
    "search": {""},
    "data": {""},
    "screen": {""},
    "watchlist": {"", "query", "manage"},
    "mock": {"balance", "positions", "orders", "buy", "sell", "cancel", "post"},
}

status_lock = threading.Lock()
auth_lock = threading.Lock()
update_status = {
    "running": False,
    "last_started": None,
    "last_finished": None,
    "last_success": None,
    "last_message": "not updated",
    "last_output": [],
}
CHINA_TZ = timezone(timedelta(hours=8))
AUTO_UPDATE_SCHEDULE = [
    ("09:15", "preopen_0915"),
    ("09:20", "preopen_0920"),
    ("09:25", "preopen_0925"),
    ("09:31", "open_0931"),
    ("09:35", "open_0935"),
    ("10:00", "open_1000"),
    ("14:30", "pm_1430"),
    ("14:45", "pm_1445"),
    ("15:05", "close_1505"),
]
pending_update_lock = threading.Lock()
pending_update_sessions = []
auto_update_seen = set()


def load_agent_dashboard_settings():
    payload = {}
    if os.path.isfile(AGENT_DASHBOARD_CONFIG_PATH):
        try:
            with open(AGENT_DASHBOARD_CONFIG_PATH, "r", encoding="utf-8") as f:
                payload = json.load(f)
        except Exception:
            payload = {}
    base_url = (
        os.environ.get("AGENT_DASHBOARD_BASE_URL")
        or payload.get("base_url")
        or "http://127.0.0.1:3456"
    ).strip().rstrip("/")
    api_token = (
        os.environ.get("AGENT_DASHBOARD_API_TOKEN")
        or payload.get("api_token")
        or ""
    ).strip()
    public_url = (
        os.environ.get("AGENT_DASHBOARD_PUBLIC_URL")
        or payload.get("public_url")
        or base_url
    ).strip().rstrip("/")
    return {
        "base_url": base_url,
        "api_token": api_token,
        "public_url": public_url,
    }


def dashboard_request(method, path, payload=None, timeout=30):
    settings = load_agent_dashboard_settings()
    headers = {"Content-Type": "application/json; charset=utf-8"}
    if settings["api_token"]:
        headers["Authorization"] = f"Bearer {settings['api_token']}"
    url = f"{settings['base_url']}{path}"
    response = requests.request(method, url, headers=headers, json=payload, timeout=timeout)
    response.raise_for_status()
    data = response.json()
    return data, settings


def flatten_dashboard_agents(raw):
    groups = []
    online = []
    for group_name, items in raw.items():
        if str(group_name).startswith("_") or not isinstance(items, list):
            continue
        group_agents = []
        for item in items:
            if not isinstance(item, dict):
                continue
            agent = {
                "id": item.get("id", ""),
                "name": item.get("name", ""),
                "status": item.get("status", "offline"),
                "host_group": group_name,
                "engine": item.get("engineLabel") or item.get("executable") or "",
                "model": item.get("modelLabel") or "",
                "disabled": bool(item.get("disabled")),
                "disabled_reason": item.get("disabledReason") or item.get("info") or "",
            }
            group_agents.append(agent)
            if not agent["disabled"] and agent["status"] in {"available", "running"}:
                online.append(agent)
        groups.append({"group": group_name, "agents": group_agents})
    return {"groups": groups, "online_agents": online}


class ReusableThreadingTCPServer(socketserver.ThreadingMixIn, socketserver.TCPServer):
    allow_reuse_address = True
    daemon_threads = True


def set_status(**kwargs):
    with status_lock:
        update_status.update(kwargs)


def load_log_tail(limit=30):
    if not os.path.isfile(LOG_PATH):
        return []
    try:
        with open(LOG_PATH, "r", encoding="utf-8", errors="replace") as f:
            lines = [line.rstrip("\n") for line in f.readlines() if line.strip()]
        return lines[-limit:]
    except OSError:
        return []


def get_status():
    with status_lock:
        status = dict(update_status)
    with pending_update_lock:
        status["pending_sessions"] = list(pending_update_sessions)
    status["auto_schedule"] = [{"time": item[0], "session": item[1]} for item in AUTO_UPDATE_SCHEDULE]
    if (not status.get("running")) and (not status.get("last_output")):
        tail = load_log_tail()
        if tail:
            status["last_output"] = tail
            set_status(last_output=tail)
    return status


def start_update_thread(session_label):
    worker = threading.Thread(target=run_manual_update, kwargs={"session_label": session_label}, daemon=True)
    worker.start()
    return worker


def queue_update_session(session_label):
    with pending_update_lock:
        if session_label not in pending_update_sessions:
            pending_update_sessions.append(session_label)


def launch_or_queue_update(session_label):
    if get_status().get("running"):
        queue_update_session(session_label)
        return False
    start_update_thread(session_label)
    return True


def maybe_start_pending_update():
    with pending_update_lock:
        if not pending_update_sessions:
            return
        session_label = pending_update_sessions.pop(0)
    start_update_thread(session_label)


def auto_update_scheduler():
    while True:
        now = datetime.now(CHINA_TZ)
        if now.weekday() < 5:
            current_time = now.strftime("%H:%M")
            current_date = now.strftime("%Y-%m-%d")
            for run_time, session_label in AUTO_UPDATE_SCHEDULE:
                key = f"{current_date} {run_time} {session_label}"
                if current_time == run_time and key not in auto_update_seen:
                    auto_update_seen.add(key)
                    started = launch_or_queue_update(session_label)
                    if not started:
                        set_status(last_message=f"{session_label} queued; waiting for previous update to finish")
        time.sleep(20)


def load_json_file(path, default):
    if not os.path.isfile(path):
        return default
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def save_json_file(path, data):
    temp_path = f"{path}.tmp"
    with open(temp_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(temp_path, path)


def default_announcement():
    return {
        "enabled": True,
        "level": "info",
        "title": "鍒濆鍏憡",
        "body": "閫夎偂浠呬緵鍙傝€冿紝绁濇姇璧勯『鍒╋紒",
        "updated_at": "",
        "updated_by": "",
    }


def load_announcement():
    data = load_json_file(ANNOUNCEMENT_PATH, {})
    if not isinstance(data, dict) or not data:
        data = default_announcement()
    base = default_announcement()
    base.update({k: v for k, v in data.items() if k in base})
    return base


def parse_build_number(value):
    try:
        return int(str(value or "0").strip())
    except Exception:
        return 0


def load_app_update_info(client_build=0, client_version=""):
    config = load_json_file(APP_UPDATE_CONFIG_PATH, {})
    sign = load_json_file(APP_UPDATE_SIGN_PATH, {})
    latest_build = parse_build_number(
        config.get("latest_build")
        or config.get("latestBuild")
        or sign.get("build")
    )
    latest_version = str(
        config.get("latest_version")
        or config.get("latestVersion")
        or sign.get("shortVersion")
        or ""
    )
    version_label = str(
        config.get("version_label")
        or config.get("versionLabel")
        or sign.get("version")
        or latest_version
    )
    min_build = parse_build_number(config.get("min_build") or config.get("minBuild"))
    enabled = bool(config.get("enabled", True))
    prompt_enabled = bool(config.get("prompt_enabled", config.get("promptEnabled", True)))
    force_update = bool(config.get("force_update", config.get("forceUpdate", False)))
    client_build = parse_build_number(client_build)
    available = bool(enabled and prompt_enabled and latest_build and client_build and client_build < latest_build)
    required = bool(
        enabled
        and prompt_enabled
        and client_build
        and (
            (min_build and client_build < min_build)
            or (force_update and available)
        )
    )
    message = str(config.get("message") or "A new version is available. Please update from the configured app source.")
    return {
        "ok": True,
        "enabled": enabled,
        "promptEnabled": prompt_enabled,
        "sourceName": config.get("source_name") or config.get("sourceName") or "Ai Tools",
        "appName": config.get("app_name") or config.get("appName") or sign.get("name") or "Share App",
        "latestVersion": latest_version,
        "latestBuild": latest_build,
        "versionLabel": version_label,
        "minBuild": min_build,
        "forceUpdate": force_update,
        "clientVersion": client_version,
        "clientBuild": client_build,
        "updateAvailable": available,
        "required": required,
        "message": message,
        "downloadHint": config.get("download_hint") or config.get("downloadHint") or "Open the configured app source and install the latest version.",
        "repoUrl": config.get("repo_url") or config.get("repoUrl") or "",
        "plistUrl": sign.get("plist") or config.get("plist_url") or config.get("plistUrl") or "",
        "checkedAt": isoformat(utc_now()),
    }


def utc_now():
    return datetime.now(timezone.utc)


def isoformat(dt):
    return dt.astimezone(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def parse_iso_datetime(value):
    if not value:
        return None
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).astimezone(timezone.utc)
    except Exception:
        return None


def load_auth_store():
    default = {"users": {}, "sessions": {}}
    if not os.path.isfile(AUTH_STORE_PATH):
        return default
    try:
        with open(AUTH_STORE_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            return default
        data.setdefault("users", {})
        data.setdefault("sessions", {})
        return data
    except Exception:
        return default


def save_auth_store(data):
    temp_path = f"{AUTH_STORE_PATH}.tmp"
    with open(temp_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(temp_path, AUTH_STORE_PATH)


def normalize_account(account):
    return (account or "").strip().lower()


def public_user(user):
    expires_at = user.get("expires_at") or ""
    expires_dt = parse_iso_datetime(expires_at)
    now = utc_now()
    expired = bool(expires_dt and expires_dt < now)
    role = user.get("role") or "user"
    return {
        "id": user.get("id"),
        "account": user.get("account"),
        "display_name": user.get("display_name") or user.get("account"),
        "role": role,
        "is_admin": role == "admin",
        "status": user.get("status", "active"),
        "plan": user.get("plan", "trial"),
        "expires_at": expires_at,
        "expired": expired,
        "days_left": max(0, (expires_dt - now).days + 1) if expires_dt else None,
        "bound_device_id": user.get("bound_device_id") or "",
        "bound_device_name": user.get("bound_device_name") or "",
        "created_at": user.get("created_at") or "",
        "last_login_at": user.get("last_login_at") or "",
        "login_count": user.get("login_count", 0),
    }


def make_password_hash(password):
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 200000)
    return "pbkdf2_sha256$200000$%s$%s" % (
        base64.b64encode(salt).decode("ascii"),
        base64.b64encode(digest).decode("ascii"),
    )


def verify_password(password, stored):
    try:
        scheme, iterations, salt_b64, digest_b64 = stored.split("$", 3)
        if scheme != "pbkdf2_sha256":
            return False
        salt = base64.b64decode(salt_b64)
        expected = base64.b64decode(digest_b64)
        actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, int(iterations))
        return hmac.compare_digest(actual, expected)
    except Exception:
        return False


def get_admin_token():
    env_token = (os.environ.get("MX_ADMIN_TOKEN") or "").strip()
    if env_token:
        return env_token
    data = load_json_file(AUTH_ADMIN_CONFIG_PATH, {})
    if isinstance(data, dict):
        return (data.get("admin_token") or "").strip()
    return ""


def is_admin_user(user):
    return bool(user and user.get("role") == "admin")


def run_manual_update(session_label="manual_intraday"):
    set_status(
        running=True,
        last_started=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        last_message=f"姝ｅ湪鎵ц {session_label} 鏇存柊...",
        last_output=[],
    )
    try:
        result = subprocess.run(
            [sys.executable, UPDATE_SCRIPT, "--force-today", "--skip-alert", "--session", session_label],
            cwd=BASE_DIR,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=600,
        )
        output_lines = []
        if result.stdout:
            output_lines.extend([line for line in result.stdout.splitlines() if line.strip()])
        if result.stderr:
            output_lines.extend([f"閿欒: {line}" for line in result.stderr.splitlines() if line.strip()])
        success = result.returncode == 0
        set_status(
            running=False,
            last_finished=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            last_success=success,
            last_message=(f"{session_label} 鏇存柊瀹屾垚" if success else f"{session_label} 鏇存柊澶辫触"),
            last_output=output_lines[-30:],
        )
    except Exception as exc:
        set_status(
            running=False,
            last_finished=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            last_success=False,
            last_message=f"{session_label} 鏇存柊澶辫触: {exc}",
            last_output=[str(exc)],
        )
    finally:
        maybe_start_pending_update()


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=BASE_DIR, **kwargs)

    def guess_type(self, path):
        content_type = super().guess_type(path)
        if not content_type:
            return content_type
        if content_type.startswith("text/"):
            return f"{content_type}; charset=utf-8"
        if content_type in {"application/javascript", "application/json"}:
            return f"{content_type}; charset=utf-8"
        return content_type

    def _write_json(self, payload, status=200):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _head_json(self, payload, status=200):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()

    def _read_json_payload(self):
        content_length = int(self.headers.get("Content-Length", "0") or "0")
        if not content_length:
            return {}
        try:
            return json.loads(self.rfile.read(content_length).decode("utf-8"))
        except Exception:
            return {}

    def _redirect(self, location):
        self.send_response(302)
        self.send_header("Location", location)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def _set_session_cookie(self, token):
        self.send_header(
            "Set-Cookie",
            f"{AUTH_SESSION_COOKIE}={token}; HttpOnly; SameSite=Lax; Path=/; Max-Age={AUTH_SESSION_TTL_SECONDS}",
        )

    def _clear_session_cookie(self):
        self.send_header(
            "Set-Cookie",
            f"{AUTH_SESSION_COOKIE}=; HttpOnly; SameSite=Lax; Path=/; Max-Age=0",
        )

    def _cookie_session_token(self):
        raw = self.headers.get("Cookie", "")
        if not raw:
            return ""
        jar = cookies.SimpleCookie()
        try:
            jar.load(raw)
        except Exception:
            return ""
        morsel = jar.get(AUTH_SESSION_COOKIE)
        return morsel.value if morsel else ""

    def _is_public_path(self, path):
        if path in PUBLIC_EXACT_PATHS:
            return True
        return path.startswith("/.well-known/")

    def _is_protected_request(self, path):
        if self._is_public_path(path):
            return False
        if path.startswith("/api/"):
            return True
        if path in PROTECTED_HTML_PATHS:
            return True
        return False

    def _auth_context(self):
        token = self._cookie_session_token()
        if not token:
            return None, None, "auth_required"
        now = utc_now()
        with auth_lock:
            store = load_auth_store()
            session = store.get("sessions", {}).get(token)
            if not session:
                return None, None, "auth_required"
            expires_at = parse_iso_datetime(session.get("expires_at"))
            if expires_at and expires_at < now:
                store.get("sessions", {}).pop(token, None)
                save_auth_store(store)
                return None, None, "auth_required"
            user = store.get("users", {}).get(session.get("account"))
            if not user:
                return None, None, "auth_required"
            if user.get("status", "active") != "active":
                return user, session, "account_disabled"
            license_expire = parse_iso_datetime(user.get("expires_at"))
            if license_expire and license_expire < now:
                return user, session, "license_expired"
            bound_device = user.get("bound_device_id") or ""
            session_device = session.get("device_id") or ""
            if (not is_admin_user(user)) and bound_device and session_device and bound_device != session_device:
                return user, session, "device_mismatch"
            return user, session, ""

    def _require_auth(self, path):
        user, session, reason = self._auth_context()
        if not reason:
            return user
        if path.startswith("/api/"):
            status = 401 if reason == "auth_required" else 403
            self._write_json({"ok": False, "code": reason, "message": self._auth_message(reason)}, status=status)
        else:
            next_url = self.path.replace("\r", "").replace("\n", "")
            reason_param = "" if reason == "auth_required" else f"&reason={quote(reason)}"
            self._redirect(f"/login.html?next={quote(next_url, safe='')}{reason_param}")
        return None

    def _auth_message(self, reason):
        messages = {
            "auth_required": "Please sign in first.",
            "account_disabled": "This account has been disabled.",
            "license_expired": "The license has expired.",
            "device_mismatch": "This account is bound to another device.",
        }
        return messages.get(reason, "Access denied.")

    def _require_account_admin(self):
        user, session, reason = self._auth_context()
        if reason:
            status = 401 if reason == "auth_required" else 403
            self._write_json({"ok": False, "code": reason, "message": self._auth_message(reason)}, status=status)
            return None
        if not is_admin_user(user):
            self._write_json({"ok": False, "code": "admin_required", "message": "Admin access is required."}, status=403)
            return None
        return user

    def _require_admin(self):
        user, session, reason = self._auth_context()
        if not reason and is_admin_user(user):
            return True
        admin_token = get_admin_token()
        supplied = (self.headers.get("X-Admin-Token") or "").strip()
        if not admin_token:
            self._write_json({"ok": False, "message": "Admin token is not configured"}, status=403)
            return False
        if not hmac.compare_digest(admin_token, supplied):
            self._write_json({"ok": False, "message": "Invalid admin token"}, status=403)
            return False
        return True

    def _handle_auth_register(self, payload):
        account = normalize_account(payload.get("account"))
        password = payload.get("password") or ""
        display_name = (payload.get("displayName") or payload.get("display_name") or account).strip()
        device_id = (payload.get("deviceId") or payload.get("device_id") or "").strip()
        device_name = (payload.get("deviceName") or payload.get("device_name") or "").strip()
        if len(account) < 3 or len(password) < 8:
            self._write_json({"ok": False, "message": "Account must be at least 3 characters and password at least 8 characters."}, status=400)
            return
        if not device_id:
            self._write_json({"ok": False, "message": "缂哄皯璁惧鏍囪瘑"}, status=400)
            return
        now = utc_now()
        expires_at = isoformat(now + timedelta(days=TRIAL_DAYS))
        with auth_lock:
            store = load_auth_store()
            users = store.setdefault("users", {})
            if account in users:
                self._write_json({"ok": False, "message": "Account already exists."}, status=409)
                return
            users[account] = {
                "id": str(uuid.uuid4()),
                "account": account,
                "display_name": display_name,
                "password_hash": make_password_hash(password),
                "role": "user",
                "status": "active",
                "plan": "trial",
                "expires_at": expires_at,
                "bound_device_id": device_id,
                "bound_device_name": device_name,
                "created_at": isoformat(now),
                "updated_at": isoformat(now),
                "last_login_at": isoformat(now),
                "login_count": 1,
            }
            token = uuid.uuid4().hex + uuid.uuid4().hex
            store.setdefault("sessions", {})[token] = {
                "account": account,
                "device_id": device_id,
                "device_name": device_name,
                "created_at": isoformat(now),
                "expires_at": isoformat(now + timedelta(seconds=AUTH_SESSION_TTL_SECONDS)),
            }
            save_auth_store(store)
            user = public_user(users[account])
        body = json.dumps({"ok": True, "user": user}, ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self._set_session_cookie(token)
        self.end_headers()
        self.wfile.write(body)

    def _handle_auth_login(self, payload):
        account = normalize_account(payload.get("account"))
        password = payload.get("password") or ""
        device_id = (payload.get("deviceId") or payload.get("device_id") or "").strip()
        device_name = (payload.get("deviceName") or payload.get("device_name") or "").strip()
        if not account or not password or not device_id:
            self._write_json({"ok": False, "message": "Account, password, and device id are required."}, status=400)
            return
        now = utc_now()
        with auth_lock:
            store = load_auth_store()
            user = store.get("users", {}).get(account)
            if not user or not verify_password(password, user.get("password_hash", "")):
                self._write_json({"ok": False, "message": "Invalid account or password."}, status=401)
                return
            if user.get("status", "active") != "active":
                self._write_json({"ok": False, "message": "This account has been disabled."}, status=403)
                return
            license_expire = parse_iso_datetime(user.get("expires_at"))
            if license_expire and license_expire < now:
                self._write_json({"ok": False, "code": "license_expired", "message": self._auth_message("license_expired")}, status=403)
                return
            admin_user = is_admin_user(user)
            bound_device = user.get("bound_device_id") or ""
            if (not admin_user) and bound_device and bound_device != device_id:
                self._write_json({"ok": False, "message": "This account is bound to another device."}, status=403)
                return
            if (not admin_user) and not bound_device:
                user["bound_device_id"] = device_id
                user["bound_device_name"] = device_name
            user["last_login_at"] = isoformat(now)
            user["login_count"] = int(user.get("login_count") or 0) + 1
            user["updated_at"] = isoformat(now)
            token = uuid.uuid4().hex + uuid.uuid4().hex
            store.setdefault("sessions", {})[token] = {
                "account": account,
                "device_id": device_id,
                "device_name": device_name,
                "created_at": isoformat(now),
                "expires_at": isoformat(now + timedelta(seconds=AUTH_SESSION_TTL_SECONDS)),
            }
            save_auth_store(store)
            safe_user = public_user(user)
        body = json.dumps({"ok": True, "user": safe_user}, ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self._set_session_cookie(token)
        self.end_headers()
        self.wfile.write(body)

    def _handle_auth_logout(self):
        token = self._cookie_session_token()
        if token:
            with auth_lock:
                store = load_auth_store()
                store.get("sessions", {}).pop(token, None)
                save_auth_store(store)
        body = json.dumps({"ok": True}, ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self._clear_session_cookie()
        self.end_headers()
        self.wfile.write(body)

    def _handle_auth_me(self):
        user, session, reason = self._auth_context()
        if reason == "auth_required":
            self._write_json({"ok": False, "authenticated": False, "code": reason})
            return
        if reason:
            self._write_json({
                "ok": False,
                "authenticated": True,
                "code": reason,
                "message": self._auth_message(reason),
                "user": public_user(user) if user else None,
            }, status=403)
            return
        self._write_json({"ok": True, "authenticated": True, "user": public_user(user)})

    def _handle_admin_users(self):
        if not self._require_admin():
            return
        with auth_lock:
            store = load_auth_store()
            session_counts = {}
            for session in store.get("sessions", {}).values():
                account = session.get("account")
                if account:
                    session_counts[account] = session_counts.get(account, 0) + 1
            users = []
            for user in store.get("users", {}).values():
                safe = public_user(user)
                safe["active_sessions"] = session_counts.get(safe.get("account"), 0)
                users.append(safe)
        users.sort(key=lambda item: item.get("created_at") or "", reverse=True)
        self._write_json({"ok": True, "users": users})

    def _handle_admin_create_user(self, payload):
        if not self._require_admin():
            return
        account = normalize_account(payload.get("account"))
        password = payload.get("password") or ""
        display_name = (payload.get("displayName") or payload.get("display_name") or account).strip()
        role = (payload.get("role") or "user").strip().lower()
        plan = (payload.get("plan") or ("internal" if role == "admin" else "trial")).strip()
        status_value = (payload.get("status") or "active").strip()
        expires_at = (payload.get("expires_at") or payload.get("expiresAt") or "").strip()
        if role not in {"user", "admin"}:
            self._write_json({"ok": False, "message": "role must be user or admin."}, status=400)
            return
        if len(account) < 3 or len(password) < 8:
            self._write_json({"ok": False, "message": "Account must be at least 3 characters and password at least 8 characters."}, status=400)
            return
        expires_dt = parse_iso_datetime(expires_at) if expires_at else utc_now() + timedelta(days=3650)
        if not expires_dt:
            self._write_json({"ok": False, "message": "expires_at is invalid."}, status=400)
            return
        now = utc_now()
        with auth_lock:
            store = load_auth_store()
            users = store.setdefault("users", {})
            if account in users:
                self._write_json({"ok": False, "message": "Account already exists."}, status=409)
                return
            users[account] = {
                "id": str(uuid.uuid4()),
                "account": account,
                "display_name": display_name,
                "password_hash": make_password_hash(password),
                "role": role,
                "status": status_value,
                "plan": plan,
                "expires_at": isoformat(expires_dt),
                "bound_device_id": "",
                "bound_device_name": "",
                "created_at": isoformat(now),
                "updated_at": isoformat(now),
                "last_login_at": "",
                "login_count": 0,
            }
            save_auth_store(store)
            safe_user = public_user(users[account])
        self._write_json({"ok": True, "user": safe_user})

    def _handle_admin_update_license(self, payload):
        if not self._require_admin():
            return
        account = normalize_account(payload.get("account"))
        expires_at = (payload.get("expires_at") or payload.get("expiresAt") or "").strip()
        plan = (payload.get("plan") or "").strip()
        status_value = (payload.get("status") or "").strip()
        role = (payload.get("role") or "").strip().lower()
        if role and role not in {"user", "admin"}:
            self._write_json({"ok": False, "message": "role must be user or admin."}, status=400)
            return
        if not account or not parse_iso_datetime(expires_at):
            self._write_json({"ok": False, "message": "account and a valid expires_at are required."}, status=400)
            return
        with auth_lock:
            store = load_auth_store()
            user = store.get("users", {}).get(account)
            if not user:
                self._write_json({"ok": False, "message": "Account does not exist."}, status=404)
                return
            user["expires_at"] = isoformat(parse_iso_datetime(expires_at))
            if plan:
                user["plan"] = plan
            if status_value:
                user["status"] = status_value
            if role:
                user["role"] = role
            user["updated_at"] = isoformat(utc_now())
            save_auth_store(store)
            safe_user = public_user(user)
        self._write_json({"ok": True, "user": safe_user})

    def _handle_admin_reset_device(self, payload):
        if not self._require_admin():
            return
        account = normalize_account(payload.get("account"))
        with auth_lock:
            store = load_auth_store()
            user = store.get("users", {}).get(account)
            if not user:
                self._write_json({"ok": False, "message": "Account does not exist."}, status=404)
                return
            user["bound_device_id"] = ""
            user["bound_device_name"] = ""
            user["updated_at"] = isoformat(utc_now())
            sessions = store.setdefault("sessions", {})
            for token, session in list(sessions.items()):
                if session.get("account") == account:
                    sessions.pop(token, None)
            save_auth_store(store)
            safe_user = public_user(user)
        self._write_json({"ok": True, "user": safe_user})

    def _handle_announcement_get(self):
        user = self._require_auth("/api/announcement")
        if not user:
            return
        self._write_json({"ok": True, "announcement": load_announcement()})

    def _handle_admin_announcement_update(self, payload):
        admin = self._require_account_admin()
        if not admin:
            return
        title = (payload.get("title") or "Announcement").strip()[:60]
        body = (payload.get("body") or "").strip()[:1200]
        level = (payload.get("level") or "info").strip().lower()
        enabled = bool(payload.get("enabled", True))
        if level not in {"info", "success", "warning", "danger"}:
            level = "info"
        if not body:
            self._write_json({"ok": False, "message": "Announcement body cannot be empty."}, status=400)
            return
        data = {
            "enabled": enabled,
            "level": level,
            "title": title or "Announcement",
            "body": body,
            "updated_at": isoformat(utc_now()),
            "updated_by": admin.get("account") or "admin",
        }
        save_json_file(ANNOUNCEMENT_PATH, data)
        self._write_json({"ok": True, "announcement": data})

    def do_HEAD(self):
        parsed = urlparse(self.path)
        query = parse_qs(parsed.query or "")
        if self._is_protected_request(parsed.path) and not self._require_auth(parsed.path):
            return
        if parsed.path == "/api/update-status":
            self._head_json(get_status())
            return
        if parsed.path == "/api/panel-core-data":
            payload = load_json_file(PANEL_CORE_DATA_PATH, {})
            date = (query.get("date") or [""])[0]
            include_trends = (query.get("include_trends") or [""])[0] == "1"
            date_views = payload.get("dateViews", {}) if isinstance(payload, dict) else {}
            base = {
                "allDates": payload.get("allDates", []) if isinstance(payload, dict) else [],
                "alerts": payload.get("alerts", []) if isinstance(payload, dict) else [],
                "stageFocusViews": payload.get("stageFocusViews", {}) if isinstance(payload, dict) else {},
                "miniKlines": payload.get("miniKlines", {}) if isinstance(payload, dict) else {},
            }
            if include_trends:
                base["trends"] = payload.get("trends", {}) if isinstance(payload, dict) else {}
            if date == "all":
                base["dateViews"] = date_views
            elif date:
                base["date"] = date
                base["view"] = date_views.get(date, {"all": [], "historical": [], "today_new": [], "alerts": []})
            else:
                latest = base["allDates"][-1] if base["allDates"] else ""
                base["date"] = latest
                base["view"] = date_views.get(latest, {"all": [], "historical": [], "today_new": [], "alerts": []})
            self._head_json(base)
            return
        if parsed.path == "/api/panel-snapshots":
            date = (query.get("date") or [""])[0]
            payload = load_json_file(PANEL_SNAPSHOTS_DATA_PATH, {})
            self._head_json({"date": date, "snapshots": payload.get(date, {}) if date else {}})
            return
        if parsed.path == "/api/panel-detail-kline":
            code = (query.get("code") or [""])[0]
            payload = load_json_file(PANEL_DETAIL_KLINES_PATH, {})
            self._head_json({"code": code, "bars": payload.get(code, []) if code else []})
            return
        if parsed.path == "/":
            self._redirect("/index.html")
            return
        return super().do_HEAD()

    def do_GET(self):
        parsed = urlparse(self.path)
        query = parse_qs(parsed.query or "")
        if parsed.path == "/api/app-update-info":
            self._write_json(load_app_update_info(
                client_build=(query.get("client_build") or query.get("build") or ["0"])[0],
                client_version=(query.get("client_version") or query.get("version") or [""])[0],
            ))
            return
        if parsed.path == "/api/auth/me":
            self._handle_auth_me()
            return
        if parsed.path == "/api/announcement":
            self._handle_announcement_get()
            return
        if parsed.path == "/api/admin/users":
            self._handle_admin_users()
            return
        if self._is_protected_request(parsed.path) and not self._require_auth(parsed.path):
            return
        if parsed.path == "/api/update-status":
            self._write_json(get_status())
            return
        if parsed.path == "/api/panel-core-data":
            payload = load_json_file(PANEL_CORE_DATA_PATH, {})
            date = (query.get("date") or [""])[0]
            include_trends = (query.get("include_trends") or [""])[0] == "1"
            date_views = payload.get("dateViews", {}) if isinstance(payload, dict) else {}
            base = {
                "allDates": payload.get("allDates", []) if isinstance(payload, dict) else [],
                "alerts": payload.get("alerts", []) if isinstance(payload, dict) else [],
                "stageFocusViews": payload.get("stageFocusViews", {}) if isinstance(payload, dict) else {},
                "miniKlines": payload.get("miniKlines", {}) if isinstance(payload, dict) else {},
            }
            if include_trends:
                base["trends"] = payload.get("trends", {}) if isinstance(payload, dict) else {}
            if date == "all":
                base["dateViews"] = date_views
            elif date:
                base["date"] = date
                base["view"] = date_views.get(date, {"all": [], "historical": [], "today_new": [], "alerts": []})
            else:
                latest = base["allDates"][-1] if base["allDates"] else ""
                base["date"] = latest
                base["view"] = date_views.get(latest, {"all": [], "historical": [], "today_new": [], "alerts": []})
            self._write_json(base)
            return
        if parsed.path == "/api/panel-snapshots":
            date = (query.get("date") or [""])[0]
            payload = load_json_file(PANEL_SNAPSHOTS_DATA_PATH, {})
            self._write_json({"date": date, "snapshots": payload.get(date, {}) if date else {}})
            return
        if parsed.path == "/api/panel-detail-kline":
            code = (query.get("code") or [""])[0]
            payload = load_json_file(PANEL_DETAIL_KLINES_PATH, {})
            self._write_json({"code": code, "bars": payload.get(code, []) if code else []})
            return
        if parsed.path == "/api/ai-mock-status":
            if not self._require_account_admin():
                return
            try:
                self._write_json(get_ai_mock_status())
            except Exception as exc:
                self._write_json({"ok": False, "message": str(exc)}, status=500)
            return
        if parsed.path == "/api/agent-dashboard-snapshot":
            if not self._require_account_admin():
                return
            try:
                data, settings = dashboard_request("GET", "/api/mx-data/snapshot")
                data["dashboardPublicUrl"] = settings["public_url"]
                self._write_json(data)
            except Exception as exc:
                self._write_json({"ok": False, "message": str(exc)}, status=500)
            return
        if parsed.path == "/api/agent-dashboard-agents":
            if not self._require_account_admin():
                return
            try:
                data, settings = dashboard_request("GET", "/api/agents")
                flattened = flatten_dashboard_agents(data)
                flattened["ok"] = True
                flattened["dashboardPublicUrl"] = settings["public_url"]
                self._write_json(flattened)
            except Exception as exc:
                self._write_json({"ok": False, "message": str(exc)}, status=500)
            return
        if parsed.path == "/":
            self._redirect("/index.html")
            return
        return super().do_GET()

    def do_POST(self):
        parsed = urlparse(self.path)
        payload = self._read_json_payload()

        if parsed.path == "/api/auth/register":
            self._handle_auth_register(payload)
            return
        if parsed.path == "/api/auth/login":
            self._handle_auth_login(payload)
            return
        if parsed.path == "/api/auth/logout":
            self._handle_auth_logout()
            return
        if parsed.path == "/api/admin/users/create":
            self._handle_admin_create_user(payload)
            return
        if parsed.path == "/api/admin/users/update-license":
            self._handle_admin_update_license(payload)
            return
        if parsed.path == "/api/admin/users/reset-device":
            self._handle_admin_reset_device(payload)
            return
        if parsed.path == "/api/admin/announcement":
            self._handle_admin_announcement_update(payload)
            return

        if self._is_protected_request(parsed.path) and not self._require_auth(parsed.path):
            return

        if parsed.path not in {"/api/manual-update", "/api/mx-skill", "/api/ai-mock-toggle", "/api/ai-mock-run", "/api/ai-mock-decision-config", "/api/agent-dashboard-roundtable"}:
            self._write_json({"ok": False, "message": "Not found"}, status=404)
            return

        if parsed.path == "/api/mx-skill":
            try:
                skill = (payload.get("skill") or "").strip().lower()
                action = (payload.get("action") or "").strip().lower()
                current_user = self._auth_context()[0]
                if skill in {"mock", "watchlist"} and not is_admin_user(current_user):
                    self._write_json({"ok": False, "code": "admin_required", "message": "Admin access is required."}, status=403)
                    return
                if skill not in MX_SKILL_CAPS:
                    self._write_json({"ok": False, "message": "Unsupported MX skill"}, status=400)
                    return
                if action not in MX_SKILL_CAPS[skill]:
                    self._write_json({"ok": False, "message": "Unsupported MX skill action"}, status=400)
                    return
                result = call_skill(payload)
                self._write_json({"ok": True, "result": result})
            except Exception as exc:
                self._write_json({"ok": False, "message": str(exc)}, status=500)
            return

        if parsed.path == "/api/ai-mock-toggle":
            if not self._require_account_admin():
                return
            try:
                enabled = bool(payload.get("enabled"))
                self._write_json(set_ai_mock_enabled(enabled))
            except Exception as exc:
                self._write_json({"ok": False, "message": str(exc)}, status=500)
            return

        if parsed.path == "/api/ai-mock-run":
            if not self._require_account_admin():
                return
            try:
                result = run_ai_mock_strategy(
                    reason=(payload.get("reason") or "api").strip(),
                    force=bool(payload.get("force")),
                )
                self._write_json(result)
            except Exception as exc:
                self._write_json({"ok": False, "message": str(exc)}, status=500)
            return

        if parsed.path == "/api/ai-mock-decision-config":
            if not self._require_account_admin():
                return
            try:
                config = update_ai_mock_decision_config(payload or {})
                self._write_json({"ok": True, "decisionConfig": config})
            except Exception as exc:
                self._write_json({"ok": False, "message": str(exc)}, status=500)
            return

        if parsed.path == "/api/manual-update":
            if not self._require_account_admin():
                return

        if parsed.path == "/api/agent-dashboard-roundtable":
            if not self._require_account_admin():
                return
            try:
                body = {
                    "agentIds": payload.get("agentIds") or [],
                    "summarizerId": payload.get("summarizerId") or "",
                    "topic": payload.get("topic") or "Stock research roundtable",
                    "question": payload.get("question") or "",
                    "mode": payload.get("mode") or "parallel",
                    "rounds": payload.get("rounds") or 1,
                    "includeSnapshot": bool(payload.get("includeSnapshot", True)),
                }
                data, settings = dashboard_request("POST", "/api/workflow/mx-roundtable", payload=body, timeout=900)
                if isinstance(data, dict):
                    data["dashboardPublicUrl"] = settings["public_url"]
                self._write_json(data)
            except Exception as exc:
                self._write_json({"ok": False, "message": str(exc)}, status=500)
            return

        current = get_status()
        if current["running"]:
            self._write_json({"ok": False, "message": "An update task is already running.", "status": current}, status=409)
            return

        session_label = payload.get("session") or "manual_intraday"
        launch_or_queue_update(session_label)
        self._write_json({"ok": True, "message": f"Started update task: {session_label}", "status": get_status()})


if __name__ == "__main__":
    threading.Thread(target=auto_update_scheduler, daemon=True).start()
    with ReusableThreadingTCPServer(("", PORT), Handler) as httpd:
        print(f"Serving at http://127.0.0.1:{PORT}/index.html")
        httpd.serve_forever()



