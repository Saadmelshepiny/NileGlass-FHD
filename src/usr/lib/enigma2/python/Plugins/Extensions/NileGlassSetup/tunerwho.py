# -*- coding: utf-8 -*-
# NileGlass FHD - who is holding the tuners right now.
# On one cable (FBC tuners A..H share it) only one polarisation / band can be
# used at a time: a recording, a stream to a phone, PiP or a plugin that keeps
# a channel open (EPG, IPTV server) holds it, and the channel you choose then
# does not come.  This lists every holder with its tuner, satellite and
# polarisation.  It only looks; it stops nothing.

POL = {0: "H", 1: "V", 2: "L", 3: "R"}


def letter(n):
	return chr(ord("A") + n) if isinstance(n, int) and 0 <= n < 26 else "?"


def tuning(fe):
	"""iFrontendInformation -> (tuner, 'H 10845 · 16.0°E') or (None, '')"""
	try:
		data = fe.getFrontendData() or {}
		tp = fe.getTransponderData(True) or {}
	except Exception:
		return None, ""
	tuner = data.get("tuner_number") if isinstance(data, dict) else None
	parts = []
	pol = tp.get("polarization")
	if pol in POL:
		parts.append(POL[pol])
	f = tp.get("frequency")
	if isinstance(f, int) and f > 0:
		parts.append("%d" % (f // 1000 if f > 100000 else f))
	op = tp.get("orbital_position")
	if isinstance(op, int) and 0 <= op <= 3600:
		parts.append("%.1f°%s" % ((op if op <= 1800 else 3600 - op) / 10.0, "E" if op <= 1800 else "W"))
	return tuner, " ".join(parts)


def name(ref):
	try:
		from ServiceReference import ServiceReference
		return ServiceReference(ref).getServiceName() or ref.toString()
	except Exception:
		return str(ref)


def holders(session):
	"""-> [(tuner letter, what, tuning)]"""
	out = []
	nav = session.nav
	try:
		cur = nav.getCurrentService()
		ref = nav.getCurrentlyPlayingServiceReference()
		if cur:
			t, tx = tuning(cur.frontendInfo())
			if t is not None:
				out.append((letter(t), "القناة اللي بتتفرج عليها: %s" % name(ref), tx))
	except Exception:
		pass
	# recordings, streams and anything a plugin opened with recordService()
	running = []
	try:
		running = [t for t in nav.RecordTimer.timer_list if getattr(t, "record_service", None) is not None]
	except Exception:
		pass
	try:
		from Components.Sources.StreamService import StreamServiceList
	except Exception:
		StreamServiceList = []
	try:
		recs = nav.pnav.getRecordings(False) if getattr(nav, "pnav", None) else []
	except Exception:
		recs = []

	def same(a, b):
		for x, y in ((a, b), (getattr(a, "__deref__", lambda: a)(), getattr(b, "__deref__", lambda: b)())):
			try:
				if x == y:
					return True
			except Exception:
				pass
		return False
	for rec in recs or []:
		try:
			t, tx = tuning(rec.frontendInfo())
		except Exception:
			t, tx = None, ""
		timer = next((x for x in running if same(x.record_service, rec)), None)
		stream = False
		try:
			stream = rec.__deref__() in StreamServiceList
		except Exception:
			pass
		if timer is None and not stream and running:
			timer = running[0]                   # could not tell them apart: a recording is running
		if timer is not None:
			if timer in running:
				running.remove(timer)
			try:
				ch = timer.service_ref.getServiceName()
			except Exception:
				ch = ""
			what = "تسجيل: %s%s" % (timer.name or "", (" (%s)" % ch) if ch else "")
			if getattr(timer, "description", "") == "مقطع من NileGlass":
				what += "  · من زر التصوير"
		elif stream:
			what = "بث لجهاز تاني (موبايل / تلفزيون)"
		else:
			what = "حاجة شغالة في الخلفية (بلوجين: EPG / بث / IPTV)"
		out.append((letter(t), what, tx))
	try:
		from enigma import eStreamServer
		srv = eStreamServer.getInstance()
		for c in (srv.getConnectedClients() if srv else []):
			out.append(("—", "بث HTTP لـ %s: %s" % (c[0], name(c[1]) if not isinstance(c[1], str) else c[1]), ""))
	except Exception:
		pass
	try:
		if getattr(session, "pipshown", False) and getattr(session, "pip", None):
			pr = session.pip.getCurrentService()
			out.append(("?", "صورة داخل صورة (PiP): %s" % (name(pr) if pr else ""), ""))
	except Exception:
		pass
	return out


def text(session):
	rows = holders(session)
	lines = ["مين ماسك الموالفات دلوقتي:", ""]
	if not rows:
		lines.append("مفيش حاجة غير القناة اللي بتتفرج عليها.")
	for tuner, what, tx in rows:
		lines.append("موالف %s   %s%s" % (tuner, what, ("   ·   " + tx) if tx else ""))
	lines += ["", "الموالفات اللي على كابل واحد بتاخد قطبية واحدة في نفس الوقت.",
		"لو قناة مش راضية تيجي، شوف هنا مين ماسك قطبية تانية على نفس الكابل ووقّفه.",
		"NileGlass نفسه مش بيمسك موالف، إلا لو طلبت تسجيل (زر التصوير أو صفحة الفيلم)."]
	return "\n".join(lines)


def openScreen(session):
	from .textlines import NileGlassLines
	session.open(NileGlassLines, text(session), "مين ماسك الموالفات؟")
