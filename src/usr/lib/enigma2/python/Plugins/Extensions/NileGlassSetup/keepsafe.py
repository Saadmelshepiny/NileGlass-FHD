# -*- coding: utf-8 -*-
# NileGlass FHD - settings that survive a new image.
#
# The automatic copies of nileglass.conf (doctor.snapshot: before an update,
# after saving, before a fix) are kept in /etc - and a new image wipes /etc.
# So every copy is ALSO written to the hard disk / USB stick:
#     /media/hdd/NileGlass/backup/auto/<date>_v<version>_<why>.conf   (the last 10)
# After a new image (/etc/enigma2/NileGlass_FHD is gone) the skin looks there
# and, when it finds settings different from the current ones, ASKS whether to
# bring them back.  Nothing is restored without a yes.  Until that question is
# answered nothing is copied out, so the fresh default settings can never push
# the old ones out of the disk.

import glob
import os
import shutil
import time

CONF = "/etc/enigma2/nileglass.conf"
USER_DIR = "/etc/enigma2/NileGlass_FHD"
MARK = os.path.join(USER_DIR, "keepsafe.seen")
MOUNTS = ("/media/hdd", "/media/usb", "/media/mmc")
KEEP = 10
LCD_SKIN = "NileGlass_LCD/skin_display.xml"
_timers = []


def _local(m):
	try:
		from Components.NileGlassCore import isLocalMount
		return isLocalMount(m)
	except Exception:
		return os.path.ismount(m)


def outerDirs(mounts=MOUNTS, check=None):
	"""the backup folders on the disks that are there (local disks only)"""
	check = check or _local
	return [os.path.join(m, "NileGlass", "backup") for m in mounts if os.path.isdir(m) and check(m)]


def _same(a, b):
	try:
		with open(a, "rb") as fa, open(b, "rb") as fb:
			return fa.read() == fb.read()
	except OSError:
		return False


def mirror(path, dirs=None, mark=MARK):
	"""copy one snapshot to the disk(s); -> list of written files"""
	if not os.path.isfile(mark):          # the after-new-image question is not answered yet
		return []
	out = []
	for d in (outerDirs() if dirs is None else dirs):
		auto = os.path.join(d, "auto")
		try:
			os.makedirs(auto, exist_ok=True)
			old = sorted(glob.glob(os.path.join(auto, "*.conf")), reverse=True)
			if old and _same(old[0], path):
				continue
			dst = os.path.join(auto, os.path.basename(path))
			shutil.copy2(path, dst)          # keeps the date of the copy
			out.append(dst)
			for p in sorted(glob.glob(os.path.join(auto, "*.conf")), reverse=True)[KEEP:]:
				try:
					os.remove(p)
				except OSError:
					pass
		except Exception as err:
			print("[NileGlass] keepsafe:", err)
	return out


def candidates(dirs=None, conf=CONF):
	"""copies on the disks that differ from the settings now, newest first: [(path, mtime)]"""
	found = []
	for d in (outerDirs() if dirs is None else dirs):
		for p in glob.glob(os.path.join(d, "auto", "*.conf")) + [os.path.join(d, "nileglass.conf")]:
			if os.path.isfile(p) and not _same(p, conf):
				found.append((p, os.path.getmtime(p)))
	found.sort(key=lambda x: -x[1])
	return found


def fresh(conf=CONF, snapDir=USER_DIR + "/snapshots", now=None):
	"""looks like a new image: no automatic copies in /etc and the settings file is new"""
	if glob.glob(os.path.join(snapDir, "*.conf")):
		return False
	try:
		return (now or time.time()) - os.path.getmtime(conf) < 3 * 86400
	except OSError:
		return True


def needsQuestion(mark=MARK):
	return not os.path.isfile(mark)


def setMark(mark=MARK):
	try:
		os.makedirs(os.path.dirname(mark), exist_ok=True)
		with open(mark, "w") as f:
			f.write(time.strftime("%Y-%m-%d %H:%M:%S\n"))
	except OSError as err:
		print("[NileGlass] keepsafe mark:", err)


def lcdWanted(conf=CONF):
	try:
		from configparser import ConfigParser
		cp = ConfigParser()
		cp.read(conf, encoding="utf-8")
		return cp.get("extras", "lcd", fallback="").strip().lower() in ("1", "true", "yes", "on")
	except Exception:
		return False


def restore(src, conf=CONF):
	"""put a copy back and write the look and the front display from it -> True when the GUI must restart"""
	try:
		from .doctor import snapshot
		snapshot("manual")
	except Exception:
		pass
	shutil.copyfile(src, conf)
	try:
		from Components import NileGlassStyle as Style
		Style.apply()
	except Exception as err:
		print("[NileGlass] keepsafe style:", err)
	if lcdWanted(conf):
		try:
			from Components import NileGlassLcd as Lcd
			Lcd.write(Lcd.read(conf))
			from Components.config import config
			if config.skin.display_skin.value != LCD_SKIN:
				config.skin.display_skin.value = LCD_SKIN
				config.skin.display_skin.save()
				config.save()
		except Exception as err:
			print("[NileGlass] keepsafe lcd:", err)
	return True


def _when(t):
	return time.strftime("%d/%m/%Y %H:%M", time.localtime(t))


def offer(session):
	"""after a new image: ask once whether to bring the settings back from the disk"""
	if not needsQuestion():
		return
	found = candidates() if fresh() else []
	setMark()
	try:
		from .doctor import snapshots
		for p, _t in reversed(snapshots()):     # the copies made so far go to the disk too
			mirror(p)
	except Exception:
		pass
	if not found:
		return
	src, mt = found[0]
	from Screens.MessageBox import MessageBox

	def answer(yes):
		if not yes:
			return
		try:
			restore(src)
		except Exception as err:
			session.open(MessageBox, "الإرجاع ما نفعش: %s" % err, MessageBox.TYPE_ERROR)
			return

		def restart(ok):
			if ok:
				from Screens.Standby import TryQuitMainloop
				session.open(TryQuitMainloop, 3)
		session.openWithCallback(restart, MessageBox, "رجعت الإعدادات (والشاشة الأمامية).\nإعادة تشغيل الواجهة دلوقتي عشان الشكل يتطبّق؟", MessageBox.TYPE_YESNO)
	session.openWithCallback(answer, MessageBox,
		"لقيت إعدادات NileGlass القديمة على الهارد\n(محفوظة %s)\n\nالظاهر إنك نزّلت صورة جديدة. نرجّعها؟\nالإعدادات الحالية هتتحفظ نسخة منها الأول." % _when(mt),
		MessageBox.TYPE_YESNO)


def start(session, delay=25000):
	"""a little after the start, when the screen is free"""
	if not needsQuestion():
		return
	from enigma import eTimer
	t = eTimer()

	def go():
		t.stop()
		if t in _timers:
			_timers.remove(t)
		try:
			offer(session)
		except Exception as err:
			print("[NileGlass] keepsafe:", err)
	t.callback.append(go)
	_timers.append(t)
	t.start(delay, True)
