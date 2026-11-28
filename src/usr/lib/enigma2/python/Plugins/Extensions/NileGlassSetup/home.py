# -*- coding: utf-8 -*-
# NileGlass FHD - the home screen and the search.
#
# Home: one list, in parts -
#   suggested now      what you usually watch at this hour (it learns by itself)
#   most watched       this week
#   continue watching  recordings stopped in the middle
#   tonight            films and matches of the next hours (Saad EPG's file)
#   your plugins       the ones you open most
# plus search, the emu center and the bitrate at the top.  Files are read in
# a thread; channel names and programmes come from enigma2 on opening (a few
# quick calls).  Nothing is changed: OK zaps, plays or opens.
#
# Search: one word or more -> channels (your bouquets first), programmes in
# the guide (now and later), recordings and plugins, all at once.

import threading
import time

from enigma import eEPGCache, eServiceCenter, eServiceReference

from Components.ActionMap import ActionMap
from Components.Label import Label
from Components.Sources.List import List
from Components.Sources.StaticText import StaticText
from Screens.ChoiceBox import ChoiceBox
from Screens.MessageBox import MessageBox
from Screens.Screen import Screen

from . import homedata as D

try:
	from twisted.internet import reactor
except Exception:  # tests
	reactor = None


def later(fn, *args):
	if reactor:
		reactor.callFromThread(fn, *args)
	else:
		fn(*args)


def serviceName(sref):
	try:
		r = eServiceReference(sref)
		info = eServiceCenter.getInstance().info(r)
		return (info and info.getName(r) or "").replace("\xc2\x86", "").replace("\xc2\x87", "")
	except Exception:
		return ""


