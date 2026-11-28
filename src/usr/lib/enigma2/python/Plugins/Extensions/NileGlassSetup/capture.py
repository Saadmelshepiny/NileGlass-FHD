# -*- coding: utf-8 -*-
# NileGlass FHD - screenshots and screen videos.
#
#   pictures      1 to 10 shots, one a second, PNG (lossless, the full 1920x1080
#                 screen: picture + menus) - with aio-grab, part of every image
#   channel video 10 to 60 s of the channel as it is broadcast (best quality,
#                 with sound, no menus): an ordinary recording, .ts in your
#                 recordings folder
#   screen video  10 to 60 s of the whole screen with the menus, as fast as the
#                 box can take pictures (about 2-4 a second, no sound) -> .mp4
#                 when ffmpeg is installed, else the pictures in a folder
# The menu closes first and the capture starts a second later, so it is not in
# the pictures.  Everything runs in the background; a short note says where
# the files are.

import os
import shutil
import subprocess
import threading
import time

SHOTS = (1, 2, 3, 5, 10)
SECONDS = (10, 20, 30, 45, 60)
GRAB = ("/usr/bin/grab", "/usr/sbin/grab", "/bin/grab")
_busy = {"on": False}


def grabTool():
	for p in GRAB:
		if os.path.isfile(p):
			return p
	return shutil.which("grab")


def folder():
	try:
		from Components.NileGlassCore import confGet
		d = confGet("extras", "capture_dir", "")
	except Exception:
		d = ""
	if not d:
		for m in ("/media/hdd", "/media/usb", "/media/mmc"):
			if os.path.ismount(m):
				d = os.path.join(m, "NileGlass", "screenshots")
				break
		else:
			d = "/tmp/NileGlass/screenshots"
	os.makedirs(d, exist_ok=True)
	return d


def stamp():
	return time.strftime("%Y%m%d_%H%M%S")


def grabCmd(path, fmt="png"):
	"""the whole screen (video + menus) at the screen's resolution"""
	tool = grabTool() or "grab"
	if fmt == "png":
		return [tool, "-q", "-d", "-p", path]
	return [tool, "-q", "-d", "-j", "95", path]


def run(cmd, timeout=20):
	try:
		return subprocess.run(cmd, capture_output=True, timeout=timeout).returncode == 0
	except Exception as err:
		print("[NileGlass] capture:", err)
		return False


def note(title, body="", level="ok"):
	def show():
		try:
			from Components import NileGlassNotices as N
			N.add("لقطة الشاشة", title, body, level, True)
		except Exception:
			try:
				from Tools import Notifications
				from Screens.MessageBox import MessageBox
				Notifications.AddPopup(title + ("\n" + body if body else ""), MessageBox.TYPE_INFO, 6, "NileGlassCapture")
			except Exception as err:
				print("[NileGlass] capture note:", err)
	try:
		from twisted.internet import reactor
		reactor.callFromThread(show)
	except Exception:
		show()


def background(fn, *args):
	if _busy["on"]:
		note("فيه تصوير شغال", "استنى لما يخلص.", "warn")
		return False
	_busy["on"] = True

	def go():
		try:
			fn(*args)
		finally:
			_busy["on"] = False
	threading.Thread(target=go, name="NileGlass-capture", daemon=True).start()
	return True


# ---------------------------------------------------------------- pictures
def shots(count=1, every=1.0, fmt="png", out=None, cmd=None):
	"""-> list of files written"""
	out = out or folder()
	base = stamp()
	done = []
	for i in range(count):
		t0 = time.time()
		path = os.path.join(out, "%s%s.%s" % (base, ("_%02d" % (i + 1)) if count > 1 else "", "png" if fmt == "png" else "jpg"))
		if (cmd or run)(grabCmd(path, fmt)) and os.path.exists(path):
			done.append(path)
		if i + 1 < count:
			time.sleep(max(0.0, every - (time.time() - t0)))
	return done


def _shotsJob(count):
	if not grabTool():
		note("مش لاقي برنامج التصوير (grab)", "ثبّته: opkg install aio-grab", "error")
		return
	files = shots(count)
	if files:
		note("اتصوّرت %d صورة" % len(files), os.path.dirname(files[0]))
	else:
		note("التصوير ما نفعش", "", "error")


# ---------------------------------------------------------------- screen video
def screenFrames(seconds, out, cmd=None):
	"""pictures as fast as the box can, for `seconds` -> (count, real frames a second)"""
	os.makedirs(out, exist_ok=True)
	t0 = time.time()
	n = 0
	while time.time() - t0 < seconds:
		path = os.path.join(out, "%05d.jpg" % (n + 1))
		if (cmd or run)(grabCmd(path, "jpg"), 10) and os.path.exists(path):
			n += 1
	took = max(0.1, time.time() - t0)
	return n, n / took


