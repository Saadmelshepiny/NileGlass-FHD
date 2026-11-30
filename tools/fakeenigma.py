"""A stand-in for the C++ 'enigma' module, permissive enough to import and run
enigma2's real Python (Screen, ActionMap, GUIComponent, Sources, skin ...) here.
Every name is a class; every method returns a quiet object.  eTimer keeps its
callbacks so a test can fire them; eActionMap is strict like the real one
(unbinding what was not bound raises, where the real one stops the receiver)."""
import sys
import types


class QuietMeta(type):
	def __getattr__(cls, name):
		if name.startswith("__") and name.endswith("__"):
			raise AttributeError(name)
		if name == "getInstance":
			return lambda *a, **k: Quiet()
		return 0 if (name.isupper() or name[:1].islower() and name[1:2].isupper() is False and "_" in name) else Quiet()


class Quiet(metaclass=QuietMeta):
	"""an object that accepts anything"""
	def __init__(self, *a, **k): pass
	def __call__(self, *a, **k): return Quiet()
	def __getattr__(self, name):
		if name.startswith("__") and name.endswith("__"):
			raise AttributeError(name)
		return Quiet()
	def __iter__(self): return iter(())
	def __len__(self): return 0
	def __bool__(self): return True
	def __int__(self): return 0
	def __index__(self): return 0
	def __float__(self): return 0.0
	def __str__(self): return ""
	def __getitem__(self, k): return Quiet()
	def __setitem__(self, k, v): pass
	def __contains__(self, k): return False
	def __eq__(self, o): return self is o
	def __hash__(self): return id(self)
	def __lt__(self, o): return False
	def __gt__(self, o): return False
	def __le__(self, o): return True
	def __ge__(self, o): return True
	def __add__(self, o): return o if isinstance(o, (int, float, str)) else 0
	__radd__ = __add__
	def __sub__(self, o): return 0
	__rsub__ = __mul__ = __rmul__ = __truediv__ = __floordiv__ = __mod__ = __or__ = __ror__ = __and__ = __sub__
	def get(self, *a): return a[1] if len(a) > 1 else Callback()


class Fatal(Exception):
	"""what is an eFatal (the receiver stops) on the real box"""


class Callback(list):
	"""a signal's list of functions; removing one that is not there is quiet (the stand-in keeps no state)"""
	def get(self): return self

	def remove(self, x):
		if x in self:
			list.remove(self, x)


class eTimer:
	all = []

	def __init__(self):
		self.callback = Callback()
		self.timeout = Quiet()
		self.active = False
		eTimer.all.append(self)

	def start(self, ms, single=False): self.active = True; self.ms = ms
	def startLongTimer(self, s): self.active = True
	def stop(self): self.active = False
	def isActive(self): return self.active
	def changeInterval(self, ms): self.ms = ms

	def fire(self):
		for fn in list(self.callback):
			fn()


class eActionMap:
	inst = None

	def __init__(self): self.b = []

	@classmethod
	def getInstance(cls):
		cls.inst = cls.inst or eActionMap()
		return cls.inst

	def bindAction(self, ctx, prio, fn): self.b.append((ctx, fn))

	def unbindAction(self, ctx, fn):
		for i, (c, f) in enumerate(self.b):
			if f == fn:
				del self.b[i]
				return
		raise Fatal("unbindAction with illegal python reference")

	def __getattr__(self, name): return Quiet()


class _Size:
	def width(self): return 1920
	def height(self): return 1080


class _Desktop(Quiet):
	def size(self): return _Size()


class Module(types.ModuleType):
	def __getattr__(self, name):
		if name.startswith("__"):
			raise AttributeError(name)
		if name.isupper() or (name[:1].islower() and not name.startswith("e") and not name.startswith("g") and not name.startswith("i")):
			val = 0 if name.isupper() or name.startswith(("RT_", "BT_")) else Quiet()
		else:
			val = QuietMeta(name, (Quiet,), {})
		setattr(self, name, val)
		return val


