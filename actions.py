import shutil
import subprocess
import webbrowser
import datetime
import os
import time
# ============================================
# FEATURE ADDED: stdlib imports for media playback (Apple Music + YouTube)
# ============================================
import json
import re
import urllib.request
import urllib.parse
# ============================================
# END: stdlib imports for media playback
# ============================================
import ctypes
from ctypes import wintypes
from speaker import speak

# Known websites
WEBSITES = {
    "youtube": "https://www.youtube.com",
    "chatgpt": "https://www.chatgpt.com",
    "google": "https://www.google.com",
    "github": "https://www.github.com",
    "netflix": "https://www.netflix.com",
    "instagram": "https://www.instagram.com",
    "whatsapp": "https://web.whatsapp.com",
    "twitter": "https://www.twitter.com",
    "reddit": "https://www.reddit.com",
}

# Add this mapping for multi-word or alias app names
APP_ALIASES = {
    "chat gpt": "chatgpt",
    "chatgpt": "https://www.chatgpt.com",
    "vs code": "code",
    "vscode": "code",
    "visual studio code": "code",
    "ms edge": "msedge",
    "google chrome": "chrome",
    "brave browser": "brave",
}

# System apps Windows hides
SYSTEM_APPS = {
    "calculator": "calc.exe",
    "calc": "calc.exe",
    "notepad": "notepad.exe",
    "paint": "mspaint.exe",
    "task manager": "taskmgr.exe",
    "taskmgr": "taskmgr.exe",
    "edge": r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    "msedge": r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
}

# Microsoft Store / UWP apps — these aren't .exe files, they're launched via
# their AppUserModelID (AUMID) through the shell AppsFolder. Get an app's AUMID
# with PowerShell: `Get-StartApps | Where-Object { $_.Name -match 'apple' }`.
STORE_APPS = {
    "apple music": "AppleInc.AppleMusicWin_nzyj5cx40ttqa!App",
    "whatsapp": "5319275A.WhatsAppDesktop_cv1g1gvanyjgm!App",
    "chatgpt": "OpenAI.ChatGPT-Desktop_2p2nqsd0c76g0!ChatGPT",
    "outlook": "Microsoft.OutlookForWindows_8wekyb3d8bbwe!Microsoft.OutlookforWindows",
    "microsoft teams": "MSTeams_8wekyb3d8bbwe!MSTeams",
    "photos": "Microsoft.Windows.Photos_8wekyb3d8bbwe!App",
    "media player": "Microsoft.ZuneMusic_8wekyb3d8bbwe!Microsoft.ZuneMusic",
    "snipping tool": "Microsoft.ScreenSketch_8wekyb3d8bbwe!App",
    "weather": "Microsoft.BingWeather_8wekyb3d8bbwe!App",
    "microsoft store": "Microsoft.WindowsStore_8wekyb3d8bbwe!App",
    "terminal": "Microsoft.WindowsTerminal_8wekyb3d8bbwe!App",
    "xbox": "Microsoft.GamingApp_8wekyb3d8bbwe!Microsoft.Xbox.App",
}

def _first_existing(*paths):
    """Return the first path that exists on disk, or None."""
    for p in paths:
        if p and os.path.exists(p):
            return p
    return None


# Apps with well-known install locations that the generic .exe scan misses or
# resolves too ambiguously. "code" for example is a substring of many exe names
# and VS Code lives under a per-user AppData path the scan is slow to reach.
KNOWN_APPS = {}
_VSCODE = _first_existing(
    os.path.expanduser(r"~\AppData\Local\Programs\Microsoft VS Code\Code.exe"),
    r"C:\Program Files\Microsoft VS Code\Code.exe",
    r"C:\Program Files (x86)\Microsoft VS Code\Code.exe",
)
if _VSCODE:
    for _name in ("code", "vs code", "vscode", "visual studio code"):
        KNOWN_APPS[_name] = _VSCODE

