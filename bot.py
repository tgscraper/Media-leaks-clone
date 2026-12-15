import asyncio
import html
import io
import json
import logging
import os
import random
import re as _re
import time
from datetime import datetime
from typing import Any, Optional
from urllib.parse import quote

import aiohttp
from aiohttp import web
from google_play_scraper import search as gp_search
from telethon import TelegramClient
from telethon.sessions import StringSession
from telethon.tl.functions.users import GetFullUserRequest
from telegram import (
    Update, InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup,
)
from telegram.constants import ChatAction
from telegram.request import HTTPXRequest
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler,
    ContextTypes, MessageHandler, filters,
)

# ============================================================
# CONFIG (RENDER + UNLIMITED MODE — ALL 15 TOOLS ACTIVE)
# ============================================================
OSINT_BOT_TOKEN = os.getenv("OSINT_BOT_TOKEN", "9208923332:AAGA1AfYqrsx4Rqs4OBRmoMwqNe885yUUSk")
ADMIN_IDS = {6015173605}  # /myid bhej kar apna numeric ID yahan update karein
_env_admins = os.getenv("ADMIN_IDS", "")
for _x in _env_admins.split(","):
    _x = _x.strip()
    if _x.isdigit():
        ADMIN_IDS.add(int(_x))

# API Credentials (Render Environment Variables se bhi override ho sakte hain)
TG_API_ID = int(os.getenv("TG_API_ID", "28046897"))
TG_API_HASH = os.getenv("TG_API_HASH", "8c4c29bab105c5857e1931e9ed7ca9d5")
TG_STRING_SESSION = os.getenv("TG_STRING_SESSION", "")
IMEI_API_KEY = os.getenv("IMEI_API_KEY", "F7a90ee6-b85c-4aa9-850a-1e38c9f8a348")
ABSTRACT_PHONE_KEY = os.getenv("ABSTRACT_PHONE_KEY", "91bda281c6e54feca437f39c4a522f03")
ABSTRACT_IP_KEY = os.getenv("ABSTRACT_IP_KEY", "2f7c16d487554be2a275e4e2e16925ea")
RAPIDAPI_KEY = os.getenv("RAPIDAPI_KEY", "e95d852b55msh9b5a5f0eb96ea94p14a848jsnf68aef8584db")

GST_RAPID_HOST = "gst-verification-api-get-profile-returns-data.p.rapidapi.com"
RC_RAPID_HOST = "vehicle-rc-information.p.rapidapi.com"

OWNER = "@AfzalNexus"
DEV_HANDLE = "@AfzalNexus"
CONTACT_LINK = "https://t.me/AfzalNexus"
REQUIRED_CHANNEL_LINK = None
REQUIRED_CHANNEL_ID = None
REQUIRED_GROUP_LINK = None
REQUIRED_GROUP_ID = None

DATA_FILE = "bot_data.json"
TOOL_COST = 0              # Unlimited Free Searches
NEW_USER_CREDITS = 999999  # Unlimited Starting Credits
REFERRAL_REWARD = 5
DAILY_MIN = 1
DAILY_MAX = 10
DAILY_COOLDOWN = 86400
STREAK_TARGET = 7
STREAK_BONUS = 15
SEARCH_COOLDOWN = 0        # No wait time
AI_CHAT_COOLDOWN = 0
FIRST_CLONE_VIP_DAYS = 1

MAIN_BOT_ID = None
LOCAL_PORT = int(os.getenv("PORT", "8000"))

# ============================================================
# APIS (ALL 15 TOOLS CONFIGURED)
# ============================================================
APIS = {
    "ip":         {"title": "IP INFO",           "url": f"http://127.0.0.1:{LOCAL_PORT}/ip?ip={{}}"},
    "pincode":    {"title": "PIN CODE INFO",     "url": "https://api.postalpincode.in/pincode/{}"},
    "postoffice": {"title": "POST OFFICE INFO",  "url": "https://api.postalpincode.in/postoffice/{}"},
    "country":    {"title": "COUNTRY INFO",      "url": "http://universities.hipolabs.com/search?country={}"},
    "query":      {"title": "NUMBER INFO",       "url": f"http://127.0.0.1:{LOCAL_PORT}/phone?num={{}}"},
    "tg1":        {"title": "TELEGRAM INFO 1",   "url": f"http://127.0.0.1:{LOCAL_PORT}/tg?user={{}}"},
    "tg2":        {"title": "TELEGRAM INFO 2",   "url": f"http://127.0.0.1:{LOCAL_PORT}/tg?user={{}}"},
    "vehicle":    {"title": "VEHICLE INFO",      "url": f"http://127.0.0.1:{LOCAL_PORT}/vehicle?rc={{}}"},
    "ifsc":       {"title": "IFSC INFO",         "url": "https://ifsc.razorpay.com/{}"},
    "playstore":  {"title": "PLAY STORE SEARCH", "url": f"http://127.0.0.1:{LOCAL_PORT}/playstore?q={{}}"},
    "weather":    {"title": "WEATHER INFO",      "url": "https://wttr.in/{}?format=j1"},
    "instagram":  {"title": "INSTAGRAM INFO",    "url": f"http://127.0.0.1:{LOCAL_PORT}/insta?user={{}}"},
    "gst":        {"title": "GST INFO",          "url": f"http://127.0.0.1:{LOCAL_PORT}/gst?gstin={{}}"},
    "imei":       {"title": "IMEI INFO",         "url": f"http://127.0.0.1:{LOCAL_PORT}/imei?imei={{}}"},
}
AI_GF_TITLE = "AI ASSISTANT"
AI_GF_URL = "https://text.pollinations.ai/{}"

logging.basicConfig(format="%(asctime)s | %(levelname)s | %(name)s | %(message)s", level=logging.INFO)
log = logging.getLogger("osint-bot")

MAX_USER_INPUT = 1000
MAX_API_RESPONSE = 2_000_000
SAVE_LOCK = asyncio.Lock()

def _bounded_text(value: str, limit: int = MAX_USER_INPUT) -> str:
    value = (value or "").strip()
    return value[:limit]

async def safe_save_data():
    async with SAVE_LOCK:
        await asyncio.to_thread(_save_data)

def validate_user_input(value: str) -> str:
    value = _bounded_text(value)
    if not value:
        raise ValueError("Input cannot be empty.")
    return value


# ============================================================
# BUILT-IN RENDER WEB SERVER & ADAPTER HANDLERS
# ============================================================
tg_client = None

async def local_health(request):
    return web.Response(text="OSINT Bot & All 15 APIs Active!")

async def local_ip_handler(request):
    ip_q = request.query.get("ip", "").strip()
    if not ip_q:
        return web.json_response({"error": "IP required"})
    try:
        async with aiohttp.ClientSession() as s:
            async with s.get(f"https://ipinfo.io/{ip_q}/json", timeout=10) as r:
                if r.status == 200:
                    return web.json_response(await r.json())
            if ABSTRACT_IP_KEY:
                async with s.get(f"https://ipgeolocation.abstractapi.com/v1/?api_key={ABSTRACT_IP_KEY}&ip_address={ip_q}", timeout=10) as r2:
                    d = await r2.json()
                    return web.json_response({
                        "ip": d.get("ip_address"),
                        "city": d.get("city"),
                        "region": d.get("region"),
                        "country": d.get("country"),
                        "postal": d.get("postal_code"),
                        "timezone": (d.get("timezone") or {}).get("name"),
                        "org": (d.get("connection") or {}).get("isp_name"),
                        "loc": f"{d.get('latitude')},{d.get('longitude')}" if d.get("latitude") else None
                    })
    except Exception as e:
        return web.json_response({"error": str(e)})

