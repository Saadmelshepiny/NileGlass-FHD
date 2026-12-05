# -*- coding: utf-8 -*-
# NileGlass FHD - Skin Studio: change the look from a phone or a computer on
# the home network (http://<box>:8742).  Off by default; on from the skin
# settings.  Reading the page needs nothing, every change needs the 4-digit
# code shown on the TV (5 wrong codes -> a minute's pause).  Only the [style]
# settings are read or written - never the TMDB key or anything else.
# A change is written to nileglass.conf and the skin file is rebuilt; it shows
# after a GUI restart, which the page asks for separately.

import json
import os
import random
import time

PORT = 8742
PIN_FILE = "/etc/enigma2/NileGlass_FHD/studio_pin"
_port = None
_session = None
_fails = []


def pin():
	try:
		with open(PIN_FILE) as f:
			p = f.read().strip()
		if len(p) == 4 and p.isdigit():
			return p
	except Exception:
		pass
	p = "%04d" % random.SystemRandom().randint(0, 9999)
	try:
		os.makedirs(os.path.dirname(PIN_FILE), exist_ok=True)
		with open(PIN_FILE, "w") as f:
			f.write(p)
	except Exception:
		pass
	return p


def address():
	"""the box's address on the home network"""
	try:
		import socket
		s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
		s.connect(("10.255.255.255", 1))          # nothing is sent: only picks the interface
		ip = s.getsockname()[0]
		s.close()
		return ip
	except Exception:
		return "IP"


def url():
	return "http://%s:%d" % (address(), PORT)


# ---------------------------------------------------------------- what can be changed
def choices():
	from Components import NileGlassStyle as S
	ar = lambda names, keys: [(k, names.get(k, k)) for k in keys]
	return {
		"look": ar(S.LOOK_NAMES_AR, S.LOOKS), "accent": ar(S.ACCENT_NAMES_AR, S.ACCENTS),
		"transparency": [(str(t), "%d%%" % t) for t in S.TRANSPARENCY],
		"font": [(k, n) for k, n in S.fontChoices()], "title_font": [("same", "نفس الخط")] + [(k, n) for k, n in S.fontChoices()],
		"font_size": [(str(v), "%d%%" % v) for v in S.FONT_SIZES], "infobar_size": [(str(v), "%d%%" % v) for v in S.FONT_SIZES],
		"list_size": [(str(v), "%d%%" % v) for v in S.AREA_SIZES], "epg_size": [(str(v), "%d%%" % v) for v in S.AREA_SIZES],
		"desc_size": [(str(v), "%d%%" % v) for v in S.AREA_SIZES], "card_size": [(str(v), "%d%%" % v) for v in S.AREA_SIZES],
		"text_color": ar(S.TEXT_COLOR_NAMES_AR, S.TEXT_COLORS), "ib_color": ar(S.IB_COLOR_NAMES_AR, S.IB_COLORS),
		"icons": ar(S.ICON_STYLE_NAMES_AR, S.ICON_STYLES),
		"infobar": [("full", "كامل"), ("compact", "مختصر")], "sib": [("cinema", "سينما"), ("classic", "كلاسيك"), ("tech", "تقني")],
		"channels": [("posters", "بالبوسترات"), ("simple", "بسيطة")], "menus": [("popup", "لوحة فوق القناة"), ("full", "شاشة كاملة")],
		"direction": [("auto", "تلقائي"), ("rtl", "من اليمين"), ("ltr", "من الشمال")],
		"text_finish": [("normal", "عادي"), ("glossy", "لامع"), ("matte", "مطفي")],
		"wallpaper": [("", "بدون"), ("daily", "تتغير كل يوم")] + [(n, n.rsplit(".", 1)[0].replace("_", " ")) for n, p in _walls()],
	}


def _walls():
	try:
		from Components.Renderer.NGWallpaper import pictures
		return pictures()
	except Exception:
		return []


