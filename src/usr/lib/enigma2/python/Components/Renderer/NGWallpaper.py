# -*- coding: utf-8 -*-
# NileGlass FHD - a wallpaper behind the menus (style "wallpaper").
#   <widget source="Title" render="NGWallpaper" position="0,0" size="1920,1080" zPosition="-21"/>
# The picture is decoded once and kept (the next menus show it at once).
# "daily" takes another picture of the folders every day.

import os
import time

from enigma import ePixmap, BT_SCALE

from Components.Renderer.Renderer import Renderer

FOLDERS = ("/etc/enigma2/NileGlass_FHD/wallpapers", "/media/hdd/NileGlass/wallpapers", "/media/usb/NileGlass/wallpapers",
	"/usr/share/enigma2/NileGlass_FHD/wallpapers")
EXT = (".jpg", ".jpeg", ".png")
_cache = {}


def pictures(folders=FOLDERS):
	"""[(name, path)] of every wallpaper, the user's own first"""
	out, seen = [], set()
	for d in folders:
		try:
			for n in sorted(os.listdir(d)):
				if n.lower().endswith(EXT) and n not in seen:
					seen.add(n)
					out.append((n, os.path.join(d, n)))
		except Exception:
			continue
	return out


def chosen(value=None, now=None, folders=FOLDERS):
	"""the path for the style value: '' -> None, 'daily' -> one per day, else that file"""
	if value is None:
		try:
			from Components.NileGlassCore import confGet
			value = confGet("style", "wallpaper", "")
		except Exception:
			value = ""
	value = (value or "").strip()
	if not value:
		return None
	pics = pictures(folders)
	if not pics:
		return None
	if value == "daily":
		return pics[time.localtime(now or time.time()).tm_yday % len(pics)][1]
	for n, p in pics:
		if n == value:
			return p
	return None


class NGWallpaper(Renderer):
	GUI_WIDGET = ePixmap

	def __init__(self):
		Renderer.__init__(self)
		self.path = None

	def postWidgetCreate(self, instance):
		try:
			instance.setPixmapScale(BT_SCALE)
		except Exception:
			pass
		self.show_()

	def changed(self, what):
		self.show_()

	def show_(self):
		if not self.instance:
			return
		p = chosen()
		if p == self.path:
			return
		self.path = p
		if not p:
			self.instance.hide()
			return
		pm = _cache.get(p)
		if pm is None:
			from Tools.LoadPixmap import LoadPixmap
			pm = LoadPixmap(p, cached=False)
			_cache.clear()          # one picture kept decoded
			_cache[p] = pm
		if pm:
			self.instance.setPixmap(pm)
			self.instance.show()
