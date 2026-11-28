# -*- coding: utf-8 -*-
# NileGlass FHD - plugin status and the notices list.
#
# Any plugin can tell the skin how it is doing by writing one small file:
#   /tmp/NileGlass/status/<PluginName>.json
#   {"name": "SaadEPG", "badge": "EPG 45%", "text": "تحديث الدليل 45%",
#    "level": "ok" | "busy" | "warn" | "error", "updated": 1764340000, "ttl": 600,
#    "notify": {"id": "epg-done-2811", "title": "الدليل اتحدث", "body": "...", "popup": false}}
# - badge / text are shown while the file is fresh (updated + ttl, 10 minutes by default):
#   the badge in the infobar, the text in the home screen;
# - a "notify" with a new id goes to the notices list once (a popup only when asked).
# The skin's own notes (a line that went down, the picture data that stopped ...)
# go to the same list.  Reading: a few tiny files in RAM (/tmp), every 15 s.

import json
import os
import threading
import time

STATUS_DIR = "/tmp/NileGlass/status"
NOTICES = "/etc/enigma2/NileGlass_FHD/notices.json"
KEEP = 60
LEVELS = {"error": 0, "warn": 1, "busy": 2, "ok": 3, "info": 4}

_list = None
_seen = set()
_timer = None
_session = None
_listeners = []


def load():
	global _list
	if _list is None:
		try:
			with open(NOTICES, encoding="utf-8") as f:
				_list = json.load(f)
		except Exception:
			_list = []
		for n in _list:
			if n.get("key"):
				_seen.add(n["key"])
	return _list


def save():
	data = json.dumps(load()[-KEEP:], ensure_ascii=False)

	def write():
		try:
			os.makedirs(os.path.dirname(NOTICES), exist_ok=True)
			tmp = NOTICES + ".tmp"
			with open(tmp, "w", encoding="utf-8") as f:
				f.write(data)
			os.replace(tmp, NOTICES)
		except Exception as err:
			print("[NileGlass] notices:", err)
	threading.Thread(target=write, name="NileGlass-notices-save", daemon=True).start()


def add(source, title, body="", level="info", popup=False, key=None, now=None):
	"""-> True when added (a key already seen is not added twice)"""
	lst = load()
	if key and key in _seen:
		return False
	if key:
		_seen.add(key)
	lst.append({"time": int(now or time.time()), "source": source or "", "title": title or "", "body": body or "",
		"level": level if level in LEVELS else "info", "key": key or "", "read": False})
	del lst[:-KEEP]
	save()
	if popup:
		try:
			from Tools import Notifications
			from Screens.MessageBox import MessageBox
			kind = MessageBox.TYPE_WARNING if level in ("warn", "error") else MessageBox.TYPE_INFO
			Notifications.AddPopup("%s%s" % (title, ("\n" + body) if body else ""), kind, 8, "NileGlassNotice")
		except Exception as err:
			print("[NileGlass] notice popup:", err)
	for fn in _listeners[:]:
		try:
			fn()
		except Exception:
			pass
	return True


def unread():
	return sum(1 for n in load() if not n.get("read"))


def markRead():
	changed = False
	for n in load():
		if not n.get("read"):
			n["read"] = True
			changed = True
	if changed:
		save()


def clear():
	load()[:] = []
	save()


def statuses(now=None, folder=None):
	"""fresh status files: [dict] worst first"""
	now = now or time.time()
	folder = folder or STATUS_DIR
	out = []
	try:
		names = [n for n in os.listdir(folder) if n.endswith(".json")]
	except Exception:
		return out
	for n in names[:30]:
		try:
			with open(os.path.join(folder, n), encoding="utf-8") as f:
				d = json.loads(f.read(8192))
			if not isinstance(d, dict):
				continue
			upd = float(d.get("updated") or os.path.getmtime(os.path.join(folder, n)))
			ttl = float(d.get("ttl") or 600)
			d.setdefault("name", n[:-5])
			d["_fresh"] = now - upd <= ttl
			d["_level"] = d.get("level") if d.get("level") in LEVELS else "info"
			out.append(d)
		except Exception:
			continue
	out.sort(key=lambda d: (LEVELS[d["_level"]], d.get("name", "")))
	return out


def badges(now=None, limit=2):
	return [str(d.get("badge"))[:16] for d in statuses(now) if d["_fresh"] and d.get("badge")][:limit]


def collect(now=None):
	"""new 'notify' entries of the status files -> the list"""
	for d in statuses(now):
		n = d.get("notify")
		if isinstance(n, dict) and n.get("id") and n.get("title"):
			add(d.get("name"), str(n["title"])[:120], str(n.get("body") or "")[:300], d["_level"], bool(n.get("popup")), "%s:%s" % (d.get("name"), n["id"]))


def _tick():
	try:
		collect()
	except Exception as err:
		print("[NileGlass] notices:", err)


def start(session):
	global _timer, _session
	_session = session
	try:
		os.makedirs(STATUS_DIR, exist_ok=True)
	except Exception:
		pass
	if _timer is None:
		from enigma import eTimer
		_timer = eTimer()
		_timer.callback.append(_tick)
		_timer.start(15000, False)