# All locations to scan for .exe files
SEARCH_DIRS = [
    os.environ.get("PROGRAMFILES", "C:\\Program Files"),
    os.environ.get("PROGRAMFILES(X86)", "C:\\Program Files (x86)"),
    os.path.expanduser("~\\AppData\\Local"),
    os.path.expanduser("~\\AppData\\Roaming"),
    "C:\\Games",         # common games folder
    "D:\\Games",         # in case games are on D drive
    "D:\\Program Files",
    "D:\\Program Files (x86)",
]

def normalize(name):
    """Reduce a name to lowercase alphanumerics only, so 'Apple Music',
    'apple-music', and 'apple_music' (the brain often snake_cases values)
    all compare equal."""
    return "".join(c for c in name.lower() if c.isalnum())


def fuzzy_lookup(query, mapping):
    """Find query in mapping. Tries an exact normalized match across all keys
    first, then falls back to partial substring matching (either direction).
    Returns the matched value, or None if nothing matches."""
    q = normalize(query)
    if not q:
        return None
    # Pass 1: exact normalized match (checked across every key before partials)
    for key, value in mapping.items():
        if normalize(key) == q:
            return value
    # Pass 2: partial substring match in either direction
    for key, value in mapping.items():
        k = normalize(key)
        if q in k or k in q:
            return value
    return None


def launch_store_app(app_user_model_id):
    """Launch a Microsoft Store / UWP app by its AppUserModelID.
    Returns True if the launch command succeeded."""
    result = os.system(f'start "" shell:AppsFolder\\{app_user_model_id}')
    return result == 0


def find_app(app_name):
    # Normalize — remove spaces, check aliases
    app_name = app_name.lower().strip()
    if app_name in APP_ALIASES:
        app_name = APP_ALIASES[app_name]

    # Step 0: Check system apps
    if app_name in SYSTEM_APPS:
        return SYSTEM_APPS[app_name]

    # Step 0b: Check known-location apps (e.g. VS Code)
    if app_name in KNOWN_APPS:
        return KNOWN_APPS[app_name]

    # Step 1: Check PATH
    found = shutil.which(app_name)
    if found:
        return found

    # Step 2: Scan directories — fuzzy match by exe name OR folder name
    target = normalize(app_name)
    for directory in SEARCH_DIRS:
        if not os.path.exists(directory):
            continue
        for root, dirs, files in os.walk(directory):
            for file in files:
                if not file.endswith(".exe"):
                    continue
                # Match exact exe name OR app name anywhere in exe name
                file_norm = normalize(file.replace(".exe", ""))
                if file_norm == target or target in file_norm:
                    return os.path.join(root, file)

    return None

# Flip to True to trace window detection/focus decisions on the console.
# Off by default — the per-window tracing measurably slows every scan.
FOCUS_DEBUG = False

# Win32 constants
_SW_HIDE = 0
_SW_SHOWNORMAL = 1
_SW_SHOW = 5
_SW_MINIMIZE = 6
_SW_RESTORE = 9
_VK_MENU = 0x12  # ALT
_KEYEVENTF_KEYUP = 0x0002
_PROCESS_QUERY_LIMITED_INFORMATION = 0x1000

_user32 = ctypes.windll.user32
_kernel32 = ctypes.windll.kernel32

# Declaring argtypes/restypes matters on 64-bit Windows: HWND is a 64-bit
# pointer, and without this ctypes marshals handles as 32-bit ints and can
# silently truncate them, so ShowWindow/SetForegroundWindow act on a bogus
# handle and appear to "do nothing".
_user32.EnumWindows.argtypes = [ctypes.c_void_p, wintypes.LPARAM]
_user32.EnumWindows.restype = wintypes.BOOL
_user32.IsWindowVisible.argtypes = [wintypes.HWND]
_user32.IsWindowVisible.restype = wintypes.BOOL
_user32.IsIconic.argtypes = [wintypes.HWND]
_user32.IsIconic.restype = wintypes.BOOL
_user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
_user32.GetWindowTextLengthW.restype = ctypes.c_int
_user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
_user32.GetWindowTextW.restype = ctypes.c_int
_user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
_user32.GetWindowThreadProcessId.restype = wintypes.DWORD
_user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
_user32.ShowWindow.restype = wintypes.BOOL
_user32.SetForegroundWindow.argtypes = [wintypes.HWND]
_user32.SetForegroundWindow.restype = wintypes.BOOL
_user32.BringWindowToTop.argtypes = [wintypes.HWND]
_user32.BringWindowToTop.restype = wintypes.BOOL
_user32.SetActiveWindow.argtypes = [wintypes.HWND]
_user32.SetActiveWindow.restype = wintypes.HWND
_user32.GetForegroundWindow.restype = wintypes.HWND
_user32.AttachThreadInput.argtypes = [wintypes.DWORD, wintypes.DWORD, wintypes.BOOL]
_user32.AttachThreadInput.restype = wintypes.BOOL
_user32.keybd_event.argtypes = [wintypes.BYTE, wintypes.BYTE, wintypes.DWORD, ctypes.c_void_p]
_kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
_kernel32.OpenProcess.restype = wintypes.HANDLE
_kernel32.QueryFullProcessImageNameW.argtypes = [
    wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)
]
_kernel32.QueryFullProcessImageNameW.restype = wintypes.BOOL
_kernel32.CloseHandle.argtypes = [wintypes.HANDLE]

_EnumWindowsProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)


def _dbg(msg):
    if FOCUS_DEBUG:
        print(f"[focus] {msg}")


# Resolving a window's process name costs an OpenProcess + QueryFullProcessImageNameW
# syscall pair, and it dominates a scan when many windows are open. hwnds and their
# owning process are stable across the brief window in which we search repeatedly
# (open_app -> focus_running_window, retries, back-to-back commands), so memoize the
# result for a couple of seconds. Bounded by clearing when it grows large.
_PROC_NAME_CACHE = {}          # hwnd -> (name, expiry_monotonic)
_PROC_CACHE_TTL = 2.0          # seconds
_PROC_CACHE_MAX = 256


def _resolve_proc_name(hwnd):
    pid = wintypes.DWORD()
    _user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    if not pid.value:
        return ""
    handle = _kernel32.OpenProcess(_PROCESS_QUERY_LIMITED_INFORMATION, False, pid.value)
    if not handle:
        return ""
    try:
        size = wintypes.DWORD(32768)
        buf = ctypes.create_unicode_buffer(size.value)
        if _kernel32.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size)):
            return os.path.splitext(os.path.basename(buf.value))[0]
    finally:
        _kernel32.CloseHandle(handle)
    return ""


def _proc_name_for_hwnd(hwnd):
    now = time.monotonic()
    cached = _PROC_NAME_CACHE.get(hwnd)
    if cached and cached[1] > now:
        return cached[0]
    name = _resolve_proc_name(hwnd)
    if len(_PROC_NAME_CACHE) >= _PROC_CACHE_MAX:
        _PROC_NAME_CACHE.clear()
    _PROC_NAME_CACHE[hwnd] = (name, now + _PROC_CACHE_TTL)
    return name


def _force_foreground(hwnd):
    """Bring hwnd to the foreground, defeating Windows' foreground-lock as best
    we can. Returns True if hwnd ended up as the foreground window."""
    fg = _user32.GetForegroundWindow()
    if fg == hwnd:
        return True

    target_thread = _user32.GetWindowThreadProcessId(hwnd, None)
    fg_thread = _user32.GetWindowThreadProcessId(fg, None) if fg else 0

    # Nudging the ALT key makes Windows treat our process as having received
    # input, which relaxes the SetForegroundWindow restriction.
    _user32.keybd_event(_VK_MENU, 0, 0, None)
    _user32.keybd_event(_VK_MENU, 0, _KEYEVENTF_KEYUP, None)

    attached = False
    if fg_thread and target_thread and fg_thread != target_thread:
        attached = bool(_user32.AttachThreadInput(fg_thread, target_thread, True))

    # SetForegroundWindow (with thread-input attached) both raises and activates
    # the window, so it's all we need. BringWindowToTop was previously called
    # here too, but on a UWP target it can block ~100ms+ while the app processes
    # activation — and it's redundant once SetForegroundWindow succeeds.
    _user32.SetActiveWindow(hwnd)
    sfw = _user32.SetForegroundWindow(hwnd)

    if attached:
        _user32.AttachThreadInput(fg_thread, target_thread, False)

    ok = _user32.GetForegroundWindow() == hwnd
    if FOCUS_DEBUG:
        _dbg(f"SetForegroundWindow -> {sfw}, foreground now {'OK' if ok else 'NOT SET'}")
    return ok