def encodeCmd(frames, fps, target):
	ff = shutil.which("ffmpeg") or "/usr/bin/ffmpeg"
	return ["nice", "-n", "19", ff, "-y", "-loglevel", "error", "-framerate", "%.3f" % max(0.5, fps),
		"-i", os.path.join(frames, "%05d.jpg"), "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-pix_fmt", "yuv420p", target]


def _screenJob(seconds):
	if not grabTool():
		note("مش لاقي برنامج التصوير (grab)", "ثبّته: opkg install aio-grab", "error")
		return
	out = folder()
	name = "screen_" + stamp()
	frames = os.path.join(out, name)
	n, fps = screenFrames(seconds, frames)
	if not n:
		note("تسجيل الشاشة ما نفعش", "", "error")
		return
	if shutil.which("ffmpeg") or os.path.exists("/usr/bin/ffmpeg"):
		target = os.path.join(out, name + ".mp4")
		if run(encodeCmd(frames, fps, target), timeout=1800) and os.path.exists(target):
			shutil.rmtree(frames, ignore_errors=True)
			note("اتسجّلت الشاشة %d ثانية" % seconds, "%s  (%.1f صورة في الثانية، من غير صوت)" % (target, fps))
			return
	note("اتسجّلت الشاشة %d ثانية كصور" % seconds, "%d صورة في %s\nعشان تبقى فيديو MP4 ثبّت ffmpeg: opkg install ffmpeg" % (n, frames), "warn")


# ---------------------------------------------------------------- channel video
def channelVideo(session, seconds):
	"""an ordinary recording of what is playing, now until now + seconds"""
	try:
		from RecordTimer import RecordTimerEntry, AFTEREVENT
		from ServiceReference import ServiceReference
		ref = session.nav.getCurrentlyPlayingServiceOrGroup() if hasattr(session.nav, "getCurrentlyPlayingServiceOrGroup") else session.nav.getCurrentlyPlayingServiceReference()
		parts = ref.toString().split(":") if ref is not None else []
		if not parts or (len(parts) > 10 and parts[10].startswith("/")):
			raise RuntimeError("مفيش قناة شغالة (التسجيلات نفسها مش بتتسجل تاني)")
		now = int(time.time())
		name = "مقطع %s" % time.strftime("%H:%M:%S")
		timer = RecordTimerEntry(ServiceReference(ref), now, now + int(seconds), name, "مقطع من NileGlass", None, afterEvent=AFTEREVENT.NONE)
		conflicts = session.nav.RecordTimer.record(timer)
		if conflicts:
			raise RuntimeError("مفيش موالف فاضي للتسجيل دلوقتي")
		note("بيسجّل القناة %d ثانية" % seconds, "هيبقى في التسجيلات باسم: %s" % name)
		return True
	except Exception as err:
		note("تسجيل القناة ما نفعش", str(err), "error")
		return False


# ---------------------------------------------------------------- the menu
_timers = []


def later(session, fn, *args):
	"""a second after the menu is gone"""
	from enigma import eTimer
	t = eTimer()

	def go():
		t.stop()
		if t in _timers:
			_timers.remove(t)
		fn(*args)
	t.callback.append(go)
	_timers.append(t)
	t.start(1000, True)


def quickShot(session, **kwargs):
	later(session, background, _shotsJob, 1)


def openMenu(session, **kwargs):
	from Screens.ChoiceBox import ChoiceBox
	items = [("صورة واحدة (PNG بأعلى جودة)", ("shots", 1)), ("كذا صورة ورا بعض (صورة كل ثانية)", ("many", None)),
		("فيديو القناة (أعلى جودة، بالصوت، من غير القوائم)", ("channel", None)),
		("فيديو الشاشة كلها بالقوائم (من غير صوت)", ("screen", None))]

	def chosen(c):
		if not c:
			return
		what, n = c[1]
		if what == "shots":
			later(session, background, _shotsJob, n)
		elif what == "many":
			session.openWithCallback(lambda x: x and later(session, background, _shotsJob, x[1]), ChoiceBox, title="كام صورة؟",
				list=[("%d صور" % k if k > 2 else ("صورتين" if k == 2 else "صورة"), k) for k in SHOTS if k > 1])
		elif what == "channel":
			session.openWithCallback(lambda x: x and channelVideo(session, x[1]), ChoiceBox, title="مدة فيديو القناة",
				list=[("%d ثانية" % s if s < 60 else "دقيقة", s) for s in SECONDS])
		elif what == "screen":
			session.openWithCallback(lambda x: x and later(session, background, _screenJob, x[1]), ChoiceBox, title="مدة تسجيل الشاشة",
				list=[("%d ثانية" % s if s < 60 else "دقيقة", s) for s in SECONDS])
	session.openWithCallback(chosen, ChoiceBox, title="لقطة شاشة / تسجيل  ·  بيتحفظ في %s" % folder(), list=items)
