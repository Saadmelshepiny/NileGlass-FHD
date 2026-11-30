# -*- coding: utf-8 -*-
# NileGlass FHD - fuses for the skin's changes to the image's own screens.
#
# Every place where the skin adds something to a screen of the image (the Blue
# Panel's emu arrows, the package list's cards ...) has a fuse.  When that code
# fails - or the screen it was added to does not open - the fuse blows: the
# addition is left out from then on and the screen is the image's own again.
# A missing extra instead of a dead button.  A blown fuse is listed in the skin
# doctor and resets with the next skin version.

import json
import os

FILE = "/etc/enigma2/NileGlass_FHD/fuses.json"
_state = None


def _version():
	try:
		from Plugins.Extensions.NileGlassSetup.updater import installedVersion
		return installedVersion()
	except Exception:
		return "?"


def load():
	global _state
	if _state is None:
		try:
			with open(FILE, encoding="utf-8") as f:
				_state = json.load(f)
		except Exception:
			_state = {}
		if _state.get("version") != _version():
			_state = {"version": _version(), "blown": {}}
	return _state


def ok(name):
	return name not in load()["blown"]


def blown():
	return dict(load()["blown"])


def blow(name, err=""):
	st = load()
	if name in st["blown"]:
		return
	st["blown"][name] = str(err)[:200]
	print("[NileGlass] fuse blown: %s (%s)" % (name, err))
	try:
		os.makedirs(os.path.dirname(FILE), exist_ok=True)
		tmp = FILE + ".tmp"
		with open(tmp, "w", encoding="utf-8") as f:
			json.dump(st, f, ensure_ascii=False)
		os.replace(tmp, FILE)
	except Exception as e:
		print("[NileGlass] fuse:", e)
	try:
		from Components import NileGlassNotices as N
		N.add("السكين", "اتقفلت إضافة السكين على شاشة: %s" % name, "الشاشة رجعت لشكلها الأصلي. التفاصيل في طبيب السكين.", "warn", False, "fuse:%s:%s" % (st["version"], name))
	except Exception:
		pass


def reset():
	st = load()
	st["blown"] = {}
	try:
		os.remove(FILE)
	except OSError:
		pass


def hook(cls, name, extra):
	"""add `extra(screen)` after the screen's own __init__, behind the fuse `name`.
	extra fails -> fuse; the screen then fails to build (applySkin) -> fuse."""
	if getattr(cls, "_ngFuse_" + name, False):
		return
	origInit = cls.__init__

	def __init__(self, *args, **kwargs):
		origInit(self, *args, **kwargs)
		if not ok(name):
			return
		try:
			extra(self)
			self.__dict__.setdefault("_ngHooks", []).append(name)
		except Exception as err:
			blow(name, err)
	cls.__init__ = __init__
	if not getattr(cls, "_ngFuseSkin", False):
		own = cls.__dict__.get("applySkin")

		def applySkin(self, *args, **kwargs):
			try:
				if own is not None:
					return own(self, *args, **kwargs)
				return super(cls, self).applySkin(*args, **kwargs)      # looked up now: later patches of Screen stay in
			except Exception as err:
				for n in self.__dict__.get("_ngHooks", []) or []:
					blow(n, "screen did not open: %s" % err)
				raise
		cls.applySkin = applySkin
		cls._ngFuseSkin = True
	setattr(cls, "_ngFuse_" + name, True)
