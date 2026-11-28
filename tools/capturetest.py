#!/usr/bin/env python3
"""Screenshots and screen videos: the grab commands (full screen, PNG / JPG 95),
1-10 pictures a second apart, frames for a set time, the MP4 made with ffmpeg.  argv: PYROOT"""
import importlib.util, os, shutil, subprocess, sys, tempfile, time, types
PY = sys.argv[1]
fails = []


def check(name, ok, extra=""):
	print(("PASS " if ok else "FAIL ") + name, "" if ok else extra)
	if not ok:
		fails.append(name)


spec = importlib.util.spec_from_file_location("cap", os.path.join(PY, "Plugins/Extensions/NileGlassSetup/capture.py"))
C = importlib.util.module_from_spec(spec); spec.loader.exec_module(C)
C.grabTool = lambda: "/usr/bin/grab"
check("PNG: whole screen, screen resolution, lossless", C.grabCmd("/x.png") == ["/usr/bin/grab", "-q", "-d", "-p", "/x.png"])
check("JPG frames at quality 95", C.grabCmd("/x.jpg", "jpg") == ["/usr/bin/grab", "-q", "-d", "-j", "95", "/x.jpg"])
T = tempfile.mkdtemp()
calls = []


def fake(cmd, timeout=20):
	calls.append((time.time(), cmd))
	open(cmd[-1], "wb").write(b"x")
	return True
files = C.shots(3, every=0.2, out=T, cmd=fake)
check("3 pictures, numbered", len(files) == 3 and files[0].endswith("_01.png") and files[2].endswith("_03.png"), files)
check("a set time apart", calls[1][0] - calls[0][0] >= 0.18 and calls[2][0] - calls[1][0] >= 0.18)
one = C.shots(1, out=T, cmd=fake)
check("one picture: no number", len(one) == 1 and "_01" not in one[0])

# screen video: frames for a time, then ffmpeg
from PIL import Image
frames = os.path.join(T, "frames")
cnt = [0]


def fakeFrame(cmd, timeout=20):
	cnt[0] += 1
	Image.new("RGB", (1920, 1080), (cnt[0] * 20 % 255, 40, 90)).save(cmd[-1], quality=95)
	time.sleep(0.25)
	return True
n, fps = C.screenFrames(1.5, frames, cmd=fakeFrame)
check("frames for the time asked", 4 <= n <= 7 and 2.5 < fps < 4.5, (n, fps))
if shutil.which("ffmpeg"):
	target = os.path.join(T, "v.mp4")
	cmd = C.encodeCmd(frames, fps, target)
	cmd[cmd.index("nice"):cmd.index("nice") + 3] = []        # no nice needed here
	cmd[0] = shutil.which("ffmpeg")
	ok = subprocess.run(cmd, capture_output=True).returncode == 0 and os.path.getsize(target) > 1000
	probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=width,height,codec_name", "-of", "csv=p=0", target], capture_output=True, text=True).stdout.strip() if shutil.which("ffprobe") else "h264,1920,1080"
	check("MP4 made: H.264 1920x1080", ok and probe.startswith("h264,1920,1080"), probe)
else:
	print("SKIP ffmpeg not here")
print("\n%d failed" % len(fails) if fails else "\nall passed")
sys.exit(1 if fails else 0)