async def local_phone_handler(request):
    num = "".join(c for c in request.query.get("num", "") if c.isdigit())
    if len(num) == 10:
        num = "91" + num
    if not num:
        return web.json_response({"error": "Invalid number"})
    try:
        url = f"https://phonevalidation.abstractapi.com/v1/?api_key={ABSTRACT_PHONE_KEY}&phone={num}"
        async with aiohttp.ClientSession() as s:
            async with s.get(url, timeout=15) as r:
                d = await r.json()
                if not d.get("valid"):
                    return web.json_response({"success": False, "msg": "Invalid or inactive number"})
                country = (d.get("country") or {}).get("name", "")
                loc = d.get("location", "")
                carrier = d.get("carrier", "")
                line_type = d.get("type", "")
                return web.json_response({
                    "result": {
                        "Main_Records": [{
                            "name": f"Valid ({line_type.title()})" if line_type else "Valid Number",
                            "mobile": d.get("format", {}).get("international", num),
                            "circle": f"{loc}, {country}".strip(", "),
                            "alt": carrier or "Unknown Operator"
                        }]
                    }
                })
    except Exception as e:
        return web.json_response({"error": str(e)})

async def local_tg_handler(request):
    global tg_client
    user_q = request.query.get("user", "").strip()
    if not user_q or not tg_client:
        return web.json_response({"success": False, "msg": "Username missing or Telethon session not set"})
    try:
        entity = await tg_client.get_entity(int(user_q) if user_q.isdigit() else user_q)
        full = await tg_client(GetFullUserRequest(entity))
        u = full.users[0]
        bio = getattr(full.full_user, "about", "")
        return web.json_response({
            "success": True,
            "result": {
                "username": getattr(u, "username", None),
                "user_id": u.id,
                "phone": getattr(u, "phone", None),
                "msg": "Found",
            },
            "data": {
                "profile": {
                    "name": f"{getattr(u, 'first_name', '') or ''} {getattr(u, 'last_name', '') or ''}".strip(),
                    "bio": bio,
                    "verified": bool(getattr(u, "verified", False)),
                    "premium": bool(getattr(u, "premium", False)),
                    "has_photo": bool(getattr(u, "photo", None)),
                    "profile_type": "Bot" if getattr(u, "bot", False) else "User",
                },
                "activity": {"online_status": str(type(getattr(u, "status", "")).__name__)},
                "contacts": {"telegram_link": f"https://t.me/{u.username}" if getattr(u, "username", None) else ""},
            },
        })
    except Exception as e:
        return web.json_response({"success": False, "msg": str(e)})

async def local_playstore_handler(request):
    q = request.query.get("q", "").strip()
    if not q:
        return web.json_response({"data": {"total": 0, "apps": []}})
    try:
        results = await asyncio.to_thread(gp_search, q, n_hits=5, lang="en", country="in")
        apps = [{
            "name": r.get("title"),
            "developer": r.get("developer"),
            "package": r.get("appId"),
            "rating": r.get("score"),
            "downloads": r.get("installs"),
            "size": 0,
            "malware_rank": "TRUSTED",
            "version": "Latest",
        } for r in results]
        return web.json_response({"query": q, "data": {"total": len(apps), "apps": apps}})
    except Exception as e:
        return web.json_response({"error": str(e)})

async def local_imei_handler(request):
    imei_num = request.query.get("imei", "").strip()
    if not imei_num:
        return web.json_response({"error": "IMEI required"})
    try:
        api_url = f"https://dash.imei.info/api/check/0/?API_KEY={IMEI_API_KEY}&imei={imei_num}"
        async with aiohttp.ClientSession() as s:
            async with s.get(api_url, timeout=20) as r:
                return web.json_response(await r.json())
    except Exception as e:
        return web.json_response({"error": str(e)})

async def local_insta_handler(request):
    username = request.query.get("user", "").strip().lstrip("@")
    if not username:
        return web.json_response({"error": "Username required"})
    url = f"https://www.instagram.com/api/v1/users/web_profile_info/?username={username}"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        "x-ig-app-id": "936619743392459",
        "Accept": "*/*",
        "Referer": f"https://www.instagram.com/{username}/",
    }
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url, headers=headers, timeout=15) as resp:
                if resp.status == 404:
                    return web.json_response({"error": "Instagram user not found"})
                if resp.status != 200:
                    return web.json_response({"error": f"Instagram rate-limited/blocked server IP (HTTP {resp.status})"})
                raw = await resp.json()
                user_data = ((raw.get("data") or {}).get("user")) or {}
                if not user_data:
                    return web.json_response({"error": "Profile data empty"})
                edges = ((user_data.get("edge_owner_to_timeline_media") or {}).get("edges")) or []
                posts = [{
                    "is_video": bool((e.get("node") or {}).get("is_video")),
                    "likes": ((e.get("node") or {}).get("edge_liked_by") or {}).get("count", 0),
                    "comments": ((e.get("node") or {}).get("edge_media_to_comment") or {}).get("count", 0),
                } for e in edges[:6]]
                return web.json_response({
                    "username": user_data.get("username"),
                    "full_name": user_data.get("full_name"),
                    "followers": (user_data.get("edge_followed_by") or {}).get("count", 0),
                    "following": (user_data.get("edge_follow") or {}).get("count", 0),
                    "post_count": (user_data.get("edge_owner_to_timeline_media") or {}).get("count", 0),
                    "is_verified": bool(user_data.get("is_verified")),
                    "is_private": bool(user_data.get("is_private")),
                    "bio": user_data.get("biography"),
                    "profile_pic": user_data.get("profile_pic_url_hd") or user_data.get("profile_pic_url"),
                    "posts": posts,
                })
    except Exception as e:
        return web.json_response({"error": str(e)})

async def local_gst_handler(request):
    gstin = request.query.get("gstin", "").strip().upper()
    if not gstin:
        return web.json_response({"error": "GSTIN required"})
    url = f"https://{GST_RAPID_HOST}/v1/gstin/{gstin}/details"
    headers = {"x-rapidapi-key": RAPIDAPI_KEY, "x-rapidapi-host": GST_RAPID_HOST}
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url, headers=headers, timeout=15) as resp:
                raw = await resp.json()
                d = raw.get("data") if isinstance(raw.get("data"), dict) else raw
                if not d or not d.get("gstin"):
                    return web.json_response(raw)
                def map_addr(a_obj):
                    addr = (a_obj or {}).get("address") or {}
                    return {"addr": {
                        "bno": addr.get("door_num", ""), "flno": addr.get("floor_num", ""),
                        "bnm": addr.get("building_name", ""), "st": addr.get("street", ""),
                        "loc": addr.get("location", ""), "dst": addr.get("district", ""),
                        "stcd": addr.get("state", ""), "pncd": addr.get("pin_code", ""),
                    }}
                mapped = {
                    "gstin": d.get("gstin"), "lgnm": d.get("legal_name"),
                    "tradeNam": d.get("trade_name"), "sts": d.get("status"),
                    "ctb": d.get("business_constitution"), "dty": d.get("type"),
                    "rgdt": d.get("registration_date"), "stj": d.get("state_jurisdiction"),
                    "ctj": d.get("centre_jurisdiction"),
                    "pradr": map_addr(d.get("place_of_business_principal")),
                    "adadr": [map_addr(x) for x in (d.get("place_of_business_additional") or [])],
                    "nba": d.get("business_activity_nature") or [],
                }
                return web.json_response({"mastersindia": {"data": [mapped]}})
    except Exception as e:
        return web.json_response({"error": str(e)})