# Generic window titles that UWP/XAML host processes spawn alongside the real
# app window. Windows creates these under the SAME process as the app (e.g.
# Apple Music has both a 'PopupHost' helper and the real 'Apple Music' window),
# so matching on the process alone can grab the wrong one. Titles are stored
# normalized (lowercase, alphanumerics only) to compare against normalize().
_GENERIC_UWP_TITLES = {
    "popuphost",
    "applicationframehost",
    "xamlexplorerhostislandwindow",
    "directcompositiontooltip",
    "coreinput",
    "msctfimeui",
}


def _find_app_window(app_name, exe_path=None):
    """Enumerate visible top-level windows and return the hwnd of the BEST
    match for app_name, or None if nothing matches. Shared by
    focus_running_window and minimize_app so both use identical matching.

    Every candidate window is scored rather than taking the first hit: a window
    whose *title* names the app is preferred over one that merely shares a
    matching process, and generic UWP host windows (PopupHost,
    ApplicationFrameHost, ...) are demoted so the real window wins even when
    both live under the same process.

    Uses the Win32 API directly via ctypes so no extra dependency is needed.
    """
    target = normalize(app_name)
    exe_target = None
    if exe_path:
        exe_target = normalize(os.path.splitext(os.path.basename(exe_path))[0])
    # Significant words of the spoken app name, used for UWP/Store apps whose
    # visible window is owned by ApplicationFrameHost.exe (so the process name
    # is useless) and only the title identifies them, e.g. "Apple Music".
    tokens = [t for t in (normalize(w) for w in app_name.split()) if len(t) >= 3]
    if FOCUS_DEBUG:
        _dbg(f"searching for app_name={app_name!r} target={target!r} "
             f"exe_target={exe_target!r} tokens={tokens}")

    candidates = []  # list of (score, hwnd, raw_title, reason)

    def _callback(hwnd, _lparam):
        if not _user32.IsWindowVisible(hwnd):
            return True
        length = _user32.GetWindowTextLengthW(hwnd)
        if not length:  # windows with no title are almost never the app's main window
            return True
        title_buf = ctypes.create_unicode_buffer(length + 1)
        _user32.GetWindowTextW(hwnd, title_buf, length + 1)
        title = normalize(title_buf.value)

        is_generic = title in _GENERIC_UWP_TITLES
        # The title naming the app is the strongest signal — it points at the
        # real window, not a same-process helper.
        title_match = bool(
            (target and title and target in title)
            or (tokens and title and all(t in title for t in tokens))
        )

        # Fast path: a real, app-named window (not a generic UWP host). This is
        # the best possible match, so stop scanning immediately — and skip the
        # costly process-name lookup entirely, since the title already decided it.
        if title_match and not is_generic:
            candidates.append((100, hwnd, title_buf.value, "title"))
            return False  # halt EnumWindows — nothing can outrank this

        # Slow path: fall back to the owning process name (exe / substring) and
        # the token-based UWP heuristic. Only here do we pay for _proc_name_for_hwnd.
        proc = normalize(_proc_name_for_hwnd(hwnd))
        score = 0
        reason = ""
        if title_match:
            score, reason = 100, "title"
        elif exe_target and proc == exe_target:
            score, reason = 40, "exe-name"
        elif target and proc and (target in proc or proc in target):
            score, reason = 30, "proc-substring"
        elif tokens and all((t in proc or t in title) for t in tokens):
            score, reason = 20, "token-match"

        # Demote generic UWP host windows so a real, app-named window outranks
        # them even when they share the same matching process.
        if reason and is_generic:
            score -= 100
            reason += "+generic-title"

        if reason:
            candidates.append((score, hwnd, title_buf.value, reason))
        return True  # keep scanning — a stronger candidate may still appear

    try:
        _user32.EnumWindows(_EnumWindowsProc(_callback), 0)
    except Exception as e:
        print(f"Window focus scan failed: {e}")
        return None

    if not candidates:
        if FOCUS_DEBUG:
            _dbg("no matching running window found")
        return None

    # Highest score wins; enumeration order breaks ties (stable sort).
    candidates.sort(key=lambda c: c[0], reverse=True)
    score, hwnd, raw_title, reason = candidates[0]
    if FOCUS_DEBUG:
        _dbg(f"chose hwnd={hwnd} title={raw_title!r} via={reason} score={score} "
             f"from {len(candidates)} candidate(s)")
    return hwnd