SWITCHES = {"lite": "الوضع الخفيف (أقصى سرعة)", "square_corners": "أركان حادة (أسرع)", "bold_titles": "عناوين عريضة", "outline": "حواف للنص",
	"menu_backdrop": "صورة البرنامج ورا القوائم", "opaque_screens": "قوائم معتمة", "season": "شكل رمضان والعيد"}


def current():
	from Components import NileGlassStyle as S
	st = S.readStyle()
	out = {}
	for k, v in st.items():
		out[k] = ("1" if v else "0") if isinstance(v, bool) else str(v)
	return out


def meta():
	from Components import NileGlassStyle as S
	return {"style": current(), "choices": choices(), "switches": SWITCHES,
		"elements": [(e, S.IB_ELEMENT_NAMES_AR.get(e, e)) for e in S.IB_ELEMENTS],
		"accents": {k: "#" + v[0] for k, v in S.ACCENTS.items()}}


def clean(body):
	"""only known keys with allowed values -> {key: value}; anything else is dropped"""
	from Components import NileGlassStyle as S
	ch = choices()
	out = {}
	for k, v in (body or {}).items():
		v = str(v).strip()
		if k in ch:
			if v in [c[0] for c in ch[k]]:
				out[k] = v
		elif k in SWITCHES:
			out[k] = "1" if v in ("1", "true", "on", "yes") else "0"
		elif k == "ib_hide":
			out[k] = ",".join(x for x in v.split(",") if x in S.IB_ELEMENTS)
	return out


def allowed(code, now=None):
	now = now or time.time()
	del _fails[:len([t for t in _fails if now - t > 60])]
	if len(_fails) >= 5:
		return False, "كتير غلط: استنى دقيقة"
	if code != pin():
		_fails.append(now)
		return False, "الكود غلط (مكتوب على شاشة التلفزيون)"
	return True, ""


def save(body):
	values = clean(body)
	if not values:
		return {"ok": False, "error": "مفيش حاجة اتغيرت"}
	from .startup import setConf
	setConf({"style": values})
	problems = []
	try:
		from Components import NileGlassStyle as S
		S.apply()
		with open(S.USER_XML, encoding="utf-8") as f:
			problems = S._xmlProblems(f.read())
	except Exception as err:
		problems = [str(err)]
	return {"ok": not problems, "saved": sorted(values), "problems": problems}


# ---------------------------------------------------------------- the web side (twisted, in enigma2's own loop)
def _resource():
	from twisted.web.resource import Resource

	class Root(Resource):
		isLeaf = True

		def render_GET(self, request):
			path = request.path.decode("utf-8", "ignore")
			if path == "/api/meta":
				return self.json(request, meta())
			if path == "/api/diag":          # the diagnosis file: needs the code (?pin=1234)
				code = (request.args.get(b"pin") or [b""])[0].decode("utf-8", "ignore")
				ok, why = allowed(code)
				if not ok:
					request.setResponseCode(403)
					request.setHeader(b"Content-Type", b"text/plain; charset=utf-8")
					return why.encode("utf-8")
				from .selfcheck import diag
				request.setHeader(b"Content-Type", b"text/plain; charset=utf-8")
				request.setHeader(b"Content-Disposition", b'attachment; filename="nileglass_diag.txt"')
				return diag().encode("utf-8")
			request.setHeader(b"Content-Type", b"text/html; charset=utf-8")
			return PAGE.encode("utf-8")

		def render_POST(self, request):
			path = request.path.decode("utf-8", "ignore")
			ok, why = allowed(request.getHeader("x-pin") or "")
			if not ok:
				request.setResponseCode(403)
				return self.json(request, {"ok": False, "error": why})
			try:
				body = json.loads(request.content.read().decode("utf-8") or "{}")
			except Exception:
				body = {}
			if path == "/api/style":
				return self.json(request, save(body))
			if path == "/api/restart":
				try:
					from Screens.Standby import TryQuitMainloop
					from twisted.internet import reactor
					reactor.callLater(0.5, lambda: _session and _session.open(TryQuitMainloop, 3))
					return self.json(request, {"ok": True})
				except Exception as err:
					return self.json(request, {"ok": False, "error": str(err)})
			request.setResponseCode(404)
			return self.json(request, {"ok": False})

		def json(self, request, data):
			request.setHeader(b"Content-Type", b"application/json; charset=utf-8")
			request.setHeader(b"Cache-Control", b"no-store")
			return json.dumps(data, ensure_ascii=False).encode("utf-8")
	return Root()


