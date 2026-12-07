# -*- coding: utf-8 -*-
# NileGlass FHD - settings screen (Plugins menu) + nightly poster download.
#
#   * look: accent colour, transparency, font, text size, infobar layout (live preview)
#   * posters: TMDB key, language, cache, quality, nightly download of the bouquets
#   * weather: city list
#   * yellow = test (key, internet, cache, recent errors)
#   * blue   = tools (download posters now, backup / restore settings, clear cache)
# Everything is stored in /etc/enigma2/nileglass.conf.

import os
import shutil
import threading
import time

from enigma import addFont, eEPGCache, eLabel, eServiceCenter, eServiceReference, eTimer, gFont, gRGB

from Components.config import config, ConfigSelection, ConfigSelectionNumber, ConfigText, ConfigYesNo, NoSave
from Components.Label import Label
from Components.Pixmap import Pixmap
from Plugins.Plugin import PluginDescriptor
from Screens.ChoiceBox import ChoiceBox
from Screens.Console import Console
from Screens.MessageBox import MessageBox
from Screens.Setup import Setup
from Screens.Standby import TryQuitMainloop

try:
	from Components.NileGlassCore import CONF_FILE, MOUNTS, CITIES, RECENT_ERRORS, confGet, confBool, posters, weather, epgTitles, tonight, httpGet, callInUiThread, isLocalMount
except Exception:  # skin files missing - keep the plugin loadable
	CONF_FILE = "/etc/enigma2/nileglass.conf"
	MOUNTS = ("/media/hdd", "/media/usb", "/media/mmc")
	CITIES = {"alexandria": ("الإسكندرية", "Alexandria", 31.2001, 29.9187)}
	RECENT_ERRORS = []
	posters = weather = epgTitles = tonight = httpGet = None

	def confGet(section, key, default=""):
		return default

	def confBool(section, key, default=True):
		return default

	def callInUiThread(fnc, *args):
		fnc(*args)

	def isLocalMount(path):
		return False

try:
	from Components import NileGlassStyle as Style
except Exception:
	Style = None

try:
	from . import updater
except Exception:
	updater = None

SKIN_DIR = "/usr/share/enigma2/NileGlass_FHD"
FONT_DIR = "/usr/share/fonts"


def isArabic():
	try:
		return config.osd.language.value.lower().startswith("ar")
	except Exception:
		return True


AR = isArabic()


def T(en, ar):
	return ar if AR else en


LANGS = [("ar", "العربية"), ("en", "English"), ("fr", "Français"), ("de", "Deutsch"), ("tr", "Türkçe"), ("es", "Español"), ("it", "Italiano"), ("fa", "فارسی")]

TEMPLATE = """# NileGlass FHD skin settings (written by the NileGlass setup screen)
# Restart the GUI after changing this file.

[tmdb]
api_key = {api_key}
language = {language}
enabled = {tmdb_enabled}
omdb_key = {omdb_key}

[posters]
cache_dir = {cache_dir}
max_files = {max_files}
quality = {quality}
prefetch = {prefetch}
prefetch_hour = {prefetch_hour}
epg_titles = {epg_titles}
epg_titles_url = {epg_titles_url}
neighbours = {neighbours}
smart_sport = {smart_sport}
translate_epg = {translate_epg}

[weather]
city_id = {city_id}
city = {city}
latitude = {latitude}
longitude = {longitude}
units = {units}
enabled = {weather_enabled}

[update]
auto = {update_auto}
channel = {update_channel}

[extras]
hijri = {hijri}
hijri_offset = {hijri_offset}
cast = {cast}
dash = {dash}
cl_posters = {cl_posters}
bitrate_memory = {bitrate_memory}
bitrate_alert = {bitrate_alert}
studio = {studio}
line_alert = {line_alert}
auto_safe = {auto_safe}
lcd = {lcd}
lcd_prev = {lcd_prev}

[lcd]
layout = {lcd_layout}
picon = {lcd_picon}
channel_size = {lcd_channel_size}
channel_color = {lcd_channel_color}
event_size = {lcd_event_size}
event_color = {lcd_event_color}
bar_color = {lcd_bar_color}
clock_color = {lcd_clock_color}
dates = {lcd_dates}

[style]
infobar = {infobar}
accent = {accent}
transparency = {transparency}
font = {font}
font_size = {font_size}
infobar_size = {infobar_size}
title_font = {title_font}
list_size = {list_size}
epg_size = {epg_size}
desc_size = {desc_size}
card_size = {card_size}
season = {season}
text_color = {text_color}
bold_titles = {bold_titles}
outline = {outline}
direction = {direction}
translate = {translate}
channels = {channels}
sib = {sib}
menus = {menus}
menu_backdrop = {menu_backdrop}
opaque_screens = {opaque_screens}
text_finish = {text_finish}
ok_upcoming = {ok_upcoming}
lite = {lite}
square_corners = {square_corners}
look = {look}
icons = {icons}
ib_color = {ib_color}
ib_hide = {ib_hide}
wallpaper = {wallpaper}
"""


LCD_SKIN = "NileGlass_LCD/skin_display.xml"


def hasLcd():
	"""A colour front display (the Ultimo4K has 800x480)."""
	try:
		from enigma import getDesktop
		d = getDesktop(1)
		return d is not None and d.size().width() >= 300 and os.path.isfile("/usr/share/enigma2/display/" + LCD_SKIN)
	except Exception:
		return False


def applyLcd(on):
	"""Switch the image's display-skin setting (only when the user saves this
	setting). Returns True when a GUI restart is needed."""
	try:
		from Components.config import config
		item = config.skin.display_skin
		if on:
			target = LCD_SKIN
		else:
			target = confGet("extras", "lcd_prev", "") or "skin_default/skin_display.xml"
			if target == LCD_SKIN:
				target = "skin_default/skin_display.xml"
		if item.value == target:
			return False
		item.value = target
		item.save()
		config.save()
		return True
	except Exception as err:
		print("[NileGlass] front display:", err)
		return False


def cacheChoices():
	choices = [("auto", T("Automatic", "تلقائي"))]
	for m in MOUNTS:
		if os.path.isdir(m):
			choices.append((os.path.join(m, "NileGlass", "poster"), m))
	choices.append(("/tmp/NileGlass/poster", "/tmp (RAM)"))
	current = confGet("posters", "cache_dir", "auto")
	if current not in [c[0] for c in choices]:
		choices.append((current, current))
	return choices, current


def cityChoices():
	choices = [(cid, (v[0] if AR else v[1])) for cid, v in CITIES.items()]
	choices.append(("custom", T("Other city (type the name)", "مدينة أخرى (اكتب الاسم)")))
	return choices


def backupPath():
	for m in MOUNTS:
		if os.path.isdir(m) and isLocalMount(m):
			return os.path.join(m, "NileGlass", "backup", "nileglass.conf")
	return "/etc/enigma2/nileglass.conf.bak"


def findBackup():
	for m in MOUNTS:
		p = os.path.join(m, "NileGlass", "backup", "nileglass.conf")
		if os.path.isfile(p):
			return p
	return "/etc/enigma2/nileglass.conf.bak" if os.path.isfile("/etc/enigma2/nileglass.conf.bak") else None


def collectBouquetTitles(hours=8, maxServices=400):
	"""Titles of the coming programmes of all TV bouquets (in-memory EPG, fast)."""
	refs = []
	sc = eServiceCenter.getInstance()
	root = eServiceReference('1:7:1:0:0:0:0:0:0:0:FROM BOUQUET "bouquets.tv" ORDER BY bouquet')
	bouquets = sc.list(root)
	for b in (bouquets.getContent("R", True) if bouquets else None) or []:
		if not (b.flags & eServiceReference.isDirectory):
			continue
		lst = sc.list(b)
		for r in (lst.getContent("R", True) if lst else None) or []:
			if r.flags & (eServiceReference.isMarker | eServiceReference.isDirectory):
				continue
			refs.append(r.toString())
		if len(refs) >= maxServices:
			break
	epg = eEPGCache.getInstance()
	titles = []
	for ref in list(dict.fromkeys(refs))[:maxServices]:
		try:
			titles += [e[0] for e in (epg.lookupEvent(["T", (ref, 0, -1, hours * 60)]) or []) if e and e[0]]
		except Exception:
			pass
	return titles