async def local_vehicle_handler(request):
    rc = request.query.get("rc", "").strip().upper().replace(" ", "")
    if not rc:
        return web.json_response({"error": "RC number required"})
    headers = {"x-rapidapi-key": RAPIDAPI_KEY, "x-rapidapi-host": RC_RAPID_HOST}
    # Try common RapidAPI RC endpoints
    endpoints = [
        f"https://{RC_RAPID_HOST}/v1/rc/{rc}",
        f"https://{RC_RAPID_HOST}/api/v1/vehicle/{rc}",
        f"https://{RC_RAPID_HOST}/vehicle/{rc}",
    ]
    try:
        async with aiohttp.ClientSession() as session:
            last_raw = {}
            for ep in endpoints:
                async with session.get(ep, headers=headers, timeout=15) as resp:
                    if resp.status == 404:
                        continue
                    raw = await resp.json()
                    last_raw = raw
                    d = raw.get("data") if isinstance(raw.get("data"), dict) else raw
                    if isinstance(d, dict) and any(k in d for k in ("owner_name", "Owner Name", "maker_model", "fuel_type", "registration_date")):
                        return web.json_response({
                            "rc": rc,
                            "details": {
                                "Owner Name": d.get("owner_name") or d.get("Owner Name"),
                                "Maker Model": d.get("maker_model") or d.get("Maker Model") or d.get("model"),
                                "Model Name": d.get("maker_name") or d.get("Model Name") or d.get("manufacturer"),
                                "Vehicle Class": d.get("vehicle_class") or d.get("Vehicle Class"),
                                "Fuel Type": d.get("fuel_type") or d.get("Fuel Type"),
                                "Registration Date": d.get("registration_date") or d.get("Registration Date"),
                                "Fitness Upto": d.get("fitness_upto") or d.get("Fitness Upto"),
                                "Insurance Company": d.get("insurance_company") or d.get("Insurance Company"),
                                "Insurance Expiry": d.get("insurance_upto") or d.get("Insurance Expiry"),
                                "PUC Upto": d.get("puc_upto") or d.get("PUC Upto"),
                                "Registered RTO": d.get("rto") or d.get("Registered RTO"),
                            }
                        })
            return web.json_response(last_raw or {"error": "No RC record found"})
    except Exception as e:
        return web.json_response({"error": str(e)})

async def start_internal_server():
    global tg_client
    if TG_API_ID and TG_API_HASH and TG_STRING_SESSION:
        try:
            tg_client = TelegramClient(StringSession(TG_STRING_SESSION), TG_API_ID, TG_API_HASH)
            await tg_client.start()
            log.info("✅ Telethon Client Connected for TG1/TG2!")
        except Exception as e:
            log.error("❌ Telethon Start Failed: %s", e)

    app = web.Application()
    app.router.add_get("/", local_health)
    app.router.add_get("/ip", local_ip_handler)
    app.router.add_get("/phone", local_phone_handler)
    app.router.add_get("/tg", local_tg_handler)
    app.router.add_get("/playstore", local_playstore_handler)
    app.router.add_get("/imei", local_imei_handler)
    app.router.add_get("/insta", local_insta_handler)
    app.router.add_get("/gst", local_gst_handler)
    app.router.add_get("/vehicle", local_vehicle_handler)

    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", LOCAL_PORT)
    await site.start()
    log.info("🌐 Built-in API & Render Web Server active on port %s", LOCAL_PORT)


# ============================================================
# DATA
# ============================================================
def _migrate_clones(old):
    new = {}
    if not isinstance(old, dict): return new
    for k, v in old.items():
        if not isinstance(v, dict): continue
        bu = v.get("bot_username")
        if bu:
            v["owner_id"] = k
            new[bu] = v
        else:
            new[k] = v
    return new

def _load_data():
    if os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE, "r", encoding="utf-8") as f:
                d = json.load(f)
                d.setdefault("users", {}); d.setdefault("codes", {})
                d["clones"] = _migrate_clones(d.get("clones", {}))
                d.setdefault("maintenance", False)
                return d
        except Exception: log.exception("Load failed")
    return {"users": {}, "codes": {}, "clones": {}, "maintenance": False}

def _save_data():
    try:
        with open(DATA_FILE, "w", encoding="utf-8") as f:
            json.dump(DATA, f, indent=2, ensure_ascii=False)
    except Exception: log.exception("Save failed")

DATA = _load_data()

def get_user(user_id) -> dict:
    uid = str(user_id)
    if uid not in DATA["users"]:
        DATA["users"][uid] = {
            "credits": NEW_USER_CREDITS, "joined": time.time(),
            "last_daily": 0, "daily_streak": 0, "last_search": 0, "last_ai": 0,
            "referred_by": None, "referral_count": 0,
            "vip_until": 0, "name": "", "username": "", "banned": False,
            "source_bot": "main", "had_first_clone": False, "clones_count": 0,
            "total_searches": 0,
        }
        _save_data()
    u = DATA["users"][uid]
    u.setdefault("had_first_clone", False); u.setdefault("clones_count", 0)
    u.setdefault("total_searches", 0)
    return u

def is_vip(uid) -> bool:
    u = DATA["users"].get(str(uid))
    return bool(u and u.get("vip_until", 0) > time.time())

def is_banned(uid) -> bool:
    u = DATA["users"].get(str(uid))
    return bool(u and u.get("banned", False))

# ============================================================
# HELPERS & FORMATTERS
# ============================================================
def _esc(v) -> str:
    if v is None or v == "": return "—"
    return html.escape(str(v))

def _num(v) -> str:
    try: return f"{int(v):,}"
    except Exception: return _esc(v)

def _clean_tg(x) -> str:
    if not isinstance(x, str): return x
    s = x.strip()
    while s.startswith("=") or s.startswith("@"):
        s = s[1:].strip()
    return s

def clean_input(tool_key: str, value: str) -> str:
    v = value.strip()
    if tool_key in ("tg1", "tg2", "instagram"):
        if v.startswith("@"): v = v[1:]
    if tool_key in ("vehicle", "ifsc", "gst", "imei"):
        v = v.upper()
    if tool_key in ("imei", "pincode"):
        v = "".join(ch for ch in v if ch.isdigit())
    return v

def build_url(template: str, query: str) -> str:
    base = template.format(quote(query.strip(), safe=""))
    sep = "&" if "?" in base else "?"
    return f"{base}{sep}_={int(time.time() * 1000)}"

def raw_output(data: Any) -> str:
    if isinstance(data, (dict, list)): return json.dumps(data, ensure_ascii=False, indent=2)
    return str(data)

def clean_ai_reply(data: Any) -> str:
    if isinstance(data, dict):
        for k in ("reply", "response", "message", "answer", "text", "result"):
            if k in data and isinstance(data[k], str): return data[k]
        return raw_output(data)
    if isinstance(data, str): return data
    return raw_output(data)

def format_ip(d):
    if not isinstance(d, dict): return f"<pre>{html.escape(str(d))}</pre>"
    L = ["🌐 <b>IP INFORMATION</b>", ""]
    for k, lbl in (("ip","🔢 IP"),("hostname","🖥 Hostname"),("city","🏙 City"),
                   ("region","🗺 Region"),("country","🌍 Country"),("postal","📮 Postal"),
                   ("timezone","🕒 Timezone"),("org","🏢 Org")):
        if d.get(k): L.append(f"{lbl}: {_esc(d[k])}")
    if d.get("loc"):
        L.append(f"📍 Location: {_esc(d['loc'])}")
        L.append(f"🗺 <a href=\"https://www.google.com/maps?q={_esc(d['loc'])}\">Open in Maps</a>")
    return "\n".join(L)