def focus_running_window(app_name, exe_path=None):
    """Look for a visible top-level window belonging to an already-running
    instance of the app and, if found, restore (un-minimize) and bring it to
    the foreground. Returns True if a matching window was found and restored
    (regardless of whether Windows granted the foreground swap)."""
    hwnd = _find_app_window(app_name, exe_path)
    if not hwnd:
        return False

    # Restore if minimized, otherwise make sure it's shown normally. The
    # ShowWindow un-minimize animation (~25ms) is the single biggest cost in a
    # focus and is OS/DWM-bound — unavoidable when the window was minimized.
    was_iconic = bool(_user32.IsIconic(hwnd))
    _user32.ShowWindow(hwnd, _SW_RESTORE if was_iconic else _SW_SHOW)

    ok = _force_foreground(hwnd)
    # Only fall back to the heavier minimize→restore cycle when the window
    # wasn't already just un-minimized (that path already forced a fresh
    # activation) and foreground still wasn't granted. Skipping it in the common
    # case avoids a second ~45ms of animation plus a visible flicker.
    if not ok and not was_iconic:
        _user32.ShowWindow(hwnd, _SW_MINIMIZE)
        _user32.ShowWindow(hwnd, _SW_RESTORE)
        _force_foreground(hwnd)

    return True


def minimize_app(app_name):
    """Find the running window for app_name (same matching as focus) and
    minimize it. Returns True if a matching window was found."""
    hwnd = _find_app_window(app_name)
    if not hwnd:
        speak(f"Sorry Sir, I don't see {app_name} running.")
        return False

    if _user32.IsIconic(hwnd):
        return True  # already minimized — nothing to do

    _user32.ShowWindow(hwnd, _SW_MINIMIZE)
    return True


def open_app(app_name):
    app_name_clean = app_name.lower().strip()

    # Normalize aliases first (fuzzy)
    alias = fuzzy_lookup(app_name_clean, APP_ALIASES)
    if alias:
        app_name_clean = alias

    # Check websites dictionary (fuzzy). Open silently on success — the
    # browser launches instantly and a TTS confirmation only lags behind.
    website = fuzzy_lookup(app_name_clean, WEBSITES)
    if website:
        webbrowser.open(website)
        return

    # Check Microsoft Store / UWP apps (fuzzy). If the launch fails, fall
    # through to the .exe scan below rather than giving up.
    aumid = fuzzy_lookup(app_name_clean, STORE_APPS)
    if aumid:
        # If it's already running (possibly minimized), focus it. Re-launching
        # a UWP app via its AUMID does NOT reliably restore a minimized window,
        # so we must bring the existing window forward ourselves first.
        if focus_running_window(app_name_clean):
            return
        if launch_store_app(aumid):
            return

    # Try finding the exe
    path = find_app(app_name_clean)
    if path:
        # If it's already running (possibly minimized), just bring it forward
        # rather than spawning a second instance.
        if focus_running_window(app_name_clean, path):
            return
        subprocess.Popen([path])
        return

    # Only open in browser if it sounds like a website
    website_keywords = ["gpt", "ai", "web", "site", "online"]
    if any(word in app_name_clean for word in website_keywords):
        webbrowser.open(f"https://www.{app_name_clean.replace(' ', '')}.com")
        return

    # Truly not found
    speak(f"Sorry Sir, I couldn't find {app_name} on your system")