class _Missing:
	"""modules that exist only on the box (generated or compiled): a permissive stand-in"""
	PREFIXES = ("Components.", "Tools.", "Screens.", "Plugins.", "boxbranding", "process", "Navigation", "RecordTimer", "PowerTimer", "ServiceReference", "keyids", "e2reactor", "twisted")

	def find_spec(self, name, path=None, target=None):
		if not name.startswith(self.PREFIXES):
			return None
		import importlib.machinery
		return importlib.machinery.ModuleSpec(name, self, is_package=True)

	def create_module(self, spec):
		m = Module(spec.name)
		m.__path__ = []
		m.__ng_fake__ = True
		return m

	def exec_module(self, module):
		pass


def install(root=None):
	"""root: a folder that stands for / (made when missing) so enigma2's own start code finds its folders"""
	import os
	import tempfile
	root = root or os.path.join(tempfile.gettempdir(), "ng-fakeroot")
	for d in ("usr/share/enigma2/po", "usr/share/enigma2/countries", "usr/lib/enigma2/python/Plugins", "etc/enigma2", "usr/share/fonts", "media/hdd", "tmp"):
		os.makedirs(os.path.join(root, d), exist_ok=True)
	m = Module("enigma")
	m.fakeRoot = root
	m.eTimer = eTimer
	m.eActionMap = eActionMap
	m.getDesktop = lambda n=0: _Desktop()
	m.Fatal = Fatal

	class eEnv:
		@staticmethod
		def resolve(path):
			for a, b in (("${datadir}", "/usr/share"), ("${libdir}", "/usr/lib"), ("${sysconfdir}", "/etc"), ("${localstatedir}", "/var"), ("${bindir}", "/usr/bin"), ("${sbindir}", "/usr/sbin")):
				path = path.replace(a, root + b)
			return path
	m.eEnv = eEnv
	for n in ("RT_HALIGN_LEFT", "RT_HALIGN_RIGHT", "RT_HALIGN_CENTER", "RT_VALIGN_CENTER", "RT_VALIGN_TOP", "RT_VALIGN_BOTTOM", "RT_WRAP", "BT_SCALE", "BT_KEEP_ASPECT_RATIO", "BT_HALIGN_CENTER", "BT_VALIGN_CENTER"):
		setattr(m, n, 0)
	sys.modules["enigma"] = m
	sys.meta_path.append(_Missing())
	# heavy start-up modules that are not what is tested: permissive stand-ins
	for name in ("Components.SystemInfo", "Components.Harddisk", "Components.Language", "Tools.LoadPixmap", "Components.Network", "Components.NimManager",
			"Screens.Standby", "Screens.InfoBar", "Screens.InfoBarGenerics", "Screens.MovieSelection", "Screens.VirtualKeyBoard", "Components.PluginComponent"):
		fm = Module(name)
		fm.__ng_fake__ = True
		sys.modules[name] = fm
	sys.modules["Components.SystemInfo"].SystemInfo = {}
	sys.modules["Screens.Standby"].inStandby = None
	sys.modules["Components.SystemInfo"].BoxInfo = Quiet()
	sk = Module("skin")
	sk.GUI_SKIN_ID, sk.DISPLAY_SKIN_ID = 0, 1
	sk.applyAllAttributes = lambda *a, **k: None
	sk.menus, sk.screens, sk.setups, sk.domScreens = {}, {}, {}, {}
	sk.parseColor = lambda c: Quiet()
	sk.parameters, sk.fonts, sk.colors = {}, {}, {}
	sk.applySkinFactor = lambda *a: a[0] if len(a) == 1 else a
	sk.parseScale = lambda v: int(v) if str(v).lstrip("-").isdigit() else 0
	sys.modules["skin"] = sk
	import builtins
	builtins._ = lambda s: s
	builtins.ngettext = lambda a, b, n: a if n == 1 else b
	builtins.pgettext = lambda c, s: s
	return m