def start(session):
	"""from sessionstart, only when switched on"""
	global _port, _session
	_session = session
	try:
		from Components.NileGlassCore import confBool
		if not confBool("extras", "studio", False) or _port is not None:
			return
		from twisted.internet import reactor
		from twisted.web.server import Site
		pin()
		_port = reactor.listenTCP(PORT, Site(_resource()))
		print("[NileGlass] skin studio on", url())
	except Exception as err:
		print("[NileGlass] skin studio:", err)


PAGE = r"""<!doctype html>
<html lang="ar" dir="rtl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>NileGlass Studio</title>
<style>
:root{--bg:#0b1119;--card:#131d2b;--line:#24324a;--fg:#eef1f4;--dim:#9aa3ae;--acc:#2f9cff;--ok:#3cc85a;--bad:#ff5a5a}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:16px/1.5 system-ui,"Segoe UI",Tahoma,sans-serif}
header{position:sticky;top:0;background:#0b1119ee;border-bottom:1px solid var(--line);padding:12px 16px;display:flex;gap:10px;align-items:center;flex-wrap:wrap;z-index:2}
header h1{font-size:18px;margin:0;flex:1}input.pin{width:90px;padding:8px;border-radius:8px;border:1px solid var(--line);background:var(--card);color:var(--fg);text-align:center;font-size:18px;letter-spacing:4px}
button{padding:9px 16px;border-radius:8px;border:0;background:var(--acc);color:#fff;font-weight:600;font-size:15px;cursor:pointer}button.alt{background:#2a3850}
main{max-width:900px;margin:0 auto;padding:16px}section{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:14px 16px;margin-bottom:14px}
h2{font-size:16px;margin:0 0 10px;color:var(--acc)}.row{display:flex;justify-content:space-between;align-items:center;gap:12px;padding:7px 0;border-bottom:1px solid #1b2738}.row:last-child{border:0}
select{background:#0f1724;color:var(--fg);border:1px solid var(--line);border-radius:8px;padding:7px;max-width:60%}
.sw{display:flex;gap:8px;flex-wrap:wrap}.sw span{width:34px;height:34px;border-radius:50%;cursor:pointer;border:3px solid transparent}.sw span.on{border-color:#fff}
label.t{display:flex;gap:8px;align-items:center;cursor:pointer}input[type=checkbox]{width:20px;height:20px}
#msg{padding:10px 16px;font-weight:600}.ok{color:var(--ok)}.bad{color:var(--bad)}img.shot{width:100%;border-radius:10px;display:block}
small{color:var(--dim)}
</style></head><body>
<header><h1>NileGlass Studio</h1><input class="pin" id="pin" maxlength="4" inputmode="numeric" placeholder="الكود"><button onclick="save()">حفظ</button><button class="alt" onclick="restart()">إعادة تشغيل الواجهة</button><button class="alt" onclick="diag()">ملف التشخيص</button></header>
<div id="msg"></div>
<main>
<section><h2>الشاشة دلوقتي</h2><img class="shot" id="shot" alt="" onerror="this.parentNode.style.display='none'"><small>الصورة من OpenWebif لو متسطب. التغييرات بتبان بعد إعادة تشغيل الواجهة.</small></section>
<section><h2>لون التمييز</h2><div class="sw" id="acc"></div></section>
<section id="sel"><h2>الشكل</h2></section>
<section id="sizes"><h2>الأحجام</h2></section>
<section id="sw"><h2>اختيارات</h2></section>
<section id="el"><h2>عناصر الإنفوبار (المعلَّم ظاهر)</h2></section>
</main>
<script>
const LOOK=["wallpaper","look","text_color","ib_color","icons","infobar","sib","channels","menus","font","title_font","text_finish","direction","transparency"];
const SIZES=["font_size","infobar_size","list_size","epg_size","desc_size","card_size"];
const NAMES={wallpaper:"خلفية القوائم",look:"المظهر",text_color:"لون النص",ib_color:"لون الإنفوبار",icons:"شكل الأيقونات",infobar:"الإنفوبار",sib:"الإنفوبار الثاني",channels:"قائمة القنوات",menus:"القوائم",font:"الخط",title_font:"خط العناوين",text_finish:"لمعة النص",direction:"اتجاه الكتابة",transparency:"الشفافية",font_size:"حجم الخط",infobar_size:"حجم الإنفوبار",list_size:"حجم القوائم",epg_size:"حجم الدليل",desc_size:"حجم الوصف",card_size:"حجم الكروت"};
let M=null,S={};
const $=id=>document.getElementById(id);
function msg(t,ok){$("msg").textContent=t;$("msg").className=ok?"ok":"bad"}
function sel(k,parent){const r=document.createElement("div");r.className="row";const l=document.createElement("span");l.textContent=NAMES[k]||k;const s=document.createElement("select");
 (M.choices[k]||[]).forEach(([v,n])=>{const o=document.createElement("option");o.value=v;o.textContent=n;if(String(S[k])===String(v))o.selected=true;s.appendChild(o)});
 s.onchange=()=>S[k]=s.value;r.append(l,s);parent.appendChild(r)}
function load(){fetch("/api/meta").then(r=>r.json()).then(m=>{M=m;S=Object.assign({},m.style);
 const a=$("acc");a.innerHTML="";Object.entries(m.accents).forEach(([k,c])=>{const e=document.createElement("span");e.style.background=c;e.title=k;if(S.accent===k)e.className="on";e.onclick=()=>{S.accent=k;[...a.children].forEach(x=>x.className="");e.className="on"};a.appendChild(e)});
 LOOK.forEach(k=>sel(k,$("sel")));SIZES.forEach(k=>sel(k,$("sizes")));
 Object.entries(m.switches).forEach(([k,n])=>{const r=document.createElement("div");r.className="row";r.innerHTML='<label class="t"><input type="checkbox"> '+n+'</label>';const c=r.querySelector("input");c.checked=S[k]==="1";c.onchange=()=>S[k]=c.checked?"1":"0";$("sw").appendChild(r)});
 const hid=(S.ib_hide||"").split(",");m.elements.forEach(([k,n])=>{const r=document.createElement("div");r.className="row";r.innerHTML='<label class="t"><input type="checkbox"> '+n+'</label>';const c=r.querySelector("input");c.checked=!hid.includes(k);c.dataset.k=k;$("el").appendChild(r)});
 $("shot").src="http://"+location.hostname+"/grab?format=jpg&r=960&t="+Date.now();}).catch(()=>msg("مش قادر أقرا الإعدادات",false))}
function post(path,body){return fetch(path,{method:"POST",headers:{"Content-Type":"application/json","X-Pin":$("pin").value},body:JSON.stringify(body||{})}).then(r=>r.json())}
function save(){S.ib_hide=[...$("el").querySelectorAll("input")].filter(c=>!c.checked).map(c=>c.dataset.k).join(",");
 post("/api/style",S).then(r=>{if(r.ok)msg("اتحفظ. اضغط إعادة تشغيل الواجهة عشان يبان.",true);else msg(r.error||("فيه مشكلة: "+(r.problems||[]).join("، ")),false)}).catch(()=>msg("الجهاز مش بيرد",false))}
function diag(){if(!$("pin").value){msg("اكتب الكود الأول",false);return}location.href="/api/diag?pin="+encodeURIComponent($("pin").value)}
function restart(){if(!confirm("إعادة تشغيل الواجهة على الجهاز دلوقتي؟"))return;post("/api/restart").then(r=>msg(r.ok?"بيعيد التشغيل...":(r.error||"ما نفعش"),r.ok))}
load();
</script></body></html>"""