class NileGlassSetup(Setup):
	def __init__(self, session):
		# --- look
		if Style:
			style = Style.readStyle()
			accents = [(k, Style.ACCENT_NAMES_AR[k] if AR else k.capitalize()) for k in Style.ACCENTS]
			fontsets = Style.fontChoices()
			if style["font"] not in [k for k, v in fontsets]:
				fontsets.append((style["font"], style["font"].replace("skin:", "")))
		else:
			style = {"accent": "blue", "transparency": 20, "font": "ubuntu", "font_size": 100, "infobar": "full", "infobar_size": 100, "text_color": "white",
				"bold_titles": True, "outline": False, "direction": "auto", "translate": True}
			accents, fontsets = [("blue", "blue")], [("ubuntu", "Ubuntu")]
		self.infobar = NoSave(ConfigSelection(default=style.get("infobar", "full"), choices=[("full", T("Full (signal + details)", "كامل (الإشارة والتفاصيل)")), ("compact", T("Compact", "مختصر"))]))
		hidden = [x for x in str(style.get("ib_hide", "") or "").split(",") if x]
		elems = getattr(Style, "IB_ELEMENTS", ()) if Style else ()
		self.ibCustom = NoSave(ConfigYesNo(default=bool(hidden)))
		self.ibElems = [(e, NoSave(ConfigYesNo(default=e not in hidden))) for e in elems]
		self.accent = NoSave(ConfigSelection(default=style["accent"], choices=accents))
		self.transparency = NoSave(ConfigSelection(default=str(style["transparency"]), choices=[
			("0", T("0% (solid - nothing behind)", "0% (معتم تمامًا - بدون أي خيالات)")), ("10", T("10% (almost solid)", "10% (شبه معتم)")), ("20", T("20% (default)", "20% (الافتراضي)")),
			("30", "30%"), ("40", "40%"), ("50", T("50% (very clear)", "50% (شفاف جدًا)"))]))
		self.font = NoSave(ConfigSelection(default=style["font"], choices=fontsets))
		sizes = [("80", T("Very small", "صغير جدًا")), ("90", T("Small", "صغير")), ("100", T("Normal", "عادي")), ("110", T("Large", "كبير")), ("120", T("Very large", "كبير جدًا")), ("130", T("Huge", "ضخم"))]
		self.fontSize = NoSave(ConfigSelection(default=str(style["font_size"]) if str(style["font_size"]) in dict(sizes) else "100", choices=sizes))
		self.infobarSize = NoSave(ConfigSelection(default=str(style.get("infobar_size", 100)) if str(style.get("infobar_size", 100)) in ("90", "100", "110", "120") else "100", choices=sizes[1:5]))
		# fonts and sizes per part of the skin
		self.titleFont = NoSave(ConfigSelection(default=style.get("title_font", "same") if style.get("title_font", "same") in ["same"] + [k for k, v in fontsets] else "same",
			choices=[("same", T("Same as the text", "زي خط الكتابة"))] + list(fontsets)))
		def area(key):
			v = str(style.get(key, 100))
			return NoSave(ConfigSelection(default=v if v in dict(sizes) else "100", choices=sizes))
		self.listSize, self.epgSize, self.descSize, self.cardSize = area("list_size"), area("epg_size"), area("desc_size"), area("card_size")
		self.season = NoSave(ConfigYesNo(default=bool(style.get("season", False))))
		colors = [(k, (Style.TEXT_COLOR_NAMES_AR[k] if AR else k.capitalize())) for k in Style.TEXT_COLORS] if Style else [("white", "white")]
		self.textColor = NoSave(ConfigSelection(default=style.get("text_color", "white"), choices=colors))
		self.boldTitles = NoSave(ConfigYesNo(default=bool(style.get("bold_titles", True))))
		self.outline = NoSave(ConfigYesNo(default=bool(style.get("outline", False))))
		self.direction = NoSave(ConfigSelection(default=style.get("direction", "auto"), choices=[
			("auto", T("Automatic (by menu language)", "تلقائي (حسب لغة الجهاز)")), ("rtl", T("Always right", "يمين دائمًا")), ("ltr", T("Always left", "شمال دائمًا"))]))
		self.translate = NoSave(ConfigYesNo(default=bool(style.get("translate", True))))
		self.preset = NoSave(ConfigSelection(default="none", choices=[("none", T("— keep my choices —", "— خليها زي ما هي —"))] +
			([(k, Style.PRESET_NAMES_AR[k] if AR else k.capitalize()) for k in Style.PRESETS] if Style else [])))
		self.channels = NoSave(ConfigSelection(default=style.get("channels", "posters"), choices=[
			("posters", T("Description + posters", "وصف + بوسترات")), ("simple", T("Wide list", "قائمة عريضة"))]))
		self.menus = NoSave(ConfigSelection(default=style.get("menus", "popup") if style.get("menus", "popup") in ("popup", "full") else "popup", choices=[
			("popup", T("Panel over the picture", "لوحة فوق القناة")), ("full", T("Full screen (small picture inside)", "شاشة كاملة (القناة في شاشة صغيرة)"))]))
		self.sib = NoSave(ConfigSelection(default=style.get("sib", "cinema"), choices=[
			("cinema", T("Cinema (posters row)", "سينما (صف بوسترات)")), ("classic", T("Classic (programme list)", "كلاسيك (قائمة برامج)")), ("tech", T("Technical (signal, bitrate, encryption)", "تقني (الإشارة والبت ريت والتشفير)"))]))
		self.menuBackdrop = NoSave(ConfigYesNo(default=bool(style.get("menu_backdrop", True))))
		try:
			from Components.Renderer.NGWallpaper import pictures
			walls = [(n, n.rsplit(".", 1)[0].replace("_", " ")) for n, p in pictures()]
		except Exception:
			walls = []
		wall = style.get("wallpaper", "") or ""
		wallChoices = [("", T("None", "بدون")), ("daily", T("A different one every day", "تتغير كل يوم"))] + walls
		self.wallpaper = NoSave(ConfigSelection(default=wall if wall in [k for k, v in wallChoices] else "", choices=wallChoices))
		self.lite = NoSave(ConfigYesNo(default=bool(style.get("lite", False))))
		self.okUpcoming = NoSave(ConfigYesNo(default=bool(style.get("ok_upcoming", True))))
		self.opaque = NoSave(ConfigYesNo(default=bool(style.get("opaque_screens", False))))
		looks = getattr(Style, "LOOKS", {"classic": None}) if Style else {"classic": None}
		lookNames = getattr(Style, "LOOK_NAMES_AR", {}) if Style else {}
		self.look = NoSave(ConfigSelection(default=style.get("look", "classic") if style.get("look", "classic") in looks else "classic",
			choices=[(k, lookNames.get(k, k) if isArabic() else k.title()) for k in looks]))
		self.squareCorners = NoSave(ConfigYesNo(default=bool(style.get("square_corners", False))))
		self.finish = NoSave(ConfigSelection(default=style.get("text_finish", "normal"), choices=[
			("normal", T("Normal", "عادي")), ("glossy", T("Glossy (bright + shadow)", "لامع (أوضح + ظل)")), ("matte", T("Matte (soft)", "مطفي (هادي)"))]))
		iconNames = getattr(Style, "ICON_STYLE_NAMES_AR", {}) if Style else {}
		iconStyles = getattr(Style, "ICON_STYLES", ("classic",)) if Style else ("classic",)
		self.iconStyle = NoSave(ConfigSelection(default=style.get("icons", "classic") if style.get("icons", "classic") in iconStyles else "classic",
			choices=[(k, iconNames.get(k, k) if isArabic() else k.title()) for k in iconStyles]))
		ibNames = getattr(Style, "IB_COLOR_NAMES_AR", {}) if Style else {}
		ibColors = getattr(Style, "IB_COLORS", ("graphite",)) if Style else ("graphite",)
		self.ibColor = NoSave(ConfigSelection(default=style.get("ib_color", "graphite") if style.get("ib_color", "graphite") in ibColors else "graphite",
			choices=[(k, ibNames.get(k, k) if isArabic() else k.title()) for k in ibColors]))
		self.omdbKey = NoSave(ConfigText(default=confGet("tmdb", "omdb_key", ""), fixed_size=False, visible_width=30))
		# the image's own settings, shown here for convenience
		try:
			self.ibTimeout = config.usage.infobar_timeout
			self.sibTimeout = config.usage.show_second_infobar
		except AttributeError:
			self.ibTimeout = self.sibTimeout = None
		# --- posters
		self.posters = NoSave(ConfigYesNo(default=confBool("tmdb", "enabled", True)))
		self.apiKey = NoSave(ConfigText(default=confGet("tmdb", "api_key", ""), fixed_size=False, visible_width=48))
		lang = confGet("tmdb", "language", "ar")
		self.language = NoSave(ConfigSelection(default=lang, choices=LANGS if lang in dict(LANGS) else LANGS + [(lang, lang)]))
		choices, current = cacheChoices()
		self.cacheDir = NoSave(ConfigSelection(default=current, choices=choices))
		try:
			maxFiles = int(confGet("posters", "max_files", "600"))
		except ValueError:
			maxFiles = 600
		self.maxFiles = NoSave(ConfigSelectionNumber(min=100, max=3000, stepwidth=100, default=min(3000, max(100, maxFiles // 100 * 100)), wraparound=True))
		self.quality = NoSave(ConfigSelection(default="w500" if confGet("posters", "quality", "w342") == "w500" else "w342", choices=[
			("w342", T("Normal (fast)", "عادية (أسرع)")), ("w500", T("High (sharper)", "عالية (أوضح)"))]))
		self.prefetch = NoSave(ConfigYesNo(default=confBool("posters", "prefetch", True)))
		try:
			hour = int(confGet("posters", "prefetch_hour", "4"))
		except ValueError:
			hour = 4
		self.epgTitles = NoSave(ConfigYesNo(default=confBool("posters", "epg_titles", True)))
		self.neighbours = NoSave(ConfigYesNo(default=confBool("posters", "neighbours", True)))
		self.smartSport = NoSave(ConfigYesNo(default=confBool("posters", "smart_sport", True)))
		self.translateEpg = NoSave(ConfigYesNo(default=confBool("posters", "translate_epg", True)))
		self.prefetchHour = NoSave(ConfigSelection(default=str(hour % 24), choices=[(str(h), "%02d:00" % h) for h in range(24)]))
		# --- weather
		self.weather = NoSave(ConfigYesNo(default=confBool("weather", "enabled", True)))
		cid = confGet("weather", "city_id", "alexandria")
		self.cityId = NoSave(ConfigSelection(default=cid if cid in CITIES or cid == "custom" else "alexandria", choices=cityChoices()))
		self.city = NoSave(ConfigText(default=confGet("weather", "city", "Alexandria"), fixed_size=False, visible_width=30))
		self.units = NoSave(ConfigSelection(default=confGet("weather", "units", "C").upper()[:1] or "C", choices=[("C", "°C"), ("F", "°F")]))
		self.updateAuto = NoSave(ConfigYesNo(default=confBool("update", "auto", True)))
		self.updateChannel = NoSave(ConfigSelection(default="beta" if confGet("update", "channel", "stable") == "beta" else "stable",
			choices=[("stable", T("Stable (tried for some days)", "الثابتة (متجربة كام يوم)")), ("beta", T("Beta (the newest first)", "التجريبية (الجديد أول بأول)"))]))
		self.autoSafe = NoSave(ConfigYesNo(default=confBool("extras", "auto_safe", False)))
		# --- extras
		self.hijri = NoSave(ConfigYesNo(default=confBool("extras", "hijri", True)))
		try:
			off = max(-2, min(2, int(confGet("extras", "hijri_offset", "0") or 0)))
		except ValueError:
			off = 0
		self.hijriOffset = NoSave(ConfigSelection(default=str(off), choices=[("-2", "-2"), ("-1", "-1"), ("0", "0"), ("1", "+1"), ("2", "+2")]))
		self.cast = NoSave(ConfigYesNo(default=confBool("extras", "cast", False)))
		self.dash = NoSave(ConfigYesNo(default=confBool("extras", "dash", True)))
		self.clPosters = NoSave(ConfigYesNo(default=confBool("extras", "cl_posters", True)))
		self.brMemory = NoSave(ConfigYesNo(default=confBool("extras", "bitrate_memory", True)))
		self.brAlert = NoSave(ConfigYesNo(default=confBool("extras", "bitrate_alert", True)))
		self.studio = NoSave(ConfigYesNo(default=confBool("extras", "studio", False)))
		self.lineAlert = NoSave(ConfigYesNo(default=confBool("extras", "line_alert", True)))
		self.lcdOld = confBool("extras", "lcd", False)
		self.lcd = NoSave(ConfigYesNo(default=self.lcdOld))
		# front display: layout, sizes and colours (written into its display skin on save)
		try:
			from Components import NileGlassLcd as Lcd
		except Exception:
			Lcd = None
		self.lcdMod = Lcd
		self.lcdItems = {}
		if Lcd:
			lo = Lcd.read(CONF_FILE)
			self.lcdOldOpts = lo
			ar = isArabic()
			name = lambda pair: pair[1] if ar else pair[0]
			sizes = [(k, name(v)) for k, v in Lcd.SIZES.items()]
			colors = [(k, name(v[1:])) for k, v in Lcd.COLORS.items()]
			self.lcdItems = {
				"layout": NoSave(ConfigSelection(default=lo["layout"], choices=[(k, name(v)) for k, v in Lcd.LAYOUTS.items()])),
				"picon": NoSave(ConfigSelection(default=lo["picon"], choices=sizes)),
				"channel_size": NoSave(ConfigSelection(default=lo["channel_size"], choices=sizes)),
				"channel_color": NoSave(ConfigSelection(default=lo["channel_color"], choices=colors)),
				"event_size": NoSave(ConfigSelection(default=lo["event_size"], choices=sizes)),
				"event_color": NoSave(ConfigSelection(default=lo["event_color"], choices=colors)),
				"bar_color": NoSave(ConfigSelection(default=lo["bar_color"], choices=[("event", T("Like the programme name", "زي اسم الحدث"))] + colors)),
				"clock_color": NoSave(ConfigSelection(default=lo["clock_color"], choices=colors)),
				"dates": NoSave(ConfigYesNo(default=lo["dates"] == "1")),
			}
		self.latitude = confGet("weather", "latitude", "")
		self.longitude = confGet("weather", "longitude", "")
		Setup.__init__(self, session, setup=None,
			yellow_button={"function": self.diagnose, "text": T("Test", "اختبار"), "helptext": T("Check key, internet and cache", "فحص المفتاح والإنترنت والتخزين")},
			blue_button={"function": self.tools, "text": T("Tools", "أدوات"), "helptext": T("Download, backup, restore, clear", "تحميل، نسخ احتياطي، استرجاع، مسح")})
		self["key_red"].setText(T("Cancel", "إلغاء"))
		self["key_green"].setText(T("Save", "حفظ"))
		# live preview (shown by the NileGlassSetup screen of the skin)
		self["preview_accent"] = Pixmap()
		self["preview_glass"] = Pixmap()
		self["preview_icons"] = Pixmap()
		try:  # the preview follows the cursor (colour row -> colour preview)
			self["config"].onSelectionChanged.append(self.updatePreview)
		except Exception:
			pass
		self["preview_font"] = Label(T("Font sample  123  نموذج للخط", "نموذج للخط  123  Font sample"))
		self["preview_title"] = Label(T("Preview", "معاينة"))
		self["pv_ib_time"] = Label("22:30")
		self["pv_ib_title"] = Label(T("Tonight's film", "فيلم السهرة"))
		self["pv_head"] = Label(T("Main menu  القائمة", "القائمة الرئيسية  Menu"))
		self["pv_row"] = Label(T("Settings  الإعدادات", "الإعدادات  Settings"))
		self["pv_row2"] = Label(T("Timers  المؤقتات", "المؤقتات  Timers"))
		self["pv_desc"] = Label(T("A war drama set after 1967, about an officer who leads a special mission. 0123456789",
			"دراما حربية تدور أحداثها بعد 1967 عن ضابط يقود مهمة خاصة. Drama 0123456789"))
		self.previewKey = None
		self.diagRunning = False
		self.onLayoutFinish.append(self.updatePreview)
		from Components.ActionMap import ActionMap
		self["ngHelp"] = ActionMap(["InfoActions"], {"info": self.optionHelp}, -2)
		self["ngSections"] = ActionMap(["ChannelSelectBaseActions"], {"nextBouquet": lambda: self.jumpSection(1), "prevBouquet": lambda: self.jumpSection(-1)}, -2)
		self.setTitle(T("NileGlass FHD settings", "إعدادات سكين NileGlass"))

	def optionHelp(self):
		cur = self["config"].getCurrent()
		if cur and len(cur) > 2 and cur[2]:
			self.session.open(MessageBox, "%s\n\n%s\n\n%s" % (cur[0].strip(), cur[2], T("The preview on the right shows look changes before saving.", "المعاينة على اليمين بتوريك تغييرات الشكل قبل الحفظ.")), MessageBox.TYPE_INFO)

	def jumpSection(self, step):
		"""CH+/CH-: jump to the next / previous section of the settings."""
		lst = self["config"].list
		heads = [n for n, x in enumerate(lst) if len(x) < 2]
		cur = self["config"].getCurrentIndex()
		targets = [n for n in heads if (n > cur if step > 0 else n < cur - 1)]
		if targets:
			n = targets[0] if step > 0 else targets[-1]
			self["config"].setCurrentIndex(min(n + 1, len(lst) - 1))

	def changedEntry(self):
		if Style and self["config"].getCurrent() and len(self["config"].getCurrent()) > 1 and self["config"].getCurrent()[1] is self.preset and self.preset.value in Style.PRESETS:
			accent, transp, font, color = Style.PRESETS[self.preset.value]
			self.accent.value, self.transparency.value, self.textColor.value = accent, str(transp), color
			lk = getattr(Style, "PRESET_LOOKS", {}).get(self.preset.value, "classic")
			if lk in [k for k, v in self.look.choices.choices]:
				self.look.value = lk
			if font in [k for k, v in self.font.choices.choices]:
				self.font.value = font
		Setup.changedEntry(self)

	def createSetup(self):
		i = "   "
		items = [
			(T("— Look —", "— المظهر —"),),
			(i + T("Lite mode (fastest)", "الوضع الخفيف (أقصى سرعة)"), self.lite, T("One switch for the fastest box: no posters, no description translation, no weather, no pictures behind menus, no text shadows, no cards beside the menus, square solid panels. Your settings for each are kept and come back when you switch it off.", "مفتاح واحد لأقصى سرعة: يقفل البوسترات وترجمة الوصف والطقس والصور ورا القوائم وظل الخط والمربعات جنب القوائم، ويخلي اللوحات معتمة بأركان حادة. إعدادات كل حاجة بتتحفظ وترجع زي ما هي لما تقفله.")),
			(i + T("Look", "المظهر"), self.look, T("Classic: the navy panels. Carbon: near-black panels with a thin outline, outlined glowing selection, gradient progress bars. Pictures and colours only - same speed.", "كلاسيك: اللوحات الكحلي. كربون: لوحات شبه سودا بحدود رفيعة، تحديد بإطار مضيء، وأشرطة تقدم متدرجة. صور وألوان بس - نفس السرعة.")),
			(i + T("Ready-made style", "ستايل جاهز"), self.preset, T("Sets colour, transparency, font and text colour in one go.", "يغيّر اللون والشفافية والخط ولون النص مرة واحدة.")),
			(i + T("Channel list", "شكل قائمة القنوات"), self.channels, ""),
			(i + T("Second infobar", "شكل الإنفوبار الثاني"), self.sib, ""),
			(i + T("Menus and settings", "شكل القوائم والإعدادات"), self.menus, T("Panel over the picture: the menus and all settings screens open as a panel in the middle and the channel keeps playing full size around it. Full screen: the menu fills the screen with the channel in a small window.", "لوحة فوق القناة: القوائم وكل شاشات الإعدادات بتفتح كلوحة في النص والقناة شغالة بحجمها الكامل حواليها. شاشة كاملة: القائمة بتملا الشاشة والقناة في شاشة صغيرة.")),
			(i + T("Event picture behind menus", "صورة البرنامج ورا القوائم"), self.menuBackdrop, T("The backdrop of the running programme behind the main menu and settings.", "خلفية البرنامج الشغال ورا القائمة الرئيسية والإعدادات.")),
			(i + T("Wallpaper behind menus", "خلفية القوائم"), self.wallpaper, T("Shown behind the menus when there is no event picture (or always, with the event picture off). Your own pictures: put JPG/PNG files in /etc/enigma2/NileGlass_FHD/wallpapers or /media/hdd/NileGlass/wallpapers.", "بتظهر ورا القوائم لما مفيش صورة للبرنامج (أو على طول لو صورة البرنامج مقفولة). صورك إنت: حط ملفات JPG أو PNG في /etc/enigma2/NileGlass_FHD/wallpapers أو /media/hdd/NileGlass/wallpapers.")),
			(i + T("Infobar", "شكل الإنفوبار"), self.infobar, T("Full shows signal and service details, compact only the programmes.", "الكامل يعرض الإشارة وتفاصيل القناة، والمختصر البرامج فقط.")),
			(i + T("Choose the infobar elements", "اختيار عناصر الإنفوبار"), self.ibCustom, T("Hide what you do not need from the infobar and the second infobar (weather, signal, encryption, bitrate...). Shown after a GUI restart.", "اخفي اللي مش محتاجه من الإنفوبار والإنفوبار الثاني (الطقس، الإشارة، التشفير، معدل البت...). بيظهر بعد إعادة تشغيل الواجهة.")),
		] + ([(i + "   " + T(e.title(), (getattr(Style, "IB_ELEMENT_NAMES_AR", {}) or {}).get(e, e)), c, T("Yes: shown, No: hidden.", "نعم: ظاهر، لأ: مخفي.")) for e, c in self.ibElems] if self.ibCustom.value else []) + [
			(i + T("Infobar background colour", "لون أرضية الإنفوبار"), self.ibColor, T("Colour of the infobar and second-infobar background (with the transparency chosen above). The preview on the right shows it over a picture.", "لون أرضية الإنفوبار والإنفوبار الثاني (بدرجة الشفافية اللي فوق). المعاينة على اليمين بتوريك اللون فوق صورة.")),
			(i + T("Icon style", "شكل الأيقونات"), self.iconStyle, T("Look of the TXT / SUB / DOLBY / 16:9 / HD / CA / REC icons in the infobar. The preview on the right shows the chosen style.", "شكل أيقونات TXT و SUB و DOLBY و 16:9 و HD و CA و REC في الإنفوبار. المعاينة على اليمين بتوريك الشكل اللي اخترته.")),
			(i + T("Accent colour", "لون التمييز"), self.accent, T("Colour of selection bars, progress bars and highlights.", "لون شريط التحديد وأشرطة التقدم والعناوين.")),
			(i + T("Square corners (faster)", "أركان حادة (أسرع)"), self.squareCorners, T("Panels and cards with square corners instead of rounded ones: less drawing work, screens come up faster.", "اللوحات والمربعات بأركان حادة بدل المدوّرة: رسم أقل والشاشات بتفتح أسرع.")),
			(i + T("Solid menus (no TV behind)", "قوائم معتمة تمامًا (بدون صورة القناة)"), self.opaque, T("Menus and plugin screens get a solid background; the infobar stays glassy.", "القوائم وشاشات الإضافات خلفيتها معتمة تمامًا، والإنفوبار يفضل شفاف.")),
			(i + T("Background transparency", "شفافية الخلفية"), self.transparency, T("How much of the picture shows through the bars and panels.", "مدى ظهور الصورة من خلف الإنفوبار والقوائم.")),
			(i + T("Font", "الخط"), self.font, T("Font used for all text.", "الخط المستخدم في كل النصوص.")),
			(i + T("Text size", "حجم الخط"), self.fontSize, T("Size of all text.", "حجم كل النصوص في السكين.")),
			(i + T("Titles font", "خط العناوين"), self.titleFont, T("Titles, channel and programme names in another font than the text - e.g. Lalezar titles over Tajawal text. More fonts: blue > Font library.", "العناوين وأسماء القنوات والبرامج بخط غير خط الكتابة، زي عناوين Lalezar مع كتابة Tajawal. خطوط أكتر: الأزرق ← مكتبة الخطوط.")),
			(i + T("Lists text size", "حجم خط القوائم"), self.listSize, T("Menus, settings, channel list and every list. Rows get taller with bigger text.", "القوائم والإعدادات وقائمة القنوات وكل القوائم. الصفوف بتكبر مع الخط.")),
			(i + T("EPG text size", "حجم خط دليل البرامج"), self.epgSize, T("EPG screens, programme info, films tonight.", "شاشات دليل البرامج ومعلومات البرنامج وأفلام الليلة.")),
			(i + T("Descriptions text size", "حجم خط الوصف"), self.descSize, T("Programme descriptions and long texts everywhere.", "وصف البرامج والنصوص الطويلة في كل الشاشات.")),
			(i + T("Cards text size", "حجم خط المربعات"), self.cardSize, T("The cards beside the menus and screens.", "المربعات اللي جنب القوائم والشاشات.")),
			(i + T("Ramadan and Eid look", "شكل رمضان والعيد تلقائي"), self.season, T("In Ramadan the skin turns gold and warm, in the Eid days green - by the Hijri date, after a GUI restart. Your look comes back after.", "في رمضان السكين يبقى ذهبي ودافي، وفي أيام العيد أخضر - حسب التاريخ الهجري، بعد إعادة تشغيل الواجهة. شكلك بيرجع بعدها.")),
			(i + T("Bold titles", "عناوين عريضة"), self.boldTitles, T("Titles and channel names in the bold version of the font.", "العناوين وأسماء القنوات بالخط العريض.")),
			(i + T("Text finish", "شكل الخط (لامع / مطفي)"), self.finish, T("Glossy makes text brighter with a soft shadow, matte makes it calmer.", "اللامع أوضح وبظل خفيف، والمطفي أهدى للعين.")),
			(i + T("Text colour", "لون النص"), self.textColor, T("Colour of the normal text everywhere.", "لون الكتابة العادية في كل الشاشات.")),
			(i + T("Infobar text size", "حجم خط الإنفوبار"), self.infobarSize, T("Extra size step for the infobar only.", "حجم إضافي لكتابة الإنفوبار فقط.")),
			(i + T("Outline infobar text", "إطار حول كتابة الإنفوبار"), self.outline, T("A thin dark outline makes the infobar text readable over bright pictures.", "إطار أسود رفيع يوضّح الكتابة فوق الصور الفاتحة.")),
			(i + T("Text direction", "اتجاه الكتابة"), self.direction, T("Puts Arabic, English and mixed text of lists and menus on one side.", "يخلي الكتابة العربي والإنجليزي والمخلوطة في القوائم على ناحية واحدة.")),
			(i + T("Translate untranslated menus", "ترجمة القوائم غير المترجمة"), self.translate, T("Arabic for OpenBh menu items the image leaves in English (GUI restart).", "ترجمة عربية لعناصر قوائم OpenBh اللي الصورة سايباها إنجليزي (بعد إعادة التشغيل).")),
			(T("— Posters —", "— البوسترات —"),),
			(i + T("Show event posters", "عرض بوسترات البرامج"), self.posters, T("Posters, year, genre and rating of films and programmes.", "البوستر والسنة والنوع والتقييم للأفلام والبرامج.")),
		]
		if self.posters.value:
			items += [
				(i + T("TMDB API key", "مفتاح TMDB"), self.apiKey, T("Free key from themoviedb.org (Settings > API). Press OK to type it.", "مفتاح مجاني من موقع themoviedb.org (الإعدادات > API). اضغط OK للكتابة.")),
				(i + T("Search language", "لغة البحث"), self.language, ""),
				(i + T("OMDb key (IMDb rating)", "مفتاح OMDb (تقييم IMDb)"), self.omdbKey, T("Optional free key from omdbapi.com for IMDb ratings and awards.", "اختياري: مفتاح مجاني من omdbapi.com لتقييم IMDb والجوايز.")),
				(i + T("Use English titles from SaadEPG", "استخدام الأسماء الإنجليزية من SaadEPG"), self.epgTitles, T("When TMDB does not know the Arabic title, search with the English title from your SaadEPG guide (about 0.8 MB once a day).", "لو TMDB مش عارف الاسم العربي، يبحث بالاسم الإنجليزي من دليل SaadEPG (حوالي 0.8 ميجا مرة يوميًا).")),
				(i + T("Poster quality", "جودة البوستر"), self.quality, T("High looks sharper but needs more internet and disk space.", "العالية أوضح لكنها تستهلك إنترنت ومساحة أكثر.")),
				(i + T("Poster cache", "مكان حفظ البوسترات"), self.cacheDir, T("A hard disk or USB stick is recommended.", "يُفضّل الهارد أو فلاشة USB.")),
				(i + T("Maximum posters kept", "أقصى عدد بوسترات"), self.maxFiles, T("Older posters are removed automatically.", "يُحذف الأقدم تلقائيًا.")),
				(i + T("Prepare neighbouring channels", "تجهيز القنوات المجاورة"), self.neighbours, T("In the channel list, posters of the 2 channels above and below are downloaded in the background, so they show instantly when you move.", "في قائمة القنوات بيحمّل في الخلفية بوسترات قناتين فوق وقناتين تحت، فتظهر فورًا لما تتحرك عليهم.")),
				(i + T("Programme descriptions in Arabic", "ترجمة وصف البرامج للعربي"), self.translateEpg, T("Descriptions in other languages are translated to Arabic in the background (the programme name is kept as it is). Translations are kept, so the same text is never fetched twice.", "الوصف اللي بلغة تانية بيتترجم للعربي في الخلفية (اسم البرنامج بيفضل زي ما هو). الترجمة بتتحفظ، فنفس الكلام مبيتطلبش مرتين.")),
				(i + T("Smart sport mode", "وضع الرياضة الذكي"), self.smartSport, T("No film poster during matches and sport programmes (TMDB has none and would show a wrong film). The infobar stays clear of the score.", "مفيش بوستر أفلام وقت الماتشات والبرامج الرياضية (TMDB معندوش ليها وكان هيجيب فيلم غلط)، والشريط ميغطيش النتيجة.")),
				(i + T("Daily download of the bouquets", "تحميل يومي لبوسترات الباقات"), self.prefetch, T("Downloads posters of the coming programmes once a day, so they appear instantly.", "يحمّل بوسترات البرامج القادمة مرة يوميًا فتظهر فورًا وقت التقليب.")),
			]
			if self.prefetch.value:
				items.append((i + T("Download time", "وقت التحميل"), self.prefetchHour, T("Best at night while the receiver is idle.", "يُفضّل بالليل والجهاز غير مستخدم.")))
		if self.ibTimeout is not None:
			items += [
				(T("— Infobar —", "— الإنفوبار —"),),
				(i + T("Infobar stays for", "مدة بقاء الإنفوبار"), self.ibTimeout, T("'No timeout' keeps it on screen until you press EXIT.", "«بدون مهلة» يخليه ظاهر لحد ما تضغط EXIT.")),
				(i + T("OK on the second infobar: coming up", "OK في الإنفوبار الثاني يفتح البرامج القادمة"), self.okUpcoming, T("Browse the next programmes with big posters and read their EPG (left/right).", "تتنقل بين البرامج الجاية ببوسترات كبيرة وتقرأ تفاصيلها (يمين/شمال).")),
				(i + T("Second infobar (OK twice)", "الإنفوبار الثاني (OK مرتين)"), self.sibTimeout, T("How long the second infobar stays, or what OK opens instead.", "مدة بقاء الإنفوبار الثاني، أو اللي يفتح بدله.")),
			]
		items += [
			(T("— Weather —", "— الطقس —"),),
			(i + T("Show weather", "عرض الطقس"), self.weather, ""),
		]
		if self.weather.value:
			items.append((i + T("City", "المدينة"), self.cityId, T("Press OK for the list of cities.", "اضغط OK لعرض قائمة المدن.")))
			if self.cityId.value == "custom":
				items.append((i + T("City name", "اسم المدينة"), self.city, T("Type the city name in English or Arabic.", "اكتب اسم المدينة بالعربي أو الإنجليزي.")))
			items.append((i + T("Units", "الوحدة"), self.units, ""))
		items += [
			(T("— Extras —", "— إضافات —"),),
			(i + T("Hijri date", "التاريخ الهجري"), self.hijri, T("Next to the date in the menus, the channel list and the second infobar.", "جنب التاريخ في القوائم وقائمة القنوات والإنفوبار الثاني.")),
		]
		if self.hijri.value:
			items.append((i + T("Hijri date correction (days)", "تصحيح التاريخ الهجري (أيام)"), self.hijriOffset, T("The calendar is calculated; if it differs from the sighting in your country by a day, correct it here.", "التاريخ محسوب حسابيًا؛ لو مختلف يوم عن الرؤية في بلدك صححه من هنا.")))
		items.append((i + T("Cast in the INFO screen", "الأبطال في شاشة INFO"), self.cast, T("Photos and names of the main actors of a film in the INFO screen (one extra TMDB request per film).", "صور وأسماء أبطال الفيلم في شاشة INFO (طلب زيادة من TMDB لكل فيلم).")))
		items += [
			(i + T("Cards beside menus and settings", "المربعات جنب القوائم والإعدادات"), self.dash, T("System, network, tuner and picture/sound cards beside the menus. Off: plain panels, faster menus.", "مربعات النظام والشبكة والموالفات والصوت والصورة جنب القوائم. لو قفلتها القوائم بتبقى لوحة بس وأسرع.")),
			(i + T("Posters in the channel list", "البوسترات في قائمة القنوات"), self.clPosters, T("Posters of the running and next programmes in the channel list. Off: faster browsing of the channels.", "بوسترات البرنامج الحالي والقادم في قائمة القنوات. لو قفلتها التنقل بين القنوات أسرع.")),
			(i + T("Remember each channel's bitrate", "حفظ معدل البت لكل قناة"), self.brMemory, T("Each channel's average is kept, to show 'lower than usual', a better copy on another satellite and the ranking (yellow in the bitrate screen).", "متوسط كل قناة بيتحفظ عشان يقولك 'أقل من المعتاد' ونسخة أعلى جودة على قمر تاني وترتيب القنوات (الأصفر في شاشة معدل البت).")),
			(i + T("Skin Studio (from a phone)", "استوديو السكين (من الموبايل)"), self.studio, studioHelp()),
			(i + T("Note when an emu line goes down", "تنبيه لما سطر الإيمو يقع"), self.lineAlert, T("Once a minute the running emu is asked how its lines are (its web interface must be on). A line that worked and is down 3 minutes in a row: a short note and an entry in the notices. Nothing else is done.", "كل دقيقة السكين بيسأل الإيمو الشغال عن حالة السطور (لازم واجهة الويب بتاعته تكون شغالة). سطر كان شغال ووقع 3 دقايق ورا بعض: رسالة صغيرة وإشعار. مفيش أي تصرف تاني.")),
			(i + T("Note when the picture data stops", "تنبيه لما بيانات الصورة تقف"), self.brAlert, T("Live TV only: a short note when a channel that had a picture sends no video data for 8 seconds. Nothing else is done.", "للبث المباشر بس: رسالة صغيرة لو قناة كانت شغالة وقفت بيانات الصورة 8 ثواني. مفيش أي تصرف تاني.")),
		]
		if hasLcd():
			items.append((i + T("Front display in NileGlass style", "الشاشة الأمامية بشكل NileGlass"), self.lcd, T("The receiver's front display shows the channel, logo, programme, progress and clock in the NileGlass style (GUI restart). Off: back to the display skin you had.", "شاشة الجهاز الأمامية تعرض القناة واللوجو والبرنامج والتقدم والساعة بشكل NileGlass (بعد إعادة تشغيل الواجهة). لو قفلته بيرجع شكل الشاشة اللي كان عندك.")))
			if self.lcd.value and self.lcdItems:
				d = self.lcdItems
				ii = i + "   "
				note = T(" Shown after a GUI restart.", " بيظهر بعد إعادة تشغيل الواجهة.")
				items.append((ii + T("Front display layout", "شكل الشاشة الأمامية"), d["layout"], T("Logo + clock on top, a big logo, a big clock, or big text without the logo.", "اللوجو والساعة فوق، أو لوجو كبير، أو ساعة كبيرة، أو كتابة كبيرة من غير لوجو.") + note))
				if d["layout"].value == "standard":
					items.append((ii + T("Channel logo size", "حجم اللوجو"), d["picon"], T("With large letters the logo is kept a little smaller so everything fits.", "مع الخط الكبير اللوجو بيصغر شوية عشان كله يبان.") + note))
				items += [
					(ii + T("Channel name size", "حجم اسم القناة"), d["channel_size"], note.strip()),
					(ii + T("Channel name colour", "لون اسم القناة"), d["channel_color"], note.strip()),
					(ii + T("Programme name size", "حجم اسم الحدث"), d["event_size"], note.strip()),
					(ii + T("Programme name colour", "لون اسم الحدث"), d["event_color"], T("Amber, yellow and white read best from a distance.", "الكهرماني والأصفر والأبيض أوضح من بعيد.") + note),
					(ii + T("Progress bar colour", "لون شريط التقدم"), d["bar_color"], note.strip()),
					(ii + T("Clock colour", "لون الساعة"), d["clock_color"], note.strip()),
					(ii + T("Date and Hijri date", "التاريخ والهجري"), d["dates"], note.strip()),
				]
		items += [
			(T("— Updates —", "— التحديثات —"),),
			(i + T("Update channel", "قناة التحديث"), self.updateChannel, T("Stable: versions that ran for some days without trouble. Beta: every new version as soon as it is out.", "الثابتة: نسخ اشتغلت كام يوم من غير مشاكل. التجريبية: كل نسخة جديدة أول ما تنزل.")),
			(i + T("Automatic safe mode in a restart loop", "وضع آمن تلقائي لو الواجهة بتقع وتقوم"), self.autoSafe, T("Only this the skin may do without asking, and only when you switch it on: when the GUI started 3 times in 5 minutes it turns on lite mode with the default font. Off: you only get a notice.", "دي الحاجة الوحيدة اللي السكين يعملها من غير سؤال، ولو شغّلتها إنت بس: لو الواجهة اشتغلت 3 مرات في 5 دقايق يشغّل الوضع الخفيف والخط الافتراضي. مقفولة: بيجيلك إشعار بس.")),
			(i + T("Check for updates daily", "التحقق من التحديثات يوميًا"), self.updateAuto, T("Installed version: %s. Updates come from GitHub; your settings are kept.", "النسخة المثبتة: %s. التحديثات من GitHub وإعداداتك لا تتغير.") % (updater.installedVersion() if updater else "?")),
		]
		self["config"].list = items
		self.updatePreview()

	# ----------------------------------------------------------------- preview
	def onColourRow(self):
		try:
			cur = self["config"].getCurrent()
			return bool(cur) and len(cur) > 1 and cur[1] is self.ibColor
		except Exception:
			return False

	def updatePreview(self):
		if not Style or "preview_accent" not in self:
			return
		key = (self.accent.value, self.transparency.value, self.font.value, self.fontSize.value, self.infobarSize.value, self.textColor.value, self.finish.value,
			self.boldTitles.value, self.outline.value, self.direction.value, self.iconStyle.value, self.ibColor.value, self.onColourRow())
		if key == self.previewKey or not self["preview_accent"].instance:
			return
		self.previewKey = key
		try:
			acc = os.path.join(SKIN_DIR, "variants", "accent", self.accent.value, "ui", "sel_menu.png")
			if os.path.isfile(acc):
				self["preview_accent"].instance.setPixmapFromFile(acc)
			icons = os.path.join(SKIN_DIR, "variants", "icons", self.iconStyle.value, "preview.png")
			if self.onColourRow():
				icons = os.path.join(SKIN_DIR, "variants", "ibcolor", self.ibColor.value, "preview.png")
			if os.path.isfile(icons) and "preview_icons" in self and self["preview_icons"].instance:
				self["preview_icons"].instance.setPixmapFromFile(icons)
			glass = os.path.join(SKIN_DIR, "variants", "glass", self.transparency.value, "ui", "ib_top_right.png")
			if self.ibColor.value != "graphite":
				glass = os.path.join(SKIN_DIR, "variants", "ibcolor", self.ibColor.value, self.transparency.value, "ui", "ib_top_right.png")
			if os.path.isfile(glass):
				self["preview_glass"].instance.setPixmapFromFile(glass)
			fontSet = Style.fontSet(self.font.value, copy=False)
			size = int(self.fontSize.value)
			ib = int(self.infobarSize.value)

			def alias(kind, extra=100):
				fname, rel = fontSet[kind if (kind != "Medium" or self.boldTitles.value) else "Regular"]
				name = "NGPv_%s_%s_%d_%d" % (self.font.value, kind, size, extra)
				if name not in PREVIEW_FONTS:   # loading a font file is slow: once per name
					addFont(fname if fname.startswith("/") else os.path.join(FONT_DIR, fname), name, int(rel * size * extra / 10000), False, 0)
					PREVIEW_FONTS.add(name)
				return name
			regular, medium = alias("Regular"), alias("Medium")
			ibRegular, ibMedium = alias("Regular", ib), alias("Medium", ib)
			fg, dim = (int(Style._finish(x, {"text_finish": self.finish.value}), 16) for x in Style.TEXT_COLORS[self.textColor.value])
			accent = int(Style.ACCENTS[self.accent.value][0], 16)
			rtl = Style.isRtl({"direction": self.direction.value}, config.osd.language.value)
			for name, font, pt, color, align in (
					("preview_font", regular, 32, fg, None), ("pv_head", medium, 36, fg, rtl), ("pv_row", regular, 32, 0xffffff, rtl),
					("pv_row2", regular, 32, fg, rtl), ("pv_desc", regular, 26, dim, rtl), ("pv_ib_time", ibRegular, 30, fg, None),
					("pv_ib_title", ibMedium, 32, accent, None)):
				inst = self[name].instance
				if not inst:
					continue
				inst.setFont(gFont(font, pt))
				inst.setForegroundColor(gRGB(color))
				if align is not None:
					inst.setHAlign(eLabel.alignRight if align else eLabel.alignLeft)
				if name.startswith("pv_ib"):
					try:
						inst.setBorderWidth(2 if self.outline.value else 0)
						inst.setBorderColor(gRGB(0))
					except Exception:
						pass
				self[name].setText(self[name].getText())  # repaint
		except Exception as err:
			print("[NileGlass] preview:", err)

	# ----------------------------------------------------------------- save
	def settingsValues(self):
		custom = self.cityId.value == "custom"
		cityText = self.city.value.strip() or "Alexandria"
		keepCoords = custom and cityText == confGet("weather", "city", "") and confGet("weather", "city_id", "") == "custom"
		values = {
			"api_key": self.apiKey.value.strip(),
			"language": self.language.value,
			"tmdb_enabled": 1 if self.posters.value else 0,
			"cache_dir": self.cacheDir.value,
			"max_files": self.maxFiles.value,
			"quality": self.quality.value,
			"prefetch": 1 if self.prefetch.value else 0,
			"prefetch_hour": self.prefetchHour.value,
			"epg_titles": 1 if self.epgTitles.value else 0,
			"neighbours": 1 if self.neighbours.value else 0,
			"smart_sport": 1 if self.smartSport.value else 0,
			"translate_epg": 1 if self.translateEpg.value else 0,
			"epg_titles_url": confGet("posters", "epg_titles_url", "https://raw.githubusercontent.com/Saadmelshepiny/saadepg-data/epg"),
			"city_id": self.cityId.value,
			"city": cityText if custom else CITIES.get(self.cityId.value, ("", cityText))[1],
			"latitude": self.latitude if keepCoords else "",
			"longitude": self.longitude if keepCoords else "",
			"units": self.units.value,
			"weather_enabled": 1 if self.weather.value else 0,
			"update_auto": 1 if self.updateAuto.value else 0,
			"update_channel": self.updateChannel.value,
			"auto_safe": 1 if self.autoSafe.value else 0,
			"infobar": self.infobar.value,
			"accent": self.accent.value,
			"transparency": self.transparency.value,
			"font": self.font.value,
			"font_size": self.fontSize.value,
			"infobar_size": self.infobarSize.value,
			"title_font": self.titleFont.value,
			"list_size": self.listSize.value,
			"epg_size": self.epgSize.value,
			"desc_size": self.descSize.value,
			"card_size": self.cardSize.value,
			"season": 1 if self.season.value else 0,
			"text_color": self.textColor.value,
			"bold_titles": 1 if self.boldTitles.value else 0,
			"outline": 1 if self.outline.value else 0,
			"direction": self.direction.value,
			"translate": 1 if self.translate.value else 0,
			"channels": self.channels.value,
			"sib": self.sib.value,
			"menus": self.menus.value,
			"menu_backdrop": 1 if self.menuBackdrop.value else 0,
			"wallpaper": self.wallpaper.value,
			"opaque_screens": 1 if self.opaque.value else 0,
			"text_finish": self.finish.value,
			"ok_upcoming": 1 if self.okUpcoming.value else 0,
			"lite": 1 if self.lite.value else 0,
			"square_corners": 1 if self.squareCorners.value else 0,
			"look": self.look.value,
			"icons": self.iconStyle.value,
			"ib_color": self.ibColor.value,
			"ib_hide": ",".join(e for e, c in self.ibElems if not c.value) if self.ibCustom.value else "",
			"omdb_key": self.omdbKey.value.strip(),
			"hijri": 1 if self.hijri.value else 0,
			"hijri_offset": self.hijriOffset.value,
			"cast": 1 if self.cast.value else 0,
			"dash": 1 if self.dash.value else 0,
			"cl_posters": 1 if self.clPosters.value else 0,
			"bitrate_memory": 1 if self.brMemory.value else 0,
			"bitrate_alert": 1 if self.brAlert.value else 0,
			"studio": 1 if self.studio.value else 0,
			"line_alert": 1 if self.lineAlert.value else 0,
			"lcd": 1 if self.lcd.value else 0,
			"lcd_prev": self.lcdPrev(),
		}
		lo = self.lcdOptions()
		for k, v in lo.items():
			values["lcd_" + k] = v
		return values

	def lcdOptions(self):
		if not self.lcdItems:
			return dict(self.lcdMod.read(CONF_FILE)) if self.lcdMod else {"layout": "standard", "picon": "normal", "channel_size": "normal", "channel_color": "white",
				"event_size": "normal", "event_color": "amber", "bar_color": "event", "clock_color": "white", "dates": "1"}
		return dict((k, ("1" if c.value else "0") if k == "dates" else c.value) for k, c in self.lcdItems.items())


	def lcdPrev(self):
		"""The display skin to go back to when the NileGlass front display is switched off."""
		prev = confGet("extras", "lcd_prev", "")
		try:
			from Components.config import config
			cur = config.skin.display_skin.value
			if cur and cur != LCD_SKIN:
				prev = cur
		except Exception:
			pass
		return prev

	def keySave(self):
		# the image's own infobar timeouts: applied at once
		for item in (self.ibTimeout, self.sibTimeout):
			if item is not None and item.isChanged():
				item.save()
		try:
			from Components.config import configfile
			configfile.save()
		except Exception:
			pass
		lookOld = Style.readStyle() if Style else {}
		try:
			tmp = CONF_FILE + ".tmp"
			with open(tmp, "w", encoding="utf-8") as f:
				f.write(TEMPLATE.format(**self.settingsValues()))
			os.replace(tmp, CONF_FILE)
			try:
				from .doctor import snapshot
				snapshot("save")                # in /etc and on the hard disk (survives a new image)
			except Exception as err:
				print("[NileGlass] snapshot:", err)
			lookNew = Style.readStyle() if Style else {}
			lookChanged = any(lookOld.get(k) != lookNew.get(k) for k in lookNew if k not in ("translate", "ok_upcoming"))
			global OK_UPCOMING
			OK_UPCOMING = bool(lookNew.get("ok_upcoming", True)) or (lookOld.get("translate") and not lookNew.get("translate"))
			if Style and lookChanged:
				print("[NileGlass] style applied:", Style.apply())
		except Exception as err:
			self.session.open(MessageBox, T("Could not save settings:", "تعذّر حفظ الإعدادات:") + "\n%s" % err, MessageBox.TYPE_ERROR)
			return
		needRestart = lookChanged
		if self.lcd.value != self.lcdOld:
			needRestart = applyLcd(self.lcd.value) or needRestart
		if self.lcd.value and self.lcdMod:
			try:
				if self.lcdMod.write(self.lcdOptions()):
					needRestart = True
			except Exception as err:
				print("[NileGlass] front display:", err)
		try:
			from Components.NileGlassCore import reloadSettings
			needRestart = reloadSettings() or needRestart
		except Exception as err:
			print("[NileGlass] reload:", err)
			needRestart = True
		if lookNew.get("translate"):
			installTranslations()
		if needRestart:
			self.askRestart(T("Settings saved.\nThe new look needs a GUI restart. Restart now?", "تم حفظ الإعدادات.\nالشكل الجديد محتاج إعادة تشغيل الواجهة. إعادة التشغيل الآن؟"))
		else:  # posters, weather, updates ... are already active
			self.session.open(MessageBox, T("Settings saved and applied.", "تم حفظ الإعدادات وتطبيقها."), MessageBox.TYPE_INFO, timeout=3)
			self.close()

	def askRestart(self, text):
		self.session.openWithCallback(self.restartAnswer, MessageBox, text, MessageBox.TYPE_YESNO)

	def restartAnswer(self, answer):
		if answer:
			self.session.open(TryQuitMainloop, 3)
			self.close()

	def keyCancel(self):
		for item in (self.ibTimeout, self.sibTimeout):
			if item is not None:
				item.cancel()  # undo unsaved changes of the image's own settings
		self.close()

	# ----------------------------------------------------------------- yellow: test
	def diagnose(self):
		if self.diagRunning or posters is None:
			return
		self.diagRunning = True
		self["footnote"].setText(T("Testing ...", "جارٍ الفحص ..."))
		self["footnote"].show()
		threading.Thread(target=self._diagThread, name="NileGlass-diag", daemon=True).start()

	def _diagThread(self):
		lines = []
		ok, bad = "[OK]", "[X]"
		try:
			httpGet("https://api.open-meteo.com/v1/forecast?latitude=30&longitude=31&current=temperature_2m", timeout=6)
			lines.append("%s  %s" % (ok, T("Internet: working", "الإنترنت: يعمل")))
		except Exception as err:
			lines.append("%s  %s %s" % (bad, T("Internet: no connection", "الإنترنت: لا يوجد اتصال"), str(err)[:60]))
		valid, reason = posters.testKey()
		lines.append("%s  %s" % (ok if valid else bad, T("TMDB key: valid", "مفتاح TMDB: صالح") if valid else T("TMDB key: not working (%s)", "مفتاح TMDB: لا يعمل (%s)") % reason))
		st = posters.status()
		free = st.get("free")
		lines.append("%s  %s %s" % (ok if st.get("cache") else bad, T("Poster folder:", "مكان البوسترات:"), st.get("cache") or T("not available", "غير متاح")))
		lines.append("     %s %d   %s %d   %s %s" % (T("posters", "بوسترات"), st["posters"], T("backdrops", "خلفيات"), st["backdrops"],
			T("free", "مساحة حرة"), ("%.1f GB" % (free / 1073741824.0)) if free else "?"))
		s = st["stats"]
		lines.append("     %s %d   %s %d   %s %d   %s %d" % (T("downloaded", "تم تحميل"), s["downloads"], T("not found", "غير موجود"), s["notfound"],
			T("errors", "أخطاء"), s["errors"], T("waiting", "في الانتظار"), st["pending"]))
		tried = s["downloads"] + s["notfound"]
		if tried:
			lines.append("     %s %d%%   %s %d   %s %d" % (T("found", "نسبة النجاح"), round(100.0 * s["downloads"] / tried),
				T("by translated title", "بالاسم المترجم"), s.get("translated", 0), T("from TVmaze", "من TVmaze"), s.get("tvmaze", 0)))
		et = epgTitles.status() if epgTitles else {}
		if et.get("enabled"):
			good = et.get("titles", 0) > 0
			lines.append("%s  %s %d   %s %d" % (ok if good else bad, T("SaadEPG titles:", "أسماء SaadEPG:"), et.get("titles", 0),
				T("found by them", "بوسترات بفضلها"), s.get("epg", 0)) + ("" if good else "  " + (et.get("error") or T("loading ...", "جارٍ التحميل ..."))))
		tn = tonight.status() if tonight else {}
		if tn:
			if tn.get("found"):
				gen = tn.get("generated")
				lines.append("%s  %s %d   %s %d   %s %s" % (ok, T("Tonight file: films", "ملف الليلة: أفلام"), tn["films"], T("matches", "ماتشات"), tn["matches"],
					T("updated", "تحديث"), time.strftime("%H:%M", time.localtime(gen)) if gen else "?"))
			else:
				lines.append("%s  %s %s" % (bad, T("Tonight file not found:", "ملف الليلة غير موجود:"), tn.get("file")))
		w = weather.state if weather else {}
		if w.get("updated"):
			lines.append("%s  %s %s %s (%s)" % (ok, T("Weather:", "الطقس:"), w.get("city", ""), w.get("temp", ""), time.strftime("%H:%M", time.localtime(w["updated"]))))
		else:
			lines.append("%s  %s" % (bad, T("Weather: not loaded yet", "الطقس: لم يتم التحميل بعد")))
		errs = list(RECENT_ERRORS)[-5:]
		if errs:
			lines.append("")
			lines.append(T("Recent errors:", "آخر الأخطاء:"))
			lines += ["  " + e for e in errs]
		callInUiThread(self._diagDone, "\n".join(lines))

	def _diagDone(self, text):
		self.diagRunning = False
		try:
			self["footnote"].setText("")
			self.session.open(MessageBox, text, MessageBox.TYPE_INFO, title=T("NileGlass test", "فحص NileGlass"))
		except Exception as err:
			print("[NileGlass] diag:", err)

	# ----------------------------------------------------------------- blue: tools
	def tools(self):
		items = [
			(T("Skin doctor (check and fix)", "طبيب السكين (فحص وإصلاح)"), "doctor"),
			(T("Skin Studio (change the look from a phone)", "استوديو السكين (غيّر الشكل من الموبايل)"), "studio"),
			(T("Test all the skin's screens", "اختبر كل شاشات السكين"), "testscreens"),
			(T("Diagnosis file (to send)", "ملف التشخيص (للإرسال)"), "diag"),
			(T("Plugins report (who holds the GUI)", "كشف حساب الإضافات (مين بيوقّف الواجهة)"), "plugcard"),
			(T("Screens the skin does not draw yet", "شاشات السكين لسه مش بيرسمها"), "unskinned"),
			(T("Emu center (OSCam / NCam)", "مركز الإيمو (OSCam / NCam)"), "emu"),
			(T("Who is holding the tuners", "مين ماسك الموالفات؟"), "tunerwho"),
			(T("Check for updates", "التحقق من التحديثات"), "update"),
			(T("Download posters of the bouquets now", "تحميل بوسترات الباقات الآن"), "prefetch"),
			(T("Backup settings", "نسخة احتياطية للإعدادات"), "backup"),
			(T("Restore settings", "استرجاع الإعدادات"), "restore"),
			(T("Clear posters and details", "مسح البوسترات والتفاصيل"), "clear"),
			(T("Go back to the previous version", "الرجوع للنسخة السابقة"), "rollback"),
			(T("Run the first-start wizard again", "تشغيل معالج البداية مرة تانية"), "wizard"),
			(T("Font library (more fonts)", "مكتبة الخطوط (خطوط أكتر)"), "fonts"),
			(T("Speed report (slow key presses)", "تقرير السرعة (الضغطات البطيئة)"), "perf"),
			(T("Last crashes (who caused them)", "آخر مرات الواجهة وقعت فيها (والسبب)"), "crashes"),
		]
		self.session.openWithCallback(self.toolChosen, ChoiceBox, title=T("Tools", "أدوات"), list=items)

	def fontLibrary(self):
		from Components import NileGlassFonts as F
		have = dict(F.installed())
		items = [("%s   %s" % (name, "(متحمّل)" if k in have else "(تحميل)"), k) for k, (name, _r, _a, _b) in F.CATALOG.items()]
		self.session.openWithCallback(self.fontChosen, ChoiceBox, title=T("Font library - free fonts, downloaded when chosen", "مكتبة الخطوط - خطوط مجانية بتتحمّل لما تختارها"), list=items)

	def fontChosen(self, choice):
		if not choice:
			return
		from Components import NileGlassFonts as F
		key = choice[1]
		if key in dict(F.installed()):
			self.useFont(key)
			return

		def answer(yes):
			if not yes:
				return
			box = self.session.open(MessageBox, T("Downloading the font ...", "جاري تحميل الخط ..."), MessageBox.TYPE_INFO, enable_input=False)

			def work():
				ok, reason = F.download(key)
				from Components.NileGlassCore import callInUiThread
				callInUiThread(done, ok, reason)

			def done(ok, reason):
				try:
					box.close()
				except Exception:
					pass
				if ok:
					self.useFont(key)
				else:
					self.session.open(MessageBox, T("The font could not be downloaded:", "الخط ما اتحمّلش:") + "\n" + reason, MessageBox.TYPE_ERROR, timeout=8)
			import threading
			threading.Thread(target=work, name="NileGlass-font", daemon=True).start()
		self.session.openWithCallback(answer, MessageBox, T("Download the font %s (free, a few hundred KB)?", "تحميل خط %s؟ (مجاني، حجمه كام مية كيلو)") % F.CATALOG[key][0], MessageBox.TYPE_YESNO)

	def useFont(self, key):
		"""a font from the library: offered for the text or for the titles"""
		from Components import NileGlassFonts as F
		value = "dl:" + key
		for cfg in (self.font, self.titleFont):
			ch = list(cfg.choices.choices)
			if value not in [k for k, v in ch]:
				cfg.setChoices(ch + [(value, F.CATALOG[key][0])], default=cfg.value)

		def where(choice):
			if not choice:
				return
			(self.font if choice[1] == "text" else self.titleFont).value = value
			self.createSetup()
			self.session.open(MessageBox, T("Chosen - press green to save.", "اتختار - اضغط الأخضر للحفظ."), MessageBox.TYPE_INFO, timeout=4)
		self.session.openWithCallback(where, ChoiceBox, title=F.CATALOG[key][0], list=[(T("Use it for all text", "استخدمه لكل الكتابة"), "text"), (T("Use it for titles only", "استخدمه للعناوين بس"), "titles")])

	def toolChosen(self, choice):
		if not choice:
			return
		action = choice[1]
		if action == "update":
			checkForUpdate(self.session, quiet=False)
		elif action == "rollback":
			checkForUpdate(self.session, quiet=False, previous=True)
		elif action == "wizard":
			startWizard(self.session)
		elif action == "fonts":
			self.fontLibrary()
		elif action == "doctor":
			openDoctor(self.session)
		elif action == "studio":
			self.session.open(MessageBox, studioHelp(), MessageBox.TYPE_INFO)
		elif action == "testscreens":
			self.session.openWithCallback(lambda yes: yes and runScreenTest(self.session), MessageBox,
				T("Each of the skin's screens opens for half a second and closes, then you get the result. Start?", "كل شاشة من شاشات السكين هتتفتح نص ثانية وتتقفل، وبعدها تطلعلك النتيجة. نبدأ؟"), MessageBox.TYPE_YESNO)
		elif action == "diag":
			makeDiag(self.session)
		elif action == "plugcard":
			from .selfcheck import pluginCardText
			from .textlines import NileGlassLines
			self.session.open(NileGlassLines, "\n".join(pluginCardText()), "كشف حساب الإضافات")
		elif action == "unskinned":
			from .selfcheck import unskinned, flush
			from .textlines import NileGlassLines
			flush()
			rows = unskinned(120)
			text = "\n".join(["الشاشات اللي اتفتحت بشكلها القديم (عدد المرات  ·  الشاشة  ·  الإضافة):", ""] + ["%5d   %s" % (n, k) for k, n in rows]) if rows else "لسه مفيش حاجة متسجلة. القايمة بتتملى وأنت بتستخدم الجهاز."
			self.session.open(NileGlassLines, text, "شاشات بشكلها القديم")
		elif action == "emu":
			openCamCenter(self.session)
		elif action == "tunerwho":
			from .tunerwho import openScreen
			openScreen(self.session)
		elif action == "crashes":
			from .crashguard import scan, save, text
			from .textlines import NileGlassLines
			d, new = scan()
			save(d)
			self.session.open(NileGlassLines, "\n".join(["آخر مرات الواجهة وقعت فيها (من سجلات الكراش):", ""] + text(d, 12)), "آخر الكراشات")
		elif action == "perf":
			from .perfwatch import report
			from .textlines import NileGlassLines
			self.session.open(NileGlassLines, report(), "تقرير السرعة")
		elif action == "prefetch":
			n = posters.prefetch(collectBouquetTitles()) if posters else 0
			self.session.open(MessageBox, T("%d programmes queued. Posters are downloaded in the background.", "تمت إضافة %d برنامج. البوسترات تُحمّل في الخلفية.") % n, MessageBox.TYPE_INFO, timeout=6)
		elif action == "backup":
			dst = backupPath()
			try:
				os.makedirs(os.path.dirname(dst), exist_ok=True)
				with open(dst, "w", encoding="utf-8") as f:
					f.write(TEMPLATE.format(**self.settingsValues()))
				self.session.open(MessageBox, T("Settings saved to:", "تم حفظ الإعدادات في:") + "\n" + dst, MessageBox.TYPE_INFO, timeout=8)
			except Exception as err:
				self.session.open(MessageBox, str(err), MessageBox.TYPE_ERROR)
		elif action == "restore":
			from .doctor import snapshots
			items = []
			src = findBackup()
			if src:
				items.append((T("Your backup", "نسختك الاحتياطية") + "   " + src, src))
			items += [(T("Automatic: ", "تلقائية: ") + txt, p) for p, txt in snapshots()]
			if not items:
				self.session.open(MessageBox, T("No backup found.", "لا توجد نسخة احتياطية."), MessageBox.TYPE_INFO, timeout=6)
				return
			self.session.openWithCallback(self.restoreChosen, ChoiceBox, title=T("Restore settings from", "استرجاع الإعدادات من"), list=items)
		elif action == "clear":
			self.clearCache()

	def restoreChosen(self, choice):
		if not choice:
			return
		src = choice[1]

		def answer(yes):
			if not yes:
				return
			try:
				from .doctor import snapshot
				snapshot("manual")
				shutil.copyfile(src, CONF_FILE)
				if Style:
					Style.apply()
				self.askRestart(T("Settings restored from:\n%s\nRestart the GUI now?", "تم استرجاع الإعدادات من:\n%s\nإعادة تشغيل الواجهة الآن؟") % os.path.basename(src))
			except Exception as err:
				self.session.open(MessageBox, str(err), MessageBox.TYPE_ERROR)
		self.session.openWithCallback(answer, MessageBox, T("Replace the current settings with this copy? (the current ones are kept as a copy first)", "نستبدل الإعدادات الحالية بالنسخة دي؟ (الحالية هتتحفظ نسخة منها الأول)"), MessageBox.TYPE_YESNO)

	def clearCache(self):
		removed = 0
		for d in set([c[0] for c in cacheChoices()[0] if c[0] != "auto"]):
			if d.rstrip("/").endswith("NileGlass/poster"):
				base = os.path.dirname(d.rstrip("/"))
				for sub in ("poster", "backdrop", "meta"):
					sd = os.path.join(base, sub)
					if os.path.isdir(sd):
						removed += len([n for n in os.listdir(sd) if n.endswith((".jpg", ".json"))])
						shutil.rmtree(sd, ignore_errors=True)
		self.session.open(MessageBox, T("Cleared (%d files). Restart the GUI to start fresh.", "تم المسح (%d ملف). أعد تشغيل الواجهة للبدء من جديد.") % removed, MessageBox.TYPE_INFO, timeout=6)


def runScreenTest(session):
	from .selfcheck import testScreens
	from .textlines import NileGlassLines

	def done(results):
		bad = [r for r in results if r[1]]
		lines = ["اتفتح %d من %d شاشة من غير مشاكل." % (len(results) - len(bad), len(results)), ""]
		lines += ["%s   %s" % ("تمام " if not err else "مشكلة", label) + (("   ·   " + err) if err else "") for label, err in results]
		session.open(NileGlassLines, "\n".join(lines), "اختبار شاشات السكين")
	testScreens(session, done)


def makeDiag(session):
	"""the diagnosis file, written in the background"""
	import threading
	box = session.open(MessageBox, T("Collecting ...", "جاري التجميع ..."), MessageBox.TYPE_INFO, enable_input=False)

	def work():
		try:
			from .selfcheck import saveDiag
			path = saveDiag()
		except Exception as err:
			print("[NileGlass] diag:", err)
			path = None
		from Components.NileGlassCore import callInUiThread
		callInUiThread(done, path)

	def done(path):
		try:
			box.close()
		except Exception:
			pass
		if not path:
			session.open(MessageBox, T("Could not write the file.", "تعذّر كتابة الملف."), MessageBox.TYPE_ERROR, timeout=6)
			return
		tip = ""
		if confBool("extras", "studio", False):
			try:
				from .studio import url
				tip = "\n\nأو نزّله من الموبايل: %s  ←  ملف التشخيص" % url()
			except Exception:
				pass
		session.open(MessageBox, T("Written (no passwords or keys inside):\n%s", "اتكتب (من غير باسوردات ولا مفاتيح):\n%s") % path + tip, MessageBox.TYPE_INFO)
	threading.Thread(target=work, name="NileGlass-diag", daemon=True).start()


def studioHelp():
	try:
		from .studio import url, pin, _port
	except Exception:
		return ""
	if not confBool("extras", "studio", False):
		return T("Change colours, fonts, sizes and infobar elements from a phone or a computer on your home network. Off now: switch it on, save, restart the GUI.",
			"غيّر الألوان والخطوط والأحجام وعناصر الإنفوبار من الموبايل أو الكمبيوتر على شبكة البيت. مقفول دلوقتي: شغّله واحفظ وأعد تشغيل الواجهة.")
	return T("Open %s on a phone on the same network.  Code for changes: %s.  Keep it off if the box is reachable from the internet.",
		"افتح %s من موبايل على نفس الشبكة.   كود التغيير: %s.   اقفله لو الجهاز مفتوح على الإنترنت.") % (url(), pin())


# --------------------------------------------------------------------- the skin doctor
def openDoctor(session):
	"""checks run in the background (a few file reads); the result is a list - OK on a line with a fix asks first"""
	from . import doctor
	box = session.open(MessageBox, T("Checking ...", "جاري الفحص ..."), MessageBox.TYPE_INFO, enable_input=False)

	def work():
		try:
			items = doctor.checks()
		except Exception as err:
			items = [(doctor.WARN, "تعذّر الفحص", str(err)[:120], None)]
		from Components.NileGlassCore import callInUiThread
		callInUiThread(show, items)

	def show(items):
		try:
			box.close()
		except Exception:
			pass
		bad, warn = doctor.summary(items)
		mark = {doctor.OK: "[تمام]", doctor.WARN: "[تنبيه]", doctor.BAD: "[مشكلة]"}
		order = {doctor.BAD: 0, doctor.WARN: 1, doctor.OK: 2}
		rows = []
		for st, title, detail, fid in sorted(items, key=lambda i: order[i[0]]):
			line = "%s  %s%s" % (mark[st], title, ("  -  " + detail) if detail else "")
			if fid:
				line += "   ← OK: " + doctor.FIXES[fid]
			rows.append((line, fid))
		head = "طبيب السكين: كله تمام" if not bad and not warn else "طبيب السكين: %d مشكلة، %d تنبيه" % (bad, warn)
		session.openWithCallback(chosen, ChoiceBox, title=head, list=rows)

	def chosen(choice):
		if not choice or not choice[1]:
			return
		fid = choice[1]

		def answer(yes):
			if not yes:
				return
			from .startup import setConf, restartQuestion
			done = doctor.fix(fid, setConf)
			if fid in ("restyle", "font", "safemode", "lite"):
				restartQuestion(session, done + "\n\nإعادة تشغيل الواجهة الآن؟")
			else:
				session.open(MessageBox, done, MessageBox.TYPE_INFO, timeout=6)
		session.openWithCallback(answer, MessageBox, "%s؟\n(الإعدادات الحالية بتتحفظ نسخة منها الأول)" % doctor.FIXES[fid], MessageBox.TYPE_YESNO)
	import threading
	threading.Thread(target=work, name="NileGlass-doctor", daemon=True).start()


# --------------------------------------------------------------------- updates
def checkForUpdate(session, quiet=False, previous=False, reason=""):
	"""quiet=True: only a small popup when something new exists (daily check)."""
	if updater is None:
		return

	def gotInfo(info, error):
		if error or not info:
			if not quiet:
				session.open(MessageBox, T("Could not check for updates:", "تعذّر التحقق من التحديثات:") + "\n%s" % error, MessageBox.TYPE_ERROR, timeout=10)
			return
		if previous:
			prev = info.get("previous") or {}
			if not prev.get("ipk"):
				session.open(MessageBox, T("No previous version is available.", "مفيش نسخة سابقة متاحة."), MessageBox.TYPE_INFO, timeout=6)
				return
			session.openWithCallback(lambda yes: yes and startDownload(prev), MessageBox,
				reason + T("Install the previous version %s (installed %s)?", "تثبيت النسخة السابقة %s (المثبت %s)؟") % (prev.get("version"), updater.installedVersion()), MessageBox.TYPE_YESNO)
			return
		if not updater.isNewer(info["version"]):
			if not quiet:
				session.open(MessageBox, T("NileGlass is up to date (%s).", "سكين NileGlass محدّث (%s).") % updater.installedVersion(), MessageBox.TYPE_INFO, timeout=6)
			return
		if quiet:
			try:
				from Tools import Notifications
				Notifications.AddPopup(T("A new NileGlass version (%s) is available.\nPlugins > NileGlass FHD > Tools", "يوجد إصدار جديد من سكين NileGlass (%s).\nالإضافات > NileGlass FHD > أدوات") % info["version"], MessageBox.TYPE_INFO, 15, "NileGlassUpdate")
			except Exception as err:
				print("[NileGlass] update popup:", err)
			return
		notes = info.get("notes_ar" if AR else "notes_en") or ""
		text = T("New version %s is available (installed %s).", "يوجد إصدار جديد %s (المثبت %s).") % (info["version"], updater.installedVersion())
		if notes:
			text += "\n\n" + notes
		text += "\n\n" + T("Download and install now?", "تحميل وتثبيت الآن؟")
		session.openWithCallback(lambda yes: yes and startDownload(info), MessageBox, text, MessageBox.TYPE_YESNO)

	def startDownload(info):
		try:
			from .doctor import snapshot
			snapshot("update")
		except Exception as err:
			print("[NileGlass] snapshot:", err)
		session.open(MessageBox, T("Downloading the update ...", "جارٍ تحميل التحديث ..."), MessageBox.TYPE_INFO, timeout=3)
		updater.downloadAsync(info, downloaded)

	def downloaded(path, error):
		if error or not path:
			session.open(MessageBox, T("Download failed:", "فشل التحميل:") + "\n%s" % error, MessageBox.TYPE_ERROR)
			return
		session.open(Console, title=T("Installing NileGlass update", "تثبيت تحديث NileGlass"), cmdlist=[updater.installCommand(path)],
			finishedCallback=installed, closeOnSuccess=True)

	def installed(*args):
		if not os.path.isfile(updater.DONE_MARK):
			session.open(MessageBox, T("The update could not be installed. See the console text.", "تعذّر تثبيت التحديث. راجع النص في شاشة التثبيت."), MessageBox.TYPE_ERROR)
			return
		try:
			os.remove(updater.DONE_MARK)
		except OSError:
			pass
		session.open(MessageBox, T("Update installed. The GUI restarts now ...", "تم تثبيت التحديث. جارٍ إعادة تشغيل الواجهة ..."), MessageBox.TYPE_INFO, timeout=3)
		restartTimer.callback.append(lambda: session.open(TryQuitMainloop, 3))
		restartTimer.start(3000, True)

	restartTimer = eTimer()

	updater.checkAsync(gotInfo)


# --------------------------------------------------------------------- nightly download
class NightlyPrefetch:
	CHECK_EVERY = 10 * 60 * 1000

	def __init__(self, session=None):
		self.session = session
		self.lastDay = None
		self.lastUpdateDay = None
		self.timer = eTimer()
		self.timer.callback.append(self.check)
		self.timer.start(self.CHECK_EVERY, False)

	def check(self):
		try:
			today = time.localtime().tm_yday
			if self.session and confBool("update", "auto", True) and self.lastUpdateDay != today:
				self.lastUpdateDay = today
				checkForUpdate(self.session, quiet=True)
		except Exception as err:
			print("[NileGlass] update check error:", err)
		try:
			if posters is None or not (confBool("posters", "prefetch", True) and confBool("tmdb", "enabled", True) and confGet("tmdb", "api_key", "")):
				return
			try:
				hour = int(confGet("posters", "prefetch_hour", "4")) % 24
			except ValueError:
				hour = 4
			now = time.localtime()
			if now.tm_hour == hour and self.lastDay != now.tm_yday:
				self.lastDay = now.tm_yday
				n = posters.prefetch(collectBouquetTitles())
				print("[NileGlass] nightly poster download: %d programmes queued" % n)
		except Exception as err:
			print("[NileGlass] nightly download error:", err)


nightly = None


# ---------------------------------------------------------------- translations
# Arabic for OpenBh strings the image leaves untranslated. Added as a gettext
# *fallback*, so it is only asked for texts the image's own catalogue lacks.
_trCatalog = None


def installTranslations():
	global _trCatalog
	try:
		if not (Style and Style.readStyle().get("translate", True)):
			return
		if not config.osd.language.value.lower().startswith("ar"):
			return
		import gettext
		import json
		from Components.Language import language
		if _trCatalog is None:
			with open(os.path.join(SKIN_DIR, "translations", "ar.json"), "r", encoding="utf-8") as f:
				table = json.load(f)

			class NGCatalog(gettext.NullTranslations):
				def gettext(self, message):
					if message in table:
						return table[message]
					return self._fallback.gettext(message) if self._fallback else message
			_trCatalog = NGCatalog()
			language.addCallback(installTranslations)  # a new catalogue after a language change
		cat = getattr(language, "catalog", None)
		if cat is None:
			return
		node = cat
		while getattr(node, "_fallback", None) is not None:  # already in the chain?
			if node._fallback is _trCatalog:
				return
			node = node._fallback
		cat.add_fallback(_trCatalog)
		print("[NileGlass] Arabic menu translations added")
	except Exception as err:
		print("[NileGlass] translations:", err)


OK_UPCOMING = True


def patchSecondInfoBar():
	"""OK while the second infobar is shown opens the 'coming up' browser."""
	global OK_UPCOMING
	try:
		from Screens import InfoBarGenerics as IBG
		cls = IBG.InfoBarShowHide
		if getattr(cls, "_ngPatched", False):
			return
		OK_UPCOMING = bool(Style.readStyle().get("ok_upcoming", True)) if Style else True
		original = cls.toggleShow

		def toggleShow(self):
			try:
				sib = getattr(self, "secondInfoBarScreen", None)
				if OK_UPCOMING and sib is not None and sib.shown and IBG.isStandardInfoBar(self):
					sib.hide()
					self.secondInfoBarWasShown = False
					from .upcoming import NileGlassUpcoming
					self.session.open(NileGlassUpcoming)
					return
			except Exception as err:
				print("[NileGlass] coming up:", err)
			return original(self)
		cls.toggleShow = toggleShow
		cls._ngPatched = True
	except Exception as err:
		print("[NileGlass] patch second infobar:", err)


def openFilm(session, **kwargs):
	"""Film page of the programme running now."""
	try:
		from enigma import eEPGCache
		ref = session.nav.getCurrentlyPlayingServiceReference()
		ev = eEPGCache.getInstance().lookupEventTime(ref, -1) if ref else None
		from .film import NileGlassFilm
		session.open(NileGlassFilm, ev.getEventName() if ev else "", ref)
	except Exception as err:
		print("[NileGlass] film page:", err)


def openUpcoming(session, **kwargs):
	from .upcoming import NileGlassUpcoming
	session.open(NileGlassUpcoming)


def sessionstart(reason, session=None, **kwargs):
	global nightly
	if reason == 0 and nightly is None:
		try:
			if config.skin.primary_skin.value.startswith("NileGlass_FHD/"):
				nightly = NightlyPrefetch(session)
				if tonight is not None:
					tonight.refresh(force=True)
				installTranslations()
				patchSecondInfoBar()
				try:
					from .safety import install as installSafety
					installSafety()
				except Exception as err:
					print("[NileGlass] safety:", err)
				try:
					from Components.NileGlassPlugins import installUsage
					installUsage()
				except Exception as err:
					print("[NileGlass] plugin usage:", err)
				try:
					from .screenhooks import install as installHooks
					installHooks()
					from Components.NileGlassWatch import start as watchStart
					watchStart(session)
				except Exception as err:
					print("[NileGlass] hooks:", err)
				try:
					from .dashctx import setSession as dashSession
					dashSession(session)
				except Exception as err:
					print("[NileGlass] dash:", err)
				try:
					from .sessionguard import install as installGuard
					installGuard(session)
				except Exception as err:
					print("[NileGlass] session guard:", err)
				try:
					from .menufit import install as installMenuFit
					installMenuFit()
				except Exception as err:
					print("[NileGlass] menu fit:", err)
				try:
					from .casthook import install as installCast
					installCast()
				except Exception as err:
					print("[NileGlass] cast:", err)
				try:
					from .perfwatch import install as installPerf
					installPerf(session)
				except Exception as err:
					print("[NileGlass] perf watch:", err)
				try:
					# Python lets a busy background thread keep the interpreter up to 5 ms
					# before the GUI gets a turn, and the GUI needs hundreds of turns per key:
					# with plugins working in the background that adds up to seconds.
					# 1 ms turns: the GUI waits much less (background work slows a little).
					import sys as _sys
					if _sys.getswitchinterval() > 0.001:
						_sys.setswitchinterval(0.001)
				except Exception as err:
					print("[NileGlass] switch interval:", err)
				try:
					from .crashguard import loopGuard
					from .selfcheck import startFlushing
					loopGuard(session)
					startFlushing()
				except Exception as err:
					print("[NileGlass] self check:", err)
				try:
					from Components import NileGlassNotices
					NileGlassNotices.start(session)
					if confBool("extras", "line_alert", True):
						from .camcenter import lineWatch
						lineWatch.start()
				except Exception as err:
					print("[NileGlass] notices:", err)
				try:
					from .keepsafe import start as keepsafeStart
					keepsafeStart(session)
				except Exception as err:
					print("[NileGlass] keepsafe:", err)
				try:
					from .studio import start as studioStart
					studioStart(session)
				except Exception as err:
					print("[NileGlass] studio:", err)
				try:
					from Components.Converter.NGBitrate import startBackground
					startBackground()
				except Exception as err:
					print("[NileGlass] bitrate:", err)
				try:
					from .prewarm import start as prewarmStart
					prewarmStart()
				except Exception as err:
					print("[NileGlass] prewarm:", err)
				try:
					# Ramadan / Eid look: when the season changes the style is written again (shown after the next restart)
					if Style:
						st = Style.readStyle()
						if st.get("season"):
							now = Style.season() or "none"
							mark = os.path.join(Style.USER_DIR, "season.txt")
							try:
								old = open(mark).read().strip()
							except Exception:
								old = ""
							if old != now:
								Style.apply()
								with open(mark, "w") as f:
									f.write(now)
				except Exception as err:
					print("[NileGlass] season:", err)
				try:
					from .crashguard import check as crashCheck
					crashCheck(session)
				except Exception as err:
					print("[NileGlass] crash guard:", err)
				try:
					from .doctor import afterUpdate
					afterUpdate(session)
				except Exception as err:
					print("[NileGlass] doctor:", err)
				try:
					from .translatehook import install as installTranslate
					installTranslate()
				except Exception as err:
					print("[NileGlass] translate hook:", err)
				try:
					from .motorbar import install as installMotor
					installMotor(session)
				except Exception as err:
					print("[NileGlass] motor banner:", err)
				try:
					from .fitboxes import install as installFit
					installFit()
				except Exception as err:
					print("[NileGlass] fit boxes:", err)
				try:
					from .neighbours import install as installNeighbours
					installNeighbours()
				except Exception as err:
					print("[NileGlass] neighbours:", err)
				try:
					from .startup import startupChecks
					startupChecks(session)
				except Exception as err:
					print("[NileGlass] startup checks:", err)
		except Exception as err:
			print("[NileGlass] sessionstart:", err)


def main(session, **kwargs):
	session.open(NileGlassSetup)


def startWizard(session):
	from .startup import startWizard as run
	run(session)


def openWeather(session, **kwargs):
	try:
		from .weatherscreen import NileGlassWeather
		session.open(NileGlassWeather)
	except Exception as err:
		print("[NileGlass] weather:", err)
		session.open(MessageBox, str(err), MessageBox.TYPE_ERROR, timeout=8)


def openTonight(session, **kwargs):
	try:
		from .tonight import NileGlassTonight
		session.open(NileGlassTonight)
	except Exception as err:
		print("[NileGlass] tonight:", err)
		session.open(MessageBox, str(err), MessageBox.TYPE_ERROR, timeout=8)


class _CamBarDone:
	def __init__(self, session):
		self.session = session

	def done(self, result=None):
		if result == "readers":
			from .camcenter import NileGlassCamCenter
			self.session.open(NileGlassCamCenter)


def openCamBar(session, **kwargs):
	try:
		from .cambar import NileGlassCamBar
		session.openWithCallback(_CamBarDone(session).done, NileGlassCamBar)
	except Exception as err:
		print("[NileGlass] cambar:", err)
		session.open(MessageBox, str(err), MessageBox.TYPE_ERROR, timeout=8)


def openReaders(session, **kwargs):
	try:
		from .readers import NileGlassReaders
		session.open(NileGlassReaders)
	except Exception as err:
		print("[NileGlass] readers:", err)
		session.open(MessageBox, str(err), MessageBox.TYPE_ERROR, timeout=8)


def openHome(session, **kwargs):
	try:
		from .home import NileGlassHome
		session.open(NileGlassHome)
	except Exception as err:
		print("[NileGlass] home:", err)
		session.open(MessageBox, str(err), MessageBox.TYPE_ERROR, timeout=8)


def openSearchAll(session, **kwargs):
	try:
		from .home import openSearch
		openSearch(session)
	except Exception as err:
		print("[NileGlass] search:", err)


def openChannelInfo(session, **kwargs):
	try:
		from .channelinfo import NileGlassChannelInfo
		session.open(NileGlassChannelInfo)
	except Exception as err:
		print("[NileGlass] channel info:", err)
		session.open(MessageBox, str(err), MessageBox.TYPE_ERROR, timeout=8)


def openDish(session, **kwargs):
	try:
		from .channelinfo import NileGlassDish
		session.open(NileGlassDish)
	except Exception as err:
		print("[NileGlass] dish:", err)
		session.open(MessageBox, str(err), MessageBox.TYPE_ERROR, timeout=8)


def openCapture(session, **kwargs):
	try:
		from .capture import openMenu
		openMenu(session)
	except Exception as err:
		print("[NileGlass] capture:", err)
		session.open(MessageBox, str(err), MessageBox.TYPE_ERROR, timeout=8)


def quickCapture(session, **kwargs):
	try:
		from .capture import quickShot
		quickShot(session)
	except Exception as err:
		print("[NileGlass] capture:", err)


def openNotices(session, **kwargs):
	try:
		from .home import NileGlassNotices
		session.open(NileGlassNotices)
	except Exception as err:
		print("[NileGlass] notices:", err)


def openCamCenter(session, **kwargs):
	try:
		from .camcenter import NileGlassCamCenter
		session.open(NileGlassCamCenter)
	except Exception as err:
		print("[NileGlass] emu center:", err)
		session.open(MessageBox, str(err), MessageBox.TYPE_ERROR, timeout=8)


def openBitrate(session, **kwargs):
	try:
		from .cambar import NileGlassBitrate
		session.open(NileGlassBitrate)
	except Exception as err:
		print("[NileGlass] bitrate:", err)
		session.open(MessageBox, str(err), MessageBox.TYPE_ERROR, timeout=8)


PREVIEW_FONTS = set()


def Plugins(**kwargs):
	return [
		PluginDescriptor(name="NileGlass FHD", description=T("Skin settings: look, posters, weather", "إعدادات السكين: المظهر والبوسترات والطقس"), where=PluginDescriptor.WHERE_PLUGINMENU, icon="plugin.png", fnc=main),
		PluginDescriptor(name=T("Tonight: films and matches", "الليلة: أفلام وماتشات"), description=T("Films and matches of tonight on your channels (Saad EPG)", "أفلام وماتشات الليلة على قنواتك (Saad EPG)"), where=PluginDescriptor.WHERE_PLUGINMENU, icon="tonight.png", fnc=openTonight),
		PluginDescriptor(name=T("Tonight: films and matches", "الليلة: أفلام وماتشات"), where=PluginDescriptor.WHERE_EXTENSIONSMENU, fnc=openTonight),
		PluginDescriptor(name=T("Weather (5 days)", "الطقس (5 أيام)"), where=PluginDescriptor.WHERE_EXTENSIONSMENU, fnc=openWeather),
		PluginDescriptor(name=T("Coming up (posters)", "البرامج القادمة (بوسترات)"), where=PluginDescriptor.WHERE_EXTENSIONSMENU, fnc=openUpcoming),
		PluginDescriptor(name=T("Film page (now)", "صفحة الفيلم (الشغال دلوقتي)"), where=PluginDescriptor.WHERE_EXTENSIONSMENU, fnc=openFilm),
		PluginDescriptor(name=T("Switch softcam", "تبديل الإيمو"), where=PluginDescriptor.WHERE_EXTENSIONSMENU, fnc=openCamBar),
		PluginDescriptor(name=T("Home (NileGlass)", "الرئيسية (NileGlass)"), description=T("What you usually watch now, continue watching, tonight, your plugins", "اللي بتتفرج عليه عادة دلوقتي، كمّل اللي كنت بتشوفه، الليلة، إضافاتك"), where=PluginDescriptor.WHERE_PLUGINMENU, icon="home.png", fnc=openHome),
		PluginDescriptor(name=T("Home (NileGlass)", "الرئيسية (NileGlass)"), where=PluginDescriptor.WHERE_EXTENSIONSMENU, fnc=openHome),
		PluginDescriptor(name=T("Search everything", "بحث في كل حاجة"), where=PluginDescriptor.WHERE_EXTENSIONSMENU, fnc=openSearchAll),
		PluginDescriptor(name=T("Notices", "الإشعارات"), where=PluginDescriptor.WHERE_EXTENSIONSMENU, fnc=openNotices),
		PluginDescriptor(name=T("Channel info", "معلومات القناة"), where=PluginDescriptor.WHERE_EXTENSIONSMENU, fnc=openChannelInfo),
		PluginDescriptor(name=T("Dish alignment", "ضبط الطبق"), where=PluginDescriptor.WHERE_EXTENSIONSMENU, fnc=openDish),
		PluginDescriptor(name=T("Screenshot / screen video", "لقطة شاشة / تسجيل الشاشة"), where=PluginDescriptor.WHERE_EXTENSIONSMENU, fnc=openCapture),
		PluginDescriptor(name=T("Quick screenshot", "لقطة شاشة سريعة"), where=PluginDescriptor.WHERE_EXTENSIONSMENU, fnc=quickCapture),
		PluginDescriptor(name=T("Emu center", "مركز الإيمو"), description=T("OSCam / NCam: readers, live status, log, CCcam.cfg import", "OSCam و NCam: السطور، الحالة المباشرة، السجل، تحويل CCcam.cfg"), where=PluginDescriptor.WHERE_PLUGINMENU, icon="emu.png", fnc=openCamCenter),
		PluginDescriptor(name=T("Emu center", "مركز الإيمو"), where=PluginDescriptor.WHERE_EXTENSIONSMENU, fnc=openCamCenter),
		PluginDescriptor(name=T("Emu readers / lines", "سطور وريدرات الإيمو"), where=PluginDescriptor.WHERE_EXTENSIONSMENU, fnc=openReaders),
		PluginDescriptor(name=T("Bitrate viewer", "معدل البت (Bitrate)"), where=PluginDescriptor.WHERE_EXTENSIONSMENU, fnc=openBitrate),
		PluginDescriptor(where=PluginDescriptor.WHERE_SESSIONSTART, fnc=sessionstart),
	]