def format_pincode(d):
    if isinstance(d, list) and d: first = d[0] if isinstance(d[0], dict) else {}
    elif isinstance(d, dict): first = d
    else: return f"<pre>{html.escape(str(d))}</pre>"
    msg = first.get("Message", ""); pos = first.get("PostOffice") or []
    L = ["📍 <b>POSTAL INFORMATION</b>", ""]
    if msg: L.append(f"📊 {_esc(msg)}"); L.append("")
    for i, p in enumerate(pos, 1):
        if not isinstance(p, dict): continue
        L.append(f"{i}. <b>{_esc(p.get('Name'))}</b>\n   🏢 {_esc(p.get('District'))}, {_esc(p.get('State'))}\n   📮 {_esc(p.get('Pincode'))} • 📬 {_esc(p.get('DeliveryStatus'))}\n   🏛 {_esc(p.get('BranchType'))}")
    return "\n".join(L)

def format_country(d):
    if not isinstance(d, list) or not d: return f"<pre>{html.escape(str(d))}</pre>"
    country = d[0].get("country", "?") if isinstance(d[0], dict) else "?"
    L = [f"🏫 <b>UNIVERSITIES — {_esc(country)}</b>", "", f"📊 Total: <b>{len(d)}</b>", ""]
    for i, u in enumerate(d[:30], 1):
        if not isinstance(u, dict): continue
        web_p = u.get("web_pages") or []
        link = f"\n   🔗 <a href=\"{_esc(web_p[0])}\">Visit</a>" if web_p else ""
        L.append(f"{i}. <b>{_esc(u.get('name'))}</b>{link}")
    return "\n".join(L)

def format_instagram(d):
    if not isinstance(d, dict): return f"<pre>{html.escape(str(d))}</pre>"
    L = ["📸 <b>INSTAGRAM PROFILE</b>", ""]
    if d.get("username"): L.append(f"👤 <b>@{_esc(_clean_tg(d['username']))}</b>")
    if d.get("full_name"): L.append(f"📛 <b>Name:</b> {_esc(d['full_name'])}")
    L.append("")
    if "followers" in d: L.append(f"👥 <b>Followers:</b> {_num(d.get('followers'))}")
    if "following" in d: L.append(f"➡️ <b>Following:</b> {_num(d.get('following'))}")
    if "post_count" in d: L.append(f"📝 <b>Posts:</b> {_num(d.get('post_count'))}")
    L.append("")
    L.append(f"✅ Verified: {'Yes' if d.get('is_verified') else 'No'} • 🔒 Private: {'Yes' if d.get('is_private') else 'No'}")
    bio = d.get("bio") or d.get("biography")
    if bio: L.append(""); L.append(f"📄 <b>Bio:</b>\n<i>{_esc(bio)}</i>")
    if d.get("profile_pic"): L.append(""); L.append(f"🖼 <a href=\"{_esc(d['profile_pic'])}\">Profile Picture</a>")
    posts = d.get("posts") or []
    if posts:
        L.append(""); L.append(f"<b>📷 Recent Posts ({len(posts)})</b>")
        for i, p in enumerate(posts, 1):
            if isinstance(p, dict):
                kind = "🎥" if p.get("is_video") else "🖼"
                L.append(f"  {i}. {kind} ❤ {_num(p.get('likes'))} • 💬 {_num(p.get('comments'))}")
    return "\n".join(L)

def format_weather(d):
    if not isinstance(d, dict): return f"<pre>{html.escape(str(d))}</pre>"
    city = d.get("city", "?"); data = d.get("data") or d
    def val(x):
        if isinstance(x, list) and x and isinstance(x[0], dict): return x[0].get("value", "?")
        return x
    cc_l = data.get("current_condition") or []
    cc = cc_l[0] if cc_l and isinstance(cc_l[0], dict) else {}
    na_l = data.get("nearest_area") or []
    na = na_l[0] if na_l and isinstance(na_l[0], dict) else {}
    L = [f"🌤 <b>WEATHER</b>", ""]
    area = val(na.get("areaName")); region = val(na.get("region")); country = val(na.get("country"))
    if area or region or country: L.append(f"📍 {_esc(area)}, {_esc(region)}, {_esc(country)}"); L.append("")
    if cc:
        for k, lbl in (("temp_C","🌡 Temp"),("FeelsLikeC","🤗 Feels"),("humidity","💧 Humidity"),
                       ("windspeedKmph","💨 Wind"),("winddir16Point","🧭 Dir"),
                       ("uvIndex","🔆 UV"),("visibility","👁 Vis"),("pressure","🌡 Pressure")):
            if cc.get(k) not in (None, ""): L.append(f"{lbl}: <b>{_esc(cc.get(k))}</b>")
        L.append(f"☁ Condition: {_esc(val(cc.get('weatherDesc')))}")
    L.append(""); L.append("<b>📅 Forecast</b>")
    for w in (data.get("weather") or []):
        if isinstance(w, dict):
            L.append(f"  📆 {_esc(w.get('date'))}: <b>{_esc(w.get('maxtempC'))}°C</b> / {_esc(w.get('mintempC'))}°C")
    return "\n".join(L)

def format_playstore(d):
    if not isinstance(d, dict): return f"<pre>{html.escape(str(d))}</pre>"
    q = d.get("query", "?"); data = d.get("data") or {}
    apps = data.get("apps") or []; total = data.get("total", len(apps))
    L = [f"🛒 <b>PLAY STORE — {_esc(q)}</b>", "", f"📊 Total: <b>{_num(total)}</b>", ""]
    for i, app_item in enumerate(apps, 1):
        if not isinstance(app_item, dict): continue
        dl = app_item.get("downloads") or "?"
        L.append(f"<b>{i}. {_esc(app_item.get('name'))}</b>\n   👤 {_esc(app_item.get('developer'))}\n   📦 <code>{_esc(app_item.get('package'))}</code>\n   ⭐ {_esc(app_item.get('rating'))} • ⬇ {_esc(dl)}")
    return "\n".join(L)

def format_imei(d):
    if not isinstance(d, dict): return f"<pre>{html.escape(str(d))}</pre>"
    root = d.get("result") if isinstance(d.get("result"), dict) else d
    h = root.get("header") or {}; items = root.get("items") or []
    L = ["📟 <b>IMEI INFORMATION</b>", ""]
    if h.get("brand") or h.get("model"): L.append(f"📱 <b>{_esc(h.get('brand'))} {_esc(h.get('model'))}</b>")
    if h.get("imei"): L.append(f"🔢 <b>IMEI:</b> <code>{_esc(h['imei'])}</code>")
    if h.get("photo"): L.append(f"🖼 <a href=\"{_esc(h['photo'])}\">Device Photo</a>")
    L.append("")
    def render(arr):
        for it in arr:
            if not isinstance(it, dict): continue
            role = it.get("role", "item"); t = it.get("title", ""); c = it.get("content", "")
            if role == "header": L.append(f"<b>▸ {_esc(t)}</b>")
            elif role == "item": L.append(f"   • <b>{_esc(t)}:</b> {_esc(c)}")
            elif role == "button" and isinstance(c, str) and c.startswith(("http", "mailto")):
                L.append(f"   🔗 <a href=\"{_esc(c)}\">{_esc(t)}</a>")
            elif role == "group": render(it.get("items") or [])
    render(items)
    return "\n".join(L)