def nowEvent(sref):
	try:
		ev = eEPGCache.getInstance().lookupEventTime(eServiceReference(sref), -1)
		if ev:
			left = max(0, (ev.getBeginTime() + ev.getDuration() - int(time.time())) // 60)
			return "%s  ·  باقي %d د" % (ev.getEventName(), left)
	except Exception:
		pass
	return ""


def zap(session, sref):
	ref = eServiceReference(sref)
	try:
		from .tonight import findBouquet
		from Screens.InfoBar import InfoBar
		ib = InfoBar.instance
		bouquet = findBouquet(ref) if ib else None
		if ib and bouquet is not None:
			ib.zapToService(ref, bouquet=bouquet)
			return
	except Exception as err:
		print("[NileGlass] home zap:", err)
	session.nav.playService(ref)


def play(session, path):
	try:
		from Screens.InfoBar import MoviePlayer
		session.open(MoviePlayer, eServiceReference("1:0:0:0:0:0:0:0:0:0:" + path))
	except Exception as err:
		session.open(MessageBox, "تعذّر التشغيل:\n%s" % err, MessageBox.TYPE_ERROR, timeout=6)


def pluginList():
	try:
		from Components.PluginComponent import plugins
		from Plugins.Plugin import PluginDescriptor
		seen, out = set(), []
		for p in plugins.getPlugins([PluginDescriptor.WHERE_PLUGINMENU, PluginDescriptor.WHERE_EXTENSIONSMENU]):
			k = (p.name, getattr(p, "path", ""))
			if k not in seen:
				seen.add(k)
				out.append(p)
		return out
	except Exception:
		return []


def openPlugin(session, desc):
	try:
		desc(session=session)
	except Exception as err:
		session.open(MessageBox, "تعذّر فتح الإضافة:\n%s" % err, MessageBox.TYPE_ERROR, timeout=6)


def movieDir():
	try:
		from Components.config import config
		return config.usage.default_path.value
	except Exception:
		return None


def header(text):
	return ("", "", text, None)


class _Sections(Screen):
	"""a list with part titles that the cursor jumps over"""

	def setRows(self, rows):
		self.rows = rows
		self["list"].setList(rows)
		i = next((n for n, r in enumerate(rows) if r[3] is not None), 0)
		self["list"].setIndex(i)

	def move(self, step):
		if not self.rows:
			return
		i = self["list"].getIndex()
		n = len(self.rows)
		for _ in range(n):
			i = (i + step) % n
			if self.rows[i][3] is not None:
				break
		self["list"].setIndex(i)

	def page(self, step):
		for _ in range(8):
			self.move(step)


class NileGlassHome(_Sections):
	def __init__(self, session):
		Screen.__init__(self, session)
		self.skinName = "NileGlassHome"
		self.setTitle("الرئيسية")
		self.rows = []
		self["list"] = List([])
		self["week"] = Label("")
		self["key_red"] = StaticText("إغلاق")
		self["key_green"] = StaticText("بحث")
		self["key_yellow"] = StaticText("الليلة")
		self["key_blue"] = StaticText("مركز الإيمو")
		self["actions"] = ActionMap(["OkCancelActions", "ColorActions", "DirectionActions"], {
			"ok": self.ok, "cancel": self.close, "red": self.close,
			"green": self.search, "yellow": self.tonight, "blue": self.emu,
			"up": lambda: self.move(-1), "down": lambda: self.move(1),
			"left": lambda: self.page(-1), "right": lambda: self.page(1),
		}, -1)
		self.gone = False
		self.files = ([], [])
		self.onClose.append(self.closing)
		self.onLayoutFinish.append(self.start)

	def closing(self):
		self.gone = True

	def start(self):
		self.build()
		dirs = D.movieDirs(movieDir())

		def work():
			try:
				return (D.continueWatching(dirs),)
			except Exception as err:
				print("[NileGlass] home:", err)
				return ([],)
		threading.Thread(target=lambda: later(self.gotFiles, work()), name="NileGlass-home", daemon=True).start()

	def gotFiles(self, res):
		if self.gone:
			return
		self.files = res
		cur = self["list"].getCurrent()
		self.build()
		if cur:
			for n, r in enumerate(self.rows):
				if r[3] == cur[3] and r[0] == cur[0]:
					self["list"].setIndex(n)
					break

	def build(self):
		from Components import NileGlassWatch as W
		rows = [("بحث في كل حاجة", "قنوات، برامج الدليل، تسجيلات، إضافات", "", ("search", None))]
		try:
			from Components import NileGlassNotices as N
			n, last = N.unread(), (N.load() or [None])[-1]
			if last:
				rows.append(("الإشعارات" + ("  (%d جديد)" % n if n else ""), "%s  ·  %s" % (time.strftime("%H:%M", time.localtime(last["time"])), last["title"]), "", ("notices", None)))
			busy = [d for d in N.statuses() if d["_fresh"] and d.get("text")]
		except Exception:
			busy = []
		shown = set()
		usual = [k for k in W.usualNow() if W.refOf(k)]
		if usual:
			rows.append(header("مقترح دلوقتي  (اللي بتتفرج عليه عادة الساعة دي)"))
			for k in usual:
				ref = W.refOf(k)
				shown.add(k)
				rows.append((serviceName(ref) or k, nowEvent(ref), "", ("zap", ref)))
		top = [k for k in W.ranking() if k not in shown and W.refOf(k)][:5]
		if top:
			rows.append(header("الأكثر مشاهدة الأسبوع ده"))
			for k in top:
				ref = W.refOf(k)
				ev = nowEvent(ref)
				rows.append((serviceName(ref) or k, "%s%s" % (D.dur(W.week(k)), ("  ·  " + ev) if ev else ""), "", ("zap", ref)))
		cont = self.files[0] if self.files else []
		if cont:
			rows.append(header("كمّل اللي كنت بتشوفه"))
			for path, title, sec, when in cont:
				rows.append((title, "وقفت عند %s  ·  %s" % (D.dur(sec), time.strftime("%d/%m", time.localtime(when))), "", ("play", path)))
		try:
			from Components.NileGlassCore import tonight
			soon = []
			if tonight is not None:
				t = time.time()
				soon = sorted([x for x in tonight.items("film") + tonight.items("match") if x["start"] < t + 6 * 3600 and x["channels"]],
					key=lambda x: (not x.get("fav"), x["start"]))[:6]
			if soon:
				rows.append(header("الليلة  (أفلام وماتشات)"))
				for x in soon:
					when = "دلوقتي" if x["start"] <= time.time() else time.strftime("%H:%M", time.localtime(x["start"]))
					rows.append((x["title"], "%s  ·  %s" % (when, x["channels"][0].get("name") or ""), "", ("zap", x["channels"][0]["sref"])))
		except Exception as err:
			print("[NileGlass] home tonight:", err)
		try:
			from Components.NileGlassPlugins import _loadUsage, keyOf
			use = _loadUsage()
			plugs = sorted([p for p in pluginList() if keyOf(p) in use], key=lambda p: -use[keyOf(p)][0])[:6]
			if plugs:
				rows.append(header("إضافاتك"))
				for p in plugs:
					rows.append((p.name, "فتحتها %d مرة" % use[keyOf(p)][0], "", ("plugin", p)))
		except Exception as err:
			print("[NileGlass] home plugins:", err)
		if busy:
			rows.append(header("حالة الإضافات"))
			for d in busy[:6]:
				rows.append((d.get("name") or "?", d.get("text"), "", ("none", None)))
		if len(rows) == 1:
			rows.append(("لسه بيتعلم", "الشاشة دي بتتملى لوحدها كل ما تتفرج: القنوات بتاعتك، التسجيلات، والإضافات", "", ("none", None)))
		self.setRows(rows)
		try:
			self["week"].setText("مشاهدتك الأسبوع ده: %s" % D.dur(W.weekTotal()) if W.weekTotal() >= 60 else "")
		except Exception:
			pass

	def ok(self):
		cur = self["list"].getCurrent()
		if not cur or cur[3] is None:
			return
		what, arg = cur[3]
		if what == "search":
			self.search()
		elif what == "zap":
			zap(self.session, arg)
			self.close()
		elif what == "play":
			play(self.session, arg)
		elif what == "plugin":
			openPlugin(self.session, arg)
		elif what == "notices":
			self.session.openWithCallback(lambda *x: self.build(), NileGlassNotices)

	def search(self):
		openSearch(self.session)

	def tonight(self):
		try:
			from .tonight import NileGlassTonight
			self.session.open(NileGlassTonight)
		except Exception as err:
			self.session.open(MessageBox, str(err), MessageBox.TYPE_ERROR, timeout=6)

	def emu(self):
		from .camcenter import NileGlassCamCenter
		self.session.open(NileGlassCamCenter)


# ---------------------------------------------------------------- search
_cache = {"services": None, "bouquets": None, "time": 0}


def openSearch(session, text=""):
	from Screens.VirtualKeyBoard import VirtualKeyBoard
	session.openWithCallback(lambda t: t and t.strip() and session.open(NileGlassSearch, t.strip()), VirtualKeyBoard, title="ابحث في القنوات والدليل والتسجيلات والإضافات", text=text)


def epgSearch(query, limit=40):
	"""guide events whose title has the words: [(ref, begin, duration, title)]"""
	try:
		ep = eEPGCache.getInstance()
		res = ep.search(("RIBDT", limit * 3, eEPGCache.PARTIAL_TITLE_SEARCH, query, eEPGCache.NO_CASE_CHECK)) or []
	except Exception as err:
		print("[NileGlass] epg search:", err)
		return []
	now = time.time()
	out = [(r[0], r[2], r[3], r[4]) for r in res if r and r[2] + r[3] > now]
	out.sort(key=lambda r: r[1])
	return out[:limit]


class NileGlassSearch(_Sections):
	def __init__(self, session, query):
		Screen.__init__(self, session)
		self.skinName = "NileGlassSearch"
		self.query = query
		self.setTitle("بحث: %s" % query)
		self.rows = []
		self["list"] = List([])
		self["info"] = Label("جاري البحث ...")
		self["key_red"] = StaticText("إغلاق")
		self["key_green"] = StaticText("بحث جديد")
		self["key_yellow"] = StaticText("")
		self["key_blue"] = StaticText("")
		self["actions"] = ActionMap(["OkCancelActions", "ColorActions", "DirectionActions"], {
			"ok": self.ok, "cancel": self.close, "red": self.close, "green": self.again,
			"up": lambda: self.move(-1), "down": lambda: self.move(1),
			"left": lambda: self.page(-1), "right": lambda: self.page(1),
		}, -1)
		self.gone = False
		self.onClose.append(self.closing)
		self.onLayoutFinish.append(self.start)

	def closing(self):
		self.gone = True

	def again(self):
		self.close()
		openSearch(self.session, self.query)

	def start(self):
		q = self.query
		epg = epgSearch(q)
		plugs = [p for p in pluginList() if D.matches(q, p.name) or D.matches(q, getattr(p, "description", "") or "")][:15]
		dirs = D.movieDirs(movieDir())

		def work():
			try:
				if _cache["services"] is None or time.time() - _cache["time"] > 600:
					_cache.update(services=D.lamedbServices(), bouquets=D.bouquetRefs(), time=time.time())
				chans = D.searchChannels(q, _cache["services"], _cache["bouquets"])
				recs = D.searchRecordings(q, D.recordings(dirs))
				return chans, recs
			except Exception as err:
				print("[NileGlass] search:", err)
				return [], []
		threading.Thread(target=lambda: later(self.show_, work(), epg, plugs), name="NileGlass-search", daemon=True).start()

	def show_(self, files, epg, plugs):
		if self.gone:
			return
		chans, recs = files
		rows = []
		if chans:
			rows.append(header("قنوات (%d)" % len(chans)))
			for ref, name, prov in chans:
				rows.append((name, prov, "", ("zap", ref)))
		if epg:
			rows.append(header("برامج في الدليل (%d)" % len(epg)))
			now = time.time()
			for ref, begin, duration, title in epg:
				ch = serviceName(ref)
				when = "دلوقتي" if begin <= now else time.strftime("%a %d/%m  %H:%M", time.localtime(begin))
				rows.append((title, "%s  ·  %s" % (when, ch), "", ("event", (ref, begin, duration, title))))
		if recs:
			rows.append(header("تسجيلات (%d)" % len(recs)))
			for path, title, mtime in recs:
				rows.append((title, time.strftime("%d/%m/%Y", time.localtime(mtime)), "", ("play", path)))
		if plugs:
			rows.append(header("إضافات (%d)" % len(plugs)))
			for p in plugs:
				rows.append((p.name, getattr(p, "description", "") or "", "", ("plugin", p)))
		self.setRows(rows)
		self["info"].setText("مفيش نتايج لـ \"%s\"" % self.query if not rows else "%d نتيجة" % sum(1 for r in rows if r[3] is not None))

	def ok(self):
		cur = self["list"].getCurrent()
		if not cur or cur[3] is None:
			return
		what, arg = cur[3]
		if what == "zap":
			zap(self.session, arg)
			self.close()
		elif what == "play":
			play(self.session, arg)
		elif what == "plugin":
			openPlugin(self.session, arg)
		elif what == "event":
			ref, begin, duration, title = arg
			if begin <= time.time():
				zap(self.session, ref)
				self.close()
				return
			self.session.openWithCallback(lambda c: c and self.eventAction(c[1], arg), ChoiceBox, title="%s\n%s  ·  %s" % (title, time.strftime("%a %d/%m  %H:%M", time.localtime(begin)), serviceName(ref)),
				list=[("تسجيل البرنامج", "record"), ("روح للقناة دلوقتي", "zap")])

	def eventAction(self, what, arg):
		ref, begin, duration, title = arg
		if what == "zap":
			zap(self.session, ref)
			self.close()
			return
		try:
			from ServiceReference import ServiceReference
			from Screens.TimerEntry import addTimerFromEvent
			ev = eEPGCache.getInstance().lookupEventTime(eServiceReference(ref), begin + 60)
			if ev is None:
				raise RuntimeError("البرنامج مش لاقيه في الدليل")
			addTimerFromEvent(self.session, lambda t: self.session.open(MessageBox, "اتضاف التسجيل:\n%s" % t.name, MessageBox.TYPE_INFO, timeout=4), ev, ServiceReference(ref))
		except Exception as err:
			self.session.open(MessageBox, "تعذّر إضافة التسجيل:\n%s" % err, MessageBox.TYPE_ERROR, timeout=8)


# ---------------------------------------------------------------- notices
class NileGlassNotices(Screen):
	"""the notes of the skin and of the plugins, newest first; opening marks them read"""

	def __init__(self, session):
		Screen.__init__(self, session)
		self.skinName = "NileGlassNotices"
		self.setTitle("الإشعارات")
		self["list"] = List([])
		self["info"] = Label("")
		self["key_red"] = StaticText("مسح الكل")
		self["key_green"] = StaticText("")
		self["key_yellow"] = StaticText("")
		self["key_blue"] = StaticText("")
		self["actions"] = ActionMap(["OkCancelActions", "ColorActions", "DirectionActions"], {
			"ok": self.close, "cancel": self.close, "red": self.askClear,
			"up": lambda: self["list"].up(), "down": lambda: self["list"].down(),
			"left": lambda: self["list"].pageUp(), "right": lambda: self["list"].pageDown(),
		}, -1)
		self.onLayoutFinish.append(self.fill)

	def fill(self):
		from Components import NileGlassNotices as N
		lst = list(reversed(N.load()))
		rows = []
		for n in lst:
			mark = "" if n.get("read") else "جديد  ·  "
			sub = "%s%s  ·  %s%s" % (mark, time.strftime("%d/%m %H:%M", time.localtime(n.get("time", 0))), n.get("source") or "", ("  ·  " + n["body"]) if n.get("body") else "")
			rows.append((n.get("title") or "", sub, "", ("n", None)))
		self["list"].setList(rows)
		self["info"].setText("%d إشعار" % len(rows) if rows else "مفيش إشعارات")
		N.markRead()

	def askClear(self):
		self.session.openWithCallback(self.clearAll, MessageBox, "مسح كل الإشعارات؟", MessageBox.TYPE_YESNO, default=False)

	def clearAll(self, yes):
		if yes:
			from Components import NileGlassNotices as N
			N.clear()
			self.fill()
