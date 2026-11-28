#!/usr/bin/env python3
"""Button setup: choosing a function and saving with green must never unbind the
global key map with a function it was not bound with (eFatal -> the receiver
stops: the 28/11 crash).  The real enigma2 ActionMap, a strict fake eActionMap.
argv: PYROOT [BH_PY]"""
import importlib.util, os, sys, types
PY = sys.argv[1]
BH = sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.path.dirname(__file__), "..", "src/bh/lib/python")
fails = []


def check(name, ok, extra=""):
	print(("PASS " if ok else "FAIL ") + name, "" if ok else extra)
	if not ok:
		fails.append(name)


class Fatal(Exception):
	pass


class EAM:
	inst = None

	def __init__(self):
		self.b = []

	@classmethod
	def getInstance(cls):
		cls.inst = cls.inst or EAM()
		return cls.inst

	def bindAction(self, ctx, prio, fn):
		self.b.append((ctx, fn))

	def unbindAction(self, ctx, fn):
		for i, (c, f) in enumerate(self.b):
			if f == fn:
				del self.b[i]
				return
		raise Fatal("unbindAction with illegal python reference")

	def unbindNativeKey(self, *a): pass
	def bindKey(self, *a): pass


sys.modules["enigma"] = types.SimpleNamespace(eActionMap=EAM)
sys.modules["Tools"] = types.ModuleType("Tools")
sys.modules["Tools.KeyBindings"] = types.SimpleNamespace(queryKeyBinding=lambda c, a: True)
spec = importlib.util.spec_from_file_location("Components.ActionMap", os.path.join(BH, "Components/ActionMap.py"))
sys.modules["Components"] = types.ModuleType("Components")
AM = importlib.util.module_from_spec(spec); sys.modules["Components.ActionMap"] = AM; spec.loader.exec_module(AM)
g = AM.ActionMap(["GlobalActions"], {"power": lambda: 1})
g.execBegin()                                          # bound at start, before the skin
sys.modules["GlobalActions"] = types.SimpleNamespace(globalActionMap=g)


class Screen:
	def __init__(self): self.onShown, self.onClose = [], []


bs = types.ModuleType("Screens.ButtonSetup")
bs.globalActionMap = g
bs.iterPlugins = lambda *a: iter(())


class ButtonSetup(Screen):
	def disableKeyMap(self): g.setEnabled(False)
	def enableKeyMap(self): g.setEnabled(True)


class ButtonSetupSelect(Screen):
	def disableKeyMap(self): g.setEnabled(False)
	def enableKeyMap(self): g.setEnabled(True)
bs.ButtonSetup, bs.ButtonSetupSelect = ButtonSetup, ButtonSetupSelect
sys.modules["Screens"] = types.ModuleType("Screens"); sys.modules["Screens.ButtonSetup"] = bs
pkg = types.ModuleType("ngs"); pkg.__path__ = [os.path.join(PY, "Plugins/Extensions/NileGlassSetup")]; sys.modules["ngs"] = pkg
spec = importlib.util.spec_from_file_location("ngs.safety", os.path.join(pkg.__path__[0], "safety.py"))
S = importlib.util.module_from_spec(spec); sys.modules["ngs.safety"] = S; spec.loader.exec_module(S)
S.patchActionMap()
S.patchButtonSetup(bs)

# a plugin replaces the global key map's function while it is bound (what some do)
g.action = lambda ctx, act: 0


def run():
	a, b = ButtonSetup(), ButtonSetupSelect()
	a.disableKeyMap()            # list of buttons shown
	b.enableKeyMap()             # the function list shown
	b.disableKeyMap()            # green: save and close
	a.disableKeyMap()            # back on the list
	a.enableKeyMap()             # closed
try:
	run(); run()
	check("button setup + green save: no eFatal", True)
except Fatal as err:
	check("button setup + green save: no eFatal", False, err)
check("global keys answer again afterwards", g.actions and "power" in g.actions, g.actions)
try:
	g.setEnabled(False); g.setEnabled(True)
	check("global key map can still be switched off and on", True)
except Fatal as err:
	check("global key map can still be switched off and on", False, err)
print("\n%d failed" % len(fails) if fails else "\nall passed")
sys.exit(1 if fails else 0)