def format_ifsc(d):
    if not isinstance(d, dict): return f"<pre>{html.escape(str(d))}</pre>"
    dd = d.get("data") if isinstance(d.get("data"), dict) else d
    L = ["🏦 <b>IFSC INFORMATION</b>", ""]
    for k, lbl in (("BANK","🏦 Bank"),("BRANCH","🌿 Branch"),("IFSC","🔢 IFSC"),
                   ("MICR","🔢 MICR"),("ADDRESS","📍 Address"),("CENTRE","🏙 Centre"),
                   ("CITY","🏙 City"),("DISTRICT","🗺 District"),("STATE","🗺 State"),
                   ("CONTACT","📞 Contact"),("SWIFT","🌐 SWIFT")):
        if k in dd and dd[k] not in (None, "", "NA"): L.append(f"{lbl}: {_esc(dd[k])}")
    L.append(""); L.append("<b>💳 Services:</b>")
    for k, lbl in (("UPI","UPI"),("NEFT","NEFT"),("RTGS","RTGS"),("IMPS","IMPS")):
        if k in dd: L.append(f"   {'✅' if dd[k] else '❌'} {lbl}")
    return "\n".join(L)

def format_gst(d):
    if not isinstance(d, dict): return f"<pre>{html.escape(str(d))}</pre>"
    L = ["🧾 <b>GST INFORMATION</b>", ""]
    mi = d.get("mastersindia") or {}; arr = mi.get("data") if isinstance(mi, dict) else None
    if isinstance(arr, list) and arr:
        for idx, r in enumerate(arr, 1):
            if not isinstance(r, dict): continue
            g = r.get
            for k, lbl in (("gstin","🔢 GSTIN"),("lgnm","🏢 Legal Name"),("tradeNam","🏷 Trade Name"),
                           ("sts","✅ Status"),("ctb","👤 Type"),("dty","📋 Dealer Type"),
                           ("rgdt","📅 Registered"),("stj","⚖️ State Juris"),("ctj","⚖️ Centre Juris")):
                if g(k) not in (None, "", "NA"): L.append(f"{lbl}: {_esc(g(k))}")
            pradr = g("pradr")
            if isinstance(pradr, dict):
                addr = pradr.get("addr") or {}
                parts = [str(addr.get(k) or "") for k in ("bno","flno","bnm","st","loc","dst","stcd","pncd")]
                parts = [p for p in parts if p]
                if parts:
                    L.append(""); L.append("<b>📍 Principal Address</b>"); L.append("   " + _esc(", ".join(parts)))
            nba = g("nba") or []
            if nba:
                L.append(""); L.append("<b>💼 Business Activities</b>")
                for a in nba[:8]: L.append(f"   • {_esc(a)}")
    if len(L) <= 2: return f"<pre>{html.escape(raw_output(d))}</pre>"
    return "\n".join(L)

def format_vehicle(d):
    if not isinstance(d, dict): return f"<pre>{html.escape(str(d))}</pre>"
    det = d.get("details") if isinstance(d.get("details"), dict) else d
    rc = d.get("rc") or det.get("rc", "")
    L = ["🚗 <b>VEHICLE INFORMATION</b>", ""]
    if rc: L.append(f"🔢 <b>RC Number:</b> <code>{_esc(rc)}</code>"); L.append("")
    for k, lbl in (("Owner Name","👤 Owner"),("Maker Model","🏍 Model"),("Model Name","🏭 Maker"),
                   ("Vehicle Class","🚘 Class"),("Fuel Type","⛽ Fuel"),
                   ("Registration Date","📅 Registered"),("Fitness Upto","✅ Fitness"),
                   ("Insurance Company","🛡 Insurance Co."),("Insurance Expiry","📆 Insurance Exp"),
                   ("PUC Upto","💨 PUC Upto"),("Registered RTO","🏛 RTO")):
        if k in det and det[k] not in (None, "", "NA"): L.append(f"{lbl}: {_esc(det[k])}")
    return "\n".join(L)

def format_telegram1(d):
    if not isinstance(d, dict): return f"<pre>{html.escape(str(d))}</pre>"
    res = d.get("result") if isinstance(d.get("result"), dict) else d
    uname = res.get("username"); tgid = res.get("user_id"); num = res.get("phone")
    L = ["✈️ <b>TELEGRAM INFO 1</b>", ""]
    if uname: L.append(f"👤 <b>Username:</b> <code>@{_esc(_clean_tg(uname))}</code>")
    if tgid: L.append(f"🆔 <b>Telegram ID:</b> <code>{_esc(tgid)}</code>")
    if num: L.append(f"📞 <b>Phone:</b> <code>{_esc(num)}</code>")
    return "\n".join(L) if len(L) > 2 else f"<pre>{html.escape(raw_output(d))}</pre>"

def format_telegram2(d):
    if not isinstance(d, dict): return f"<pre>{html.escape(str(d))}</pre>"
    dd = d.get("data") if isinstance(d.get("data"), dict) else d
    prof = dd.get("profile") or {}; act = dd.get("activity") or {}; contacts = dd.get("contacts") or {}
    L = ["✈️ <b>TELEGRAM INFO 2</b>", ""]
    if prof.get("name"): L.append(f"📛 <b>Name:</b> {_esc(_clean_tg(prof['name']))}")
    if prof.get("bio"): L.append(f"📄 <b>Bio:</b> <i>{_esc(prof['bio'])}</i>")
    L.append(f"✅ Verified: {'Yes' if prof.get('verified') else 'No'}")
    L.append(f"⭐ Premium: {'Yes' if prof.get('premium') else 'No'}")
    L.append(f"🖼 Photo: {'Yes' if prof.get('has_photo') else 'No'}")
    if act.get("online_status"): L.append(f"🟢 <b>Status:</b> {_esc(act['online_status'])}")
    if contacts.get("telegram_link"): L.append(f"🔗 <a href=\"{_esc(contacts['telegram_link'])}\">Open in Telegram</a>")
    return "\n".join(L)

def format_mobile(d):
    if not isinstance(d, dict): return f"<pre>{html.escape(str(d))}</pre>"
    root = d.get("result") if isinstance(d.get("result"), dict) else d
    main = root.get("Main_Records") or []
    L = ["📱 <b>NUMBER INFORMATION</b>", ""]
    for r in main:
        if not isinstance(r, dict): continue
        for k, lbl in (("name","👤 Status"),("mobile","📞 Number"),("alt","📡 Operator"),("circle","📍 Circle")):
            if r.get(k) not in (None, "", "NA"): L.append(f"   {lbl}: {_esc(r[k])}")
    return "\n".join(L) if len(L) > 2 else f"<pre>{html.escape(raw_output(d))}</pre>"

FORMATTERS = {
    "ip": format_ip, "pincode": format_pincode, "postoffice": format_pincode,
    "country": format_country, "instagram": format_instagram, "weather": format_weather,
    "playstore": format_playstore, "imei": format_imei, "ifsc": format_ifsc,
    "gst": format_gst, "vehicle": format_vehicle, "tg1": format_telegram1,
    "tg2": format_telegram2, "query": format_mobile,
}

def _flatten_data(value, prefix="", out=None, depth=0, max_items=45):
    if out is None: out = []
    if len(out) >= max_items or depth > 5: return out
    if isinstance(value, dict):
        for key, val in value.items():
            if len(out) >= max_items: break
            name = f"{prefix}.{key}" if prefix else str(key)
            if isinstance(val, (dict, list)): _flatten_data(val, name, out, depth + 1, max_items)
            elif val not in (None, "", [], {}, "NA", "N/A", "null", "None"): out.append((name, val))
    elif isinstance(value, list):
        for i, val in enumerate(value):
            if len(out) >= max_items: break
            name = f"{prefix}[{i+1}]" if prefix else f"[{i+1}]"
            if isinstance(val, (dict, list)): _flatten_data(val, name, out, depth + 1, max_items)
            elif val not in (None, "", "NA", "N/A", "null", "None"): out.append((name, val))
    return out