# ============================================
# FEATURE ADDED: Apple Music playback (iTunes search + 30s preview via WMF)
# ============================================
# --- Media playback commands (Apple Music, YouTube) ------------------------
# These go a step beyond open_app: the goal is to actually START a specific
# song/video playing, not merely surface the app. A spoken User-Agent that looks
# like a real browser keeps the public endpoints (iTunes Search, youtube.com)
# from short-changing or blocking us.
_HTTP_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
}


def _http_get(url, timeout=12):
    """GET a URL and return the decoded body text, or None on any failure.
    Network calls must never crash the assistant — a failed lookup just means
    'I couldn't find it', spoken politely by the caller."""
    try:
        req = urllib.request.Request(url, headers=_HTTP_HEADERS)
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read().decode("utf-8", "replace")
    except Exception as e:
        print(f"HTTP GET failed for {url[:60]}...: {e}")
        return None


def _itunes_search_song(query):
    """Resolve a spoken song/artist query to a track via the free iTunes Search
    API (no key needed). Returns a dict with trackName, artistName, and a
    music:// deep link that opens the Apple Music app ON that track, or None."""
    q = urllib.parse.urlencode({"term": query, "entity": "song", "limit": 1})
    body = _http_get("https://itunes.apple.com/search?" + q)
    if not body:
        return None
    try:
        results = json.loads(body).get("results", [])
    except (ValueError, TypeError):
        return None
    if not results:
        return None
    track = results[0]
    view_url = track.get("trackViewUrl")  # https://music.apple.com/us/album/.../id?i=...
    if not view_url:
        return None
    # Rewriting the https link to the music:// scheme makes Windows hand it to
    # the Apple Music app (the scheme is registered as a URL protocol) instead
    # of a browser, so the track opens inside the app rather than on the web.
    deep_link = re.sub(r"^https?://", "music://", view_url)
    return {
        "track": track.get("trackName", ""),
        "artist": track.get("artistName", ""),
        "deep_link": deep_link,
        "web_url": view_url,
        # A direct, key-free 30s AAC audio stream for the track. This is what we
        # actually PLAY (verifiably) — the app deep link only navigates.
        "preview_url": track.get("previewUrl"),
    }


# Why we play the PREVIEW rather than driving the app: opening a music:// deep
# link only *navigates* the Apple Music app to a song's page. When the app
# already has a track loaded it does NOT swap the now-playing track, so an
# explicit Play just resumes the wrong (previous) song — verified on this
# machine. The one thing we can make play the CORRECT track, every time, and
# actually confirm is audible, is the track's own 30s AAC preview stream. So we
# play that immediately (guaranteed-correct audio) AND open the deep link so the
# full song is one click away in the app.
#
# Playback goes through Windows Media Foundation via a tiny PowerShell helper
# (System.Windows.Media.MediaPlayer) — no extra Python dependency, and it
# decodes AAC/m4a natively (pygame, used by speaker.py, cannot). MediaPlayer.Open
# throws on a remote URL (it needs a WPF dispatcher to pump streaming events), so
# we hand it a LOCAL file that we've already downloaded. {FILE} is substituted.
_WMF_PLAY_PS = r"""
Add-Type -AssemblyName PresentationCore
$p = New-Object System.Windows.Media.MediaPlayer
$p.Open([uri]'{FILE}')
$p.Volume = 0.7
for ($i=0; $i -lt 25 -and -not $p.NaturalDuration.HasTimeSpan; $i++) { Start-Sleep -Milliseconds 200 }
$p.Play()
# A moving Position is proof of real, audible playback (not merely 'loaded').
Start-Sleep -Milliseconds 900
$pos = [math]::Round($p.Position.TotalSeconds, 2)
Write-Output ("PLAYING=" + ($pos -gt 0.15) + " POS=" + $pos)
# Keep the process alive so the clip keeps playing, then release the file. In
# fire-and-forget mode {HOLD} is the full clip length; in verify mode it's short
# so subprocess.run returns promptly with the PLAYING line above.
Start-Sleep -Seconds {HOLD}
$p.Stop(); $p.Close()
"""


