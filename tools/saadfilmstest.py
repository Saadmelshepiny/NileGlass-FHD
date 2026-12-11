"""SaadEPG films.json / now.json: posters by TMDB number, not by name.  argv: PYROOT"""
import importlib.util, json, os, sys, tempfile, time, types
sys.modules.setdefault("twisted", types.ModuleType("twisted"))
inet = types.ModuleType("twisted.internet"); inet.reactor = types.SimpleNamespace(callFromThread=lambda f, *a: f(*a))
sys.modules["twisted.internet"] = inet
sys.modules["enigma"] = types.ModuleType("enigma")
spec = importlib.util.spec_from_file_location("core", os.path.join(sys.argv[1], "Components/NileGlassCore.py"))
core = importlib.util.module_from_spec(spec); spec.loader.exec_module(core)
fails = []


def check(c, m, info=""):
	print(("PASS " if c else "FAIL ") + m + ("" if c else "  " + repr(info)))
	c or fails.append(m)


def film(tmdb, ar, en, conf=0.95, **kw):
	d = {"tmdb": tmdb, "imdb": "tt%d" % tmdb, "title_en": en, "original": en, "title_ar": ar, "year": 2010,
		"poster": "https://image.tmdb.org/t/p/w342/p%d.jpg" % tmdb, "backdrop": "https://image.tmdb.org/t/p/w780/b%d.jpg" % tmdb,
		"rating": 7.84, "cast": ["A", "B"], "director": "D", "genres": ["Drama"], "runtime": 120, "confidence": conf}
	d.update(kw)
	return d


root = tempfile.mkdtemp()
sd = os.path.join(root, "SaadEPG"); os.makedirs(sd)
films = {"channels": {"1:0:19:1:1:1:C00000:0:0:0:": [
	{"title": "فيلم الممر", "start": 1, "film": film(500, "الممر", "The Passage")},
	{"title": "Inception", "start": 2, "tmdb": 27205, "title_en": "Inception", "original": "Inception", "title_ar": None,
		"year": 2010, "poster": "https://x/p.jpg", "backdrop": None, "rating": 8.4, "cast": None, "director": None,
		"genres": None, "runtime": None, "imdb": None, "confidence": 0.99},
	{"title": "Sahar", "film": film(900, "سهر", "Sahar", conf=0.5)},
	{"title": "Twin", "film": film(1, "توأم", "Twin")},
], "2:0:19:2:2:2:C00000:0:0:0:": [{"title": "Twin", "film": film(2, "توأم", "Twin")}]}}
json.dump(films, open(os.path.join(sd, "films.json"), "w"))
json.dump({"sref": "1:0:19:1:1:1:C00000:0:0:0:", "event": {"title": "Twin", "film": film(2, "توأم", "Twin")}}, open(os.path.join(sd, "now.json"), "w"))

S = core.SaadFilms(dirs=(sd,))
S._kick()
for _ in range(50):
	if S.map:
		break
	time.sleep(0.05)
check(S.lookup("فيلم الممر") and S.lookup("فيلم الممر")["tmdb"] == 500, "EPG title -> TMDB number", S.map.keys())
check(S.lookup("The Passage")["tmdb"] == 500 and S.lookup("الممر")["tmdb"] == 500, "English / Arabic names too")
check(S.lookup("Inception")["tmdb"] == 27205, "flat event with the film fields in it (nulls fine)")
check(S.lookup("Sahar")["conf"] == 0.5, "confidence kept")
check(S.lookup("Twin")["tmdb"] == 2, "same name, two films: the one on air now (now.json) wins", S.lookup("Twin"))
check(S.lookup("Something else") is None, "unknown title: None")

P = core.PosterService.__new__(core.PosterService)
P.apiKey, P.enabled, P.stats, P.metaMemo, P.index, P.upgraded, P.quality = "", True, {}, {}, {}, set(), "w342"
d = tempfile.mkdtemp()
P.cacheDir = P.backdropDir = P.thumbDir = P.metaDir = d
saved = []
P._saveImage = staticmethod(lambda url, path, mx: saved.append(url) or open(path, "wb").write(b"x") and path)
core.saadFilms = S
check(P._saad("Sahar") == "unsure", "confidence under 0.8: unsure")
check(P._canDownload("Sahar") is False, "unsure: no search by name either")
check(P._local("poster", "Sahar") == (True, None), "unsure: no poster shown")
check(P._canDownload("فيلم الممر") is True, "known film: downloads even without a TMDB key")
m = P._storeSaad("فيلم الممر", P._saad("فيلم الممر"))
check(m["id"] == 500 and m["file"] == "tmdb_500.jpg" and m["source"] == "saadepg", "meta by number, one file per film", m)
check(saved and saved[-1].endswith("/p500.jpg"), "poster from SaadEPG's own url", saved)
check(m["details"]["director"] == "D" and m["details"]["cast"] == ["A", "B"] and m["details"]["runtime"] == 120, "no TMDB key: details from SaadEPG", m.get("details"))
check(m["rating"] == 7.8, "rating rounded")
# a wrong poster found earlier by name is replaced
P.metaMemo.clear()
json.dump({"id": 777, "poster": "/wrong.jpg"}, open(P._metaPath("Inception"), "w"))
check(P._saadStale("Inception", P._saad("Inception")), "cached film with another number is stale")
P._forget("Inception")
check(P._loadMeta("Inception") is None, "stale cache dropped")
check(not P._needsOriginal("فيلم الممر"), "a SaadEPG poster is not 'upgraded' by a name search later")
print("\n%d failed" % len(fails) if fails else "\nall passed")