def generic_info_format(data, title="INFORMATION"):
    if isinstance(data, str):
        text = data.strip()
        return f"📄 <b>{html.escape(title)}</b>\n\n<pre>{html.escape(text[:12000])}</pre>" if text else ""
    rows = _flatten_data(data)
    if not rows: return ""
    lines = [f"📋 <b>{html.escape(title)}</b>", ""]
    for key, val in rows:
        sval = str(val)
        if len(sval) > 700: sval = sval[:700] + "…"
        lines.append(f"🔹 <b>{html.escape(key)}</b>: {_esc(sval)}")
    return "\n".join(lines)

def merge_partial_format(tool_key, data, formatted):
    fallback = generic_info_format(data, APIS.get(tool_key, {}).get("title", "RESULT"))
    if not fallback: return formatted or ""
    visible = html.unescape(_re.sub(r"<[^>]+>", " ", formatted or "")).strip()
    if len(visible) < 35: return fallback
    return formatted

def format_result(k, d):
    f = FORMATTERS.get(k)
    formatted = ""
    if f:
        try: formatted = f(d) or ""
        except Exception: log.exception("Formatter failed: %s", k)
    return merge_partial_format(k, d, formatted) or f"<pre>{html.escape(raw_output(d))}</pre>"

def data_has_value(tool_key, data) -> bool:
    if data is None: return False
    if isinstance(data, str):
        text = data.strip()
        return bool(text) and text.lower() not in {"null", "none", "{}", "[]", "no data", "not found"}
    if isinstance(data, list): return len(data) > 0
    if isinstance(data, dict):
        if not data: return False
        if data.get("success") is False and len(data) <= 2: return False
        return bool(_flatten_data(data, max_items=1))
    return True

# ============================================================
# BUTTONS & KEYBOARDS
# ============================================================
BUTTON_LABELS = {
    "ip": "🌐 IP INFO", "pincode": "📍 PIN CODE", "postoffice": "📮 POST OFFICE",
    "country": "🏫 COUNTRY", "query": "📱 NUMBER INFO",
    "tg1": "✈️ TELEGRAM 1", "tg2": "✈️ TELEGRAM 2", "vehicle": "🚗 VEHICLE",
    "ifsc": "🏦 IFSC", "playstore": "🛒 PLAY STORE", "weather": "🌤 WEATHER",
    "instagram": "📸 INSTAGRAM", "gst": "🧾 GST INFO", "imei": "📟 IMEI INFO",
    "aigf": "🤖 AI ASSISTANT",
}

TOOL_PROMPTS = {
    "ip": "IP address bhej (e.g. 8.8.8.8)",
    "pincode": "6-digit pin code bhej (e.g. 110001)",
    "postoffice": "City / post office name bhej (e.g. Indore)",
    "country": "Country ka naam bhej (e.g. India)",
    "query": "10-digit mobile number bhej",
    "tg1": "Telegram username bhej (bina @ ke)",
    "tg2": "Telegram username bhej (bina @ ke)",
    "vehicle": "RC number bhej (e.g. MP09AB1234)",
    "ifsc": "IFSC code bhej (e.g. SBIN0000001)",
    "playstore": "App name bhej (e.g. telegram)",
    "weather": "City ka naam bhej (e.g. Indore)",
    "instagram": "Instagram username bhej (bina @ ke)",
    "gst": "GSTIN bhej (e.g. 24AAACT2727Q1Z2)",
    "imei": "15-digit IMEI bhej (test: 358742091234567)",
    "aigf": "Bas message bhej 😉",
}

CANCEL_TEXT = "❌ CANCEL"
STOP_CHAT_TEXT = "🛑 STOP CHAT"
BTN_MY_CREDITS = "💳 My Credits"
BTN_DAILY = "🎁 Daily Bonus"
BTN_REDEEM = "🎟 Redeem Code"
BTN_REFERRAL = "👥 Referral"
BTN_VIP = "👑 VIP Info"
BTN_CLONE = "🤖 Clone Bot"
BTN_PROFILE = "👤 Profile"
BTN_TOP = "🏆 Top Users"
BTN_RECENT = "⏱ Recent"
BTN_STATS = "📊 My Stats"
BTN_TOOLS = "🧰 All Tools"
BTN_CLEAR_HISTORY = "🧹 Clear History"

BTN_ADMIN_GEN = "🎟 Generate Code"
BTN_ADMIN_BCAST = "📢 Broadcast (This)"
BTN_ADMIN_BCAST_ALL = "🌐 Broadcast (ALL)"
BTN_ADMIN_ADD = "➕ Add Credits"
BTN_ADMIN_REMOVE = "➖ Remove Credits"
BTN_ADMIN_VIP_ADD = "👑 Add VIP"
BTN_ADMIN_VIP_REMOVE = "🚫 Remove VIP"
BTN_ADMIN_STATS = "📊 Bot Stats"
BTN_ADMIN_MEMBERS = "👥 All Members"
BTN_ADMIN_BAN = "🚫 Ban User"
BTN_ADMIN_UNBAN = "✅ Unban User"
BTN_ADMIN_CLONES = "🤖 Clone Tokens"
BTN_ADMIN_MAINT = "🔧 Maintenance"
BTN_ADMIN_BACK = "🔙 Back to Main"

def main_menu_keyboard(in_chat: bool = False) -> ReplyKeyboardMarkup:
    rows = [
        [BUTTON_LABELS["ip"],         BUTTON_LABELS["pincode"]],
        [BUTTON_LABELS["postoffice"], BUTTON_LABELS["country"]],
        [BUTTON_LABELS["query"],      BUTTON_LABELS["vehicle"]],
        [BUTTON_LABELS["tg1"],        BUTTON_LABELS["tg2"]],
        [BUTTON_LABELS["ifsc"],       BUTTON_LABELS["playstore"]],
        [BUTTON_LABELS["weather"],    BUTTON_LABELS["instagram"]],
        [BUTTON_LABELS["gst"],        BUTTON_LABELS["imei"]],
        [BUTTON_LABELS["aigf"]],
        [BTN_MY_CREDITS, BTN_DAILY],
        [BTN_REDEEM, BTN_REFERRAL],
        [BTN_VIP, BTN_CLONE],
        [BTN_PROFILE, BTN_STATS],
        [BTN_TOP, BTN_TOOLS],
        [BTN_RECENT, BTN_CLEAR_HISTORY],
    ]
    rows.append([STOP_CHAT_TEXT] if in_chat else [CANCEL_TEXT])
    return ReplyKeyboardMarkup(rows, resize_keyboard=True)

def admin_keyboard() -> ReplyKeyboardMarkup:
    rows = [
        [BTN_ADMIN_GEN, BTN_ADMIN_BCAST],
        [BTN_ADMIN_BCAST_ALL],
        [BTN_ADMIN_ADD, BTN_ADMIN_REMOVE],
        [BTN_ADMIN_VIP_ADD, BTN_ADMIN_VIP_REMOVE],
        [BTN_ADMIN_STATS, BTN_ADMIN_MEMBERS],
        [BTN_ADMIN_BAN, BTN_ADMIN_UNBAN],
        [BTN_ADMIN_CLONES, BTN_ADMIN_MAINT],
        [BTN_ADMIN_BACK],
    ]
    return ReplyKeyboardMarkup(rows, resize_keyboard=True)

def exact_button_match(text: str) -> Optional[str]:
    for k, l in BUTTON_LABELS.items():
        if text.strip() == l: return k
    return None

def is_chat_mode(ctx) -> bool: return bool(ctx.user_data.get("ai_chat_mode"))
def is_clone_bot(bot) -> bool: return MAIN_BOT_ID is not None and bot.id != MAIN_BOT_ID