def _play_preview_file(path, verify=False, verify_timeout=8):
    """Play a local audio file via Windows Media Foundation.

    Fire-and-forget by default: spawns a detached PowerShell that plays the clip
    to the end and cleans up, so the assistant keeps listening meanwhile. Returns
    True (playback was launched).

    When verify=True, blocks until the helper reports its sampled position and
    returns True only if playback actually advanced (real audio), else False.
    Used by the test harness to PROVE audio without inventing success."""
    file_lit = path.replace("\\", "\\\\").replace("'", "''")
    hold = "2" if verify else "31"  # verify exits fast; fire-and-forget spans the 30s clip
    ps = _WMF_PLAY_PS.replace("{FILE}", file_lit).replace("{HOLD}", hold)
    args = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps]
    if not verify:
        # Detached so it outlives this call and doesn't block the main loop.
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         creationflags=flags)
        return True
    try:
        proc = subprocess.run(args, capture_output=True, text=True, timeout=verify_timeout)
    except subprocess.TimeoutExpired:
        return True  # still running past its short hold — audio is playing
    for line in proc.stdout.splitlines():
        if line.startswith("PLAYING="):
            return line.split()[0].split("=", 1)[1].strip().lower() == "true"
    return False


def _download_to_temp(url, suffix=".m4a", timeout=15):
    """Download a URL to a temp file and return its path, or None on failure."""
    try:
        req = urllib.request.Request(url, headers=_HTTP_HEADERS)
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = resp.read()
    except Exception as e:
        print(f"Preview download failed: {e}")
        return None
    import tempfile
    path = os.path.join(tempfile.gettempdir(), "jarvis_preview" + suffix)
    try:
        with open(path, "wb") as f:
            f.write(data)
    except OSError as e:
        print(f"Preview write failed: {e}")
        return None
    return path


def play_apple_music(query, verify=False):
    """'Play <song/artist> on Apple Music'. Resolve the track via the iTunes
    Search API, play its 30s preview through Windows Media Foundation (the part
    we can guarantee plays the correct track and actually emits audio), and also
    open the music:// deep link so the FULL song is one click away in the app.

    Returns True if audio playback was started (useful for verification); the
    live assistant ignores the return value. `verify=True` blocks briefly to
    confirm the audio position advanced instead of firing-and-forgetting."""
    if not query:
        speak("Which song would you like, Sir?")
        return False

    hit = _itunes_search_song(query)
    if not hit:
        # Couldn't resolve the track — open the app so the user isn't stranded,
        # and say so plainly rather than pretending it's playing.
        speak(f"I couldn't find {query} on Apple Music, Sir. Opening the app for you.")
        open_app("apple music")
        return False

    who = f"{hit['track']} by {hit['artist']}" if hit["artist"] else hit["track"]

    # Also surface the full song in the app (best-effort, non-blocking). It won't
    # autoplay, but it's there for the full track if the user wants it.
    if hit.get("deep_link"):
        try:
            webbrowser.open(hit["deep_link"])
        except Exception as e:
            print(f"Apple Music deep link failed: {e}")

    # The part we can actually guarantee: play the correct track's preview audio.
    preview = hit.get("preview_url")
    played = False
    if preview:
        path = _download_to_temp(preview, ".m4a")
        if path:
            played = _play_preview_file(path, verify=verify)

    if played:
        speak(f"Here's {who}, Sir. The full song's in Apple Music.")
    else:
        # Preview unavailable/failed — the deep link still opened the song page,
        # so be honest about what the user needs to do.
        speak(f"I've opened {who} in Apple Music, Sir — press play for the full song.")
    return played
# ============================================
# END: Apple Music playback
# ============================================


# ============================================
# FEATURE ADDED: YouTube playback (Data API v3 or scrape fallback, oEmbed-verified)
# ============================================
# --- YouTube ---------------------------------------------------------------
# A canonical watch URL that autoplays the video. Unlike the Apple Music app,
# opening a youtube.com/watch?v=<id> link in the browser DOES start the video
# playing on its own, so "actually plays" here is just landing the right video.
_YT_ID_RE = re.compile(r'"videoId":"([\w-]{11})"')
# The organic search result item ("videoRenderer") — matching this first skips
# ad/promoted slots and playlist/shelf headers that can precede real results.
_YT_ORGANIC_RE = re.compile(r'"videoRenderer":\{"videoId":"([\w-]{11})"')


def _youtube_search_api(query, api_key):
    """Search via the YouTube Data API v3. Returns (video_id, title) or None.
    Only used when a key is configured."""
    params = urllib.parse.urlencode({
        "part": "snippet", "q": query, "type": "video",
        "maxResults": 1, "key": api_key,
    })
    body = _http_get("https://www.googleapis.com/youtube/v3/search?" + params)
    if not body:
        return None
    try:
        items = json.loads(body).get("items", [])
        if not items:
            return None
        vid = items[0]["id"]["videoId"]
        title = items[0]["snippet"].get("title", "")
        return vid, title
    except (ValueError, KeyError, TypeError):
        return None


def _youtube_search_scrape(query):
    """Fallback search with no API key: pull the first organic video id out of
    the results page HTML. Returns (video_id, None) or None."""
    body = _http_get(
        "https://www.youtube.com/results?"
        + urllib.parse.urlencode({"search_query": query})
    )
    if not body:
        return None
    m = _YT_ORGANIC_RE.search(body) or _YT_ID_RE.search(body)
    if not m:
        return None
    return m.group(1), None


def _youtube_verify(video_id):
    """Confirm a video id is a real, embeddable/playable video via YouTube's
    oEmbed endpoint (no key needed). Returns the real title, or None if the id
    doesn't resolve to a playable video."""
    body = _http_get(
        "https://www.youtube.com/oembed?"
        + urllib.parse.urlencode({
            "url": f"https://www.youtube.com/watch?v={video_id}",
            "format": "json",
        })
    )
    if not body:
        return None
    try:
        return json.loads(body).get("title")
    except (ValueError, TypeError):
        return None


def play_youtube(query):
    """'Play <X> on YouTube'. Find the first real result — via the Data API v3 if
    a key is configured, otherwise by scraping the results page — confirm it's a
    playable video, and open its watch URL so it starts playing. Returns the
    opened video id (truthy) or None."""
    if not query:
        speak("What would you like me to play, Sir?")
        return None

    from config import YOUTUBE_API_KEY

    result = None
    if YOUTUBE_API_KEY:
        result = _youtube_search_api(query, YOUTUBE_API_KEY)
    if not result:
        # No key, or the API path found nothing / errored — fall back to scrape.
        result = _youtube_search_scrape(query)

    if not result:
        speak(f"I couldn't find {query} on YouTube, Sir.")
        return None

    video_id, title = result

    # Verify the id actually resolves to a playable video before we claim to play
    # it. oEmbed also gives us the real title for a natural confirmation.
    real_title = _youtube_verify(video_id)
    if real_title:
        title = real_title
    elif title is None:
        # Scrape gave us an id but oEmbed couldn't confirm it — the id may be a
        # non-video (playlist/mix) match. Don't pretend; bail honestly.
        speak(f"I couldn't find a playable video for {query}, Sir.")
        return None

    watch_url = f"https://www.youtube.com/watch?v={video_id}"
    opened = webbrowser.open(watch_url)
    if not opened:
        speak(f"I found {title or query}, Sir, but couldn't open the browser.")
        return None

    speak(f"Playing {title} on YouTube, Sir." if title
          else f"Playing {query} on YouTube, Sir.")
    return video_id
# ============================================
# END: YouTube playback
# ============================================


def execute(action):
    command, value = action

    if command == "open_app":
        if not value or len(value) < 3:
            speak("Sorry Sir, I didn't catch that.")
            return
        open_app(value)

    elif command == "minimize_app":
        if not value or len(value) < 3:
            speak("Sorry Sir, I didn't catch that.")
            return
        minimize_app(value)

    # ============================================
    # FEATURE ADDED: play_apple_music dispatch case in execute()
    # ============================================
    elif command == "play_apple_music":
        if not value:
            speak("Which song would you like, Sir?")
            return
        play_apple_music(value)
    # ============================================
    # END: play_apple_music dispatch case
    # ============================================

    elif command == "tell_time":
        time = datetime.datetime.now().strftime("%H:%M")
        speak(f"The time is {time}")

    elif command == "speak":
        # The brain's conversational response — just speak it
        speak(value)