# ============================================================
# FORCE-JOIN
# ============================================================
def required_targets():
    t = []
    if REQUIRED_GROUP_ID and REQUIRED_GROUP_LINK: t.append(("Group", REQUIRED_GROUP_ID))
    if REQUIRED_CHANNEL_ID and REQUIRED_CHANNEL_LINK: t.append(("Channel", REQUIRED_CHANNEL_ID))
    return t

def join_requirement_configured() -> bool: return len(required_targets()) > 0

def join_keyboard() -> InlineKeyboardMarkup:
    b = []
    if REQUIRED_GROUP_LINK: b.append([InlineKeyboardButton("📢 JOIN GROUP", url=REQUIRED_GROUP_LINK)])
    if REQUIRED_CHANNEL_LINK: b.append([InlineKeyboardButton("📣 JOIN CHANNEL", url=REQUIRED_CHANNEL_LINK)])
    b.append([InlineKeyboardButton("✅ I HAVE JOINED — CHECK", callback_data="check_join")])
    return InlineKeyboardMarkup(b)

async def is_member(bot, cid, uid):
    try:
        m = await bot.get_chat_member(chat_id=cid, user_id=uid)
        s = getattr(m, "status", "")
        if s in ("member", "administrator", "creator", "owner"): return True, ""
        if s == "restricted": return bool(getattr(m, "is_member", False)), ""
        return False, ""
    except Exception as e:
        return False, str(e)[:150]

async def get_join_state(bot, uid):
    if uid in ADMIN_IDS: return {}, None
    res = {}; errors = []
    targets = required_targets()
    results = await asyncio.gather(*[is_member(bot, c, uid) for _, c in targets], return_exceptions=True)
    for (n, _), r in zip(targets, results):
        if isinstance(r, Exception): res[n] = False; errors.append(f"{n}: {str(r)[:120]}")
        else:
            ok, err = r; res[n] = ok
            if err: errors.append(f"{n}: {err}")
    return res, (" | ".join(errors) if errors else None)

async def send_join_required(update, err=None):
    txt = f"🔒 <b>BOT LOCKED</b>\n\nPehle channel join karo:\n👉 {html.escape(REQUIRED_CHANNEL_LINK or '')}\n"
    if err: txt += f"\n⚠️ <i>{html.escape(err)}</i>"
    if update.effective_message:
        await update.effective_message.reply_text(txt, parse_mode="HTML", reply_markup=join_keyboard())

async def check_membership_access(update, ctx) -> bool:
    u = update.effective_user
    if not u: return False
    if u.id in ADMIN_IDS or is_clone_bot(ctx.bot) or not join_requirement_configured(): return True
    res, err = await get_join_state(ctx.bot, u.id)
    if all(res.values()): return True
    await send_join_required(update, err=err)
    return False

async def check_join_callback(update, ctx):
    q = update.callback_query
    if not q: return
    await q.answer("Checking...")
    if await check_membership_access(update, ctx):
        await q.edit_message_text("✅ <b>ACCESS GRANTED</b>\n\nAb /start dabao.", parse_mode="HTML")

# ============================================================
# API CALLER & COMMANDS
# ============================================================
async def _do_request(url: str):
    timeout = aiohttp.ClientTimeout(total=30)
    try:
        async with aiohttp.ClientSession(timeout=timeout) as s:
            async with s.get(url, headers={"User-Agent": "OSINTBot/3.0"}) as r:
                raw = await r.text()
                if len(raw) > MAX_API_RESPONSE: return False, "Response too large."
                if r.status != 200: return False, f"HTTP {r.status}\n{raw[:900]}"
                try: return True, json.loads(raw)
                except json.JSONDecodeError: return True, raw
    except Exception as e:
        return False, f"{type(e).__name__}: {e}"

async def call_api(url_t: str, q: str, retries: int = 2):
    if not url_t or "{}" not in url_t: return False, "Invalid URL.", ""
    url = build_url(url_t, q)
    last = "Unknown error"
    for a in range(retries):
        ok, d = await _do_request(url)
        if ok: return True, d, url
        last = d
        if a < retries - 1: await asyncio.sleep(1)
    return False, last, url

async def animate_searching(bot, chat_id, msg_id, title):
    dots = 0
    try:
        while True:
            dots = (dots % 4) + 1
            try:
                await bot.edit_message_text(chat_id=chat_id, message_id=msg_id,
                                            text=f"⏳ <b>{html.escape(title)}</b>\n\nSearching{'.' * dots}", parse_mode="HTML")
            except Exception: pass
            await asyncio.sleep(1.2)
    except asyncio.CancelledError: pass

def command_text(u: dict) -> str:
    return (
        "🤖 <b>ALL-IN-ONE OSINT BOT</b>\n\n"
        f"👥 <b>Users:</b> {len(DATA['users']):,} • 💳 <b>Mode:</b> UNLIMITED FREE\n"
        f"🧰 <b>Active Tools:</b> 15/15 Working\n\n"
        "👇 <b>Neeche keyboard se koi bhi tool choose karo</b>"
    )

async def start(update, ctx):
    msg = update.effective_message; user = update.effective_user
    if not msg or not user: return
    for k in ("awaiting_tool", "ai_chat_mode", "admin_mode", "admin_state", "awaiting_redeem", "awaiting_clone_token"):
        ctx.user_data.pop(k, None)
    if is_banned(user.id):
        await msg.reply_text("🚫 <b>You are banned.</b>", parse_mode="HTML"); return
    u = get_user(user.id)
    u["name"] = user.full_name or ""; u["username"] = user.username or ""
    _save_data()
    if not await check_membership_access(update, ctx): return
    await msg.reply_text(command_text(u), parse_mode="HTML", reply_markup=main_menu_keyboard(False))

async def myid_command(update, ctx):
    msg = update.effective_message; user = update.effective_user
    if not msg or not user: return
    await msg.reply_text(f"🆔 <b>Your User ID:</b> <code>{user.id}</code>\n🔑 Admin: {'✅ Yes' if user.id in ADMIN_IDS else '❌ No'}", parse_mode="HTML")

async def profile_command(update, ctx):
    msg = update.effective_message; user = update.effective_user
    if not msg or not user: return
    u = get_user(user.id)
    await msg.reply_text(
        f"👤 <b>PROFILE</b>\n\n📛 {html.escape(user.full_name or 'N/A')}\n🆔 <code>{user.id}</code>\n"
        f"💳 Credits: <b>{u['credits']}</b>\n🔎 Total Searches: <b>{u.get('total_searches', 0)}</b>",
        parse_mode="HTML", reply_markup=main_menu_keyboard(is_chat_mode(ctx)))

async def tools_command(update, ctx):
    msg = update.effective_message
    if not msg: return
    lines = ["🧰 <b>AVAILABLE TOOLS</b>", ""]
    for key, tool in APIS.items():
        lines.append(f"• <b>{html.escape(tool['title'])}</b> — <code>/{key}</code>")
    await msg.reply_text("\n".join(lines), parse_mode="HTML", reply_markup=main_menu_keyboard(is_chat_mode(ctx)))

async def admin_command(update, ctx):
    msg = update.effective_message; user = update.effective_user
    if not msg or not user or user.id not in ADMIN_IDS:
        await msg.reply_text("⛔ Admin only."); return
    ctx.user_data["admin_mode"] = True
    await msg.reply_text(f"⚙️ <b>ADMIN PANEL</b>\n\n👥 Users: <b>{len(DATA['users'])}</b>", parse_mode="HTML", reply_markup=admin_keyboard())

# ============================================================
# TOOL EXECUTION & ROUTING
# ============================================================
async def send_result(reply_to, title: str, body: str, query: str, reply_markup=None):
    header = f"🔎 <b>Query:</b> <code>{html.escape(query)}</code>\n🕒 {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n"
    footer = f"\n\n👨‍💻 <b>Dev:</b> {html.escape(OWNER)}"
    MAX = 3500
    full = header + body[:MAX] + footer
    try: await reply_to.reply_text(full, parse_mode="HTML", reply_markup=reply_markup)
    except Exception:
        plain = html.unescape(_re.sub(r"<[^>]+>", "", full))
        await reply_to.reply_text(plain[:4000], reply_markup=reply_markup)

async def run_tool_with_value(update, ctx, tool_key: str, value: str):
    msg = update.effective_message; user = update.effective_user
    if not msg or not user: return
    ctx.user_data.pop("awaiting_tool", None)
    if tool_key not in APIS: return
    cleaned = clean_input(tool_key, value)
    if not cleaned:
        await msg.reply_text("❌ Khaali value."); return

    u = get_user(user.id)
    u["total_searches"] = u.get("total_searches", 0) + 1
    hist = ctx.user_data.setdefault("history", [])
    hist.append({"title": APIS[tool_key]["title"], "value": cleaned, "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S")})
    _save_data()

    tool = APIS[tool_key]
    wait = await msg.reply_text(f"⏳ <b>{html.escape(tool['title'])}</b>\n\nSearching...", parse_mode="HTML")
    anim = asyncio.create_task(animate_searching(ctx.bot, msg.chat_id, wait.message_id, tool["title"]))
    ok, data, url = await call_api(tool["url"], cleaned)
    anim.cancel()

    if not ok or not data_has_value(tool_key, data):
        await wait.edit_text(f"⚠️ <b>No Data / API Response:</b>\n<pre>{html.escape(str(data)[:900])}</pre>", parse_mode="HTML")
        return

    formatted = format_result(tool_key, data)
    try: await wait.delete()
    except Exception: pass
    kb = InlineKeyboardMarkup([[InlineKeyboardButton("🔄 Again", callback_data=f"redo:{tool_key}")]])
    await send_result(msg, tool["title"], formatted, cleaned, reply_markup=kb)

async def handle_tool_button(update, ctx, tool_key: str):
    msg = update.effective_message
    if not msg: return
    if tool_key == "aigf":
        ctx.user_data["ai_chat_mode"] = True
        ctx.user_data.pop("awaiting_tool", None)
        await msg.reply_text("🤖 <b>AI ASSISTANT ON</b>\n\nBas message bhejte raho 😉\n🛑 Band karne ke liye: <b>STOP CHAT</b>",
                             parse_mode="HTML", reply_markup=main_menu_keyboard(True))
        return
    ctx.user_data.pop("ai_chat_mode", None)
    ctx.user_data["awaiting_tool"] = tool_key
    await msg.reply_text(f"<b>{html.escape(APIS[tool_key]['title'])}</b>\n\n👉 {html.escape(TOOL_PROMPTS.get(tool_key, 'Value bhej:'))}",
                         parse_mode="HTML", reply_markup=main_menu_keyboard(False))

async def ai_chat_reply(update, ctx, user_text: str):
    msg = update.effective_message
    if not msg: return
    ok, data, _ = await call_api(AI_GF_URL, user_text)
    reply = clean_ai_reply(data) if ok else f"Error: {data}"
    await msg.reply_text(f"🤖 {html.escape(reply[:3800])}", parse_mode="HTML", reply_markup=main_menu_keyboard(True))

async def text_router(update, ctx):
    msg = update.effective_message; user = update.effective_user
    if not msg or not msg.text: return
    text = msg.text.strip()

    if text in (STOP_CHAT_TEXT, "STOP CHAT", CANCEL_TEXT, "CANCEL"):
        ctx.user_data.pop("awaiting_tool", None); ctx.user_data.pop("ai_chat_mode", None)
        await msg.reply_text("❌ Cancelled. Neeche se tool choose karo.", reply_markup=main_menu_keyboard(False))
        return

    if text == BTN_PROFILE: await profile_command(update, ctx); return
    if text == BTN_TOOLS: await tools_command(update, ctx); return
    if text == BTN_MY_CREDITS:
        u = get_user(user.id)
        await msg.reply_text(f"💳 Credits: <b>{u['credits']}</b> (Unlimited Mode Active)", parse_mode="HTML"); return
    if text == BTN_RECENT:
        h = ctx.user_data.get("history", [])
        txt = "\n".join([f"• {x['title']}: <code>{html.escape(x['value'])}</code>" for x in reversed(h[-5:])]) or "No recent searches."
        await msg.reply_text(txt, parse_mode="HTML"); return
    if text == BTN_CLEAR_HISTORY:
        ctx.user_data["history"] = []
        await msg.reply_text("🧹 History cleared."); return
    if text == BTN_ADMIN_BACK:
        ctx.user_data.pop("admin_mode", None)
        await msg.reply_text("✅ Back to Main Menu.", reply_markup=main_menu_keyboard(False)); return

    tapped = exact_button_match(text)
    if tapped:
        await handle_tool_button(update, ctx, tapped); return

    awaiting = ctx.user_data.get("awaiting_tool")
    if awaiting:
        await run_tool_with_value(update, ctx, awaiting, text); return

    if is_chat_mode(ctx):
        await ai_chat_reply(update, ctx, text); return

    await msg.reply_text("👇 Neeche keyboard se koi tool select karo.", reply_markup=main_menu_keyboard(False))

async def inline_callback(update, ctx):
    q = update.callback_query
    if not q: return
    await q.answer()
    if q.data.startswith("redo:"):
        tk = q.data.split(":", 1)[1]
        if tk in APIS:
            ctx.user_data["awaiting_tool"] = tk
            await q.message.reply_text(f"🔄 <b>{html.escape(APIS[tk]['title'])}</b>\n\n👉 {html.escape(TOOL_PROMPTS.get(tk, 'Value bhej:'))}", parse_mode="HTML")

def make_tool_handler(k: str):
    async def h(update, ctx):
        q = " ".join(ctx.args).strip() if ctx.args else ""
        if not q:
            await handle_tool_button(update, ctx, k)
        else:
            await run_tool_with_value(update, ctx, k, q)
    return h

def setup_app(app):
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", start))
    app.add_handler(CommandHandler("myid", myid_command))
    app.add_handler(CommandHandler("profile", profile_command))
    app.add_handler(CommandHandler("tools", tools_command))
    app.add_handler(CommandHandler("admin", admin_command))
    app.add_handler(CallbackQueryHandler(check_join_callback, pattern=r"^check_join$"))
    app.add_handler(CallbackQueryHandler(inline_callback, pattern=r"^redo:"))
    for name in APIS:
        app.add_handler(CommandHandler(name, make_tool_handler(name)))
    app.add_handler(CommandHandler("aigf", make_tool_handler("aigf")))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, text_router))
    return app

async def post_init(application):
    await start_internal_server()
    global MAIN_BOT_ID
    me = await application.bot.get_me()
    MAIN_BOT_ID = me.id
    log.info("🤖 Bot Live: @%s (%s)", me.username, MAIN_BOT_ID)

def main():
    if not OSINT_BOT_TOKEN or ":" not in OSINT_BOT_TOKEN:
        raise RuntimeError("OSINT_BOT_TOKEN missing.")
    req = HTTPXRequest(connect_timeout=60.0, read_timeout=60.0, write_timeout=60.0)
    app = Application.builder().token(OSINT_BOT_TOKEN).request(req).get_updates_request(req).post_init(post_init).build()
    setup_app(app)
    app.run_polling(drop_pending_updates=True)

if __name__ == "__main__":
    main()
