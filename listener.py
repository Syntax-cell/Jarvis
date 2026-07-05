import os
import time
import audioop
import speech_recognition as sr

recognizer = sr.Recognizer()

# --- Recognition tuning: adaptive silence detection ---
# End-of-phrase is decided by how long the trailing silence lasts. A short
# pause_threshold reacts quickly once you actually stop talking, but on its own
# it would clip natural mid-sentence pauses. What makes a short value safe is an
# accurately-tracked energy floor: when the speech/silence boundary is judged
# well, brief pauses still register as (quiet) speech rather than end-of-phrase.
recognizer.pause_threshold = 0.7
# Silence marking the start/end of a phrase. Must stay <= pause_threshold; a hair
# lower so the recognizer commits to "speech ended" only after pause_threshold.
recognizer.non_speaking_duration = 0.3
# Bound the Google network call so a flaky connection can't hang the main loop.
recognizer.operation_timeout = 10

# ============================================
# BUG FIXED: speech truncation (generous phrase-length cap, now a named constant)
# ============================================
# Hard cap on how long ONE phrase may run before listen() stops and returns what
# it has. This is a safety net, NOT the normal end-of-phrase mechanism — that's
# pause_threshold above, which commits once you actually stop talking. Kept
# generous (15s) so a long, continuously-spoken command is never truncated
# mid-word; at ~150 wpm that's roughly 35+ words in a single breath, so in
# practice this cap almost never bites.
PHRASE_TIME_LIMIT = 15
# ============================================
# END: speech truncation (generous phrase-length cap)
# ============================================


# --- Input device selection ------------------------------------------------
# Windows exposes each mic once per host API (MME / DirectSound / WASAPI), and
# the paths can disagree wildly for the SAME physical mic:
#   * MME / WASAPI instances may return pure silence (RMS 0) — a dead capture
#     path: muted, no app mic permission, or a non-functional endpoint.
#   * DirectSound instances may return constant full-scale garbage (RMS in the
#     thousands with peak pinned at 32767 that never fluctuates) — not real
#     audio, a broken read path.
# Picking the "loudest" device is therefore WRONG: it favours the garbage
# DirectSound stream, so calibration sees a huge noise floor and listen()
# instantly captures clipping it can never recognise (the "instant
# Could-not-understand" loop). Instead we probe each device's STEADY-STATE level
# and keep only ones that look like a real mic — non-zero but not saturated —
# skipping virtual endpoints. If none qualify we DON'T grab a bad one: we warn
# and fall back to the system default, so the failure is visible instead of a
# silent hang/spin. Override everything with JARVIS_MIC_INDEX=<n>.

# Substrings that flag non-mic / virtual capture endpoints we should not grab
# even if they read "live" — they carry streaming/loopback audio, not your voice.
_VIRTUAL_DEVICE_HINTS = ("stereo mix", "steam", "sound mapper", "wave",
                         "speakers", "output", "what u hear", "loopback")

_FULL_SCALE_16BIT = 32767   # max magnitude of a signed 16-bit sample
_SILENCE_RMS = 3            # at/below this the path is delivering no audio
_SATURATED_RMS = 6000       # this loud AND pinned to full scale == garbage, not speech


def _probe_device(index, sample_secs=0.35, warmup_secs=0.15):
    """Return the steady-state (rms, peak) for an input device, discarding the
    first chunks so a startup transient doesn't skew the reading. Returns
    (None, None) if the device can't be opened."""
    try:
        with sr.Microphone(device_index=index) as src:
            t0 = time.time()
            while time.time() - t0 < warmup_secs:     # drop startup transient
                src.stream.read(src.CHUNK)
            frames = b""
            t0 = time.time()
            while time.time() - t0 < sample_secs:
                frames += src.stream.read(src.CHUNK)
            width = src.SAMPLE_WIDTH
        return audioop.rms(frames, width), audioop.max(frames, width)
    except Exception:
        return None, None


def _classify(rms, peak):
    """Bucket a probed device: 'unopenable', 'silent', 'saturated' or 'usable'."""
    if rms is None:
        return "unopenable"
    if rms <= _SILENCE_RMS:
        return "silent"
    if peak >= _FULL_SCALE_16BIT - 1 and rms >= _SATURATED_RMS:
        return "saturated"
    return "usable"


def _default_input_name():
    """Name of the Windows default input device, or '' if unavailable."""
    pa = sr.Microphone.get_pyaudio().PyAudio()
    try:
        return pa.get_default_input_device_info().get("name", "")
    except Exception:
        return ""
    finally:
        pa.terminate()


def _list_input_devices():
    """[(index, name), ...] for every device that can capture audio."""
    pa = sr.Microphone.get_pyaudio().PyAudio()
    try:
        return [
            (i, pa.get_device_info_by_index(i)["name"])
            for i in range(pa.get_device_count())
            if pa.get_device_info_by_index(i).get("maxInputChannels", 0) > 0
        ]
    finally:
        pa.terminate()


def _pick_input_device(verbose=False):
    """Choose an input device index that behaves like a real microphone.

    Returns an int device index, or None to fall back to the system default. An
    explicit JARVIS_MIC_INDEX override always wins. Otherwise we probe every
    input device, skip virtual/loopback endpoints, and among the ones that read
    as a genuine mic (non-zero and not full-scale garbage) prefer one matching
    the Windows default input's name, else the quietest (lowest noise floor).
    If nothing qualifies we warn and return None rather than grabbing a dead or
    garbage device — a visible failure beats a silent hang/spin."""
    override = os.environ.get("JARVIS_MIC_INDEX", "").strip()
    if override:
        try:
            return int(override)
        except ValueError:
            print(f"Ignoring invalid JARVIS_MIC_INDEX={override!r}")

    default_name = _default_input_name().lower()
    usable, silent, saturated = [], 0, 0
    for idx, name in _list_input_devices():
        if any(hint in name.lower() for hint in _VIRTUAL_DEVICE_HINTS):
            continue
        rms, peak = _probe_device(idx)
        cls = _classify(rms, peak)
        if verbose:
            print(f"  #{idx:>2} {cls:10} rms={rms} peak={peak}  {name[:38]}")
        if cls == "usable":
            usable.append((idx, name, rms))
        elif cls == "silent":
            silent += 1
        elif cls == "saturated":
            saturated += 1

    if usable:
        # Prefer the default mic by name; otherwise the quietest usable device.
        usable.sort(key=lambda u: (default_name not in u[1].lower(), u[2]))
        idx, name, rms = usable[0]
        print(f"Using input device #{idx} '{name[:40]}' (noise floor {rms}).")
        return idx

    print("WARNING: no usable microphone detected — every input device is either "
          f"silent ({silent}) or delivering full-scale garbage ({saturated}).")
    print("         This is a Windows mic problem, not a JARVIS bug: check the "
          "mic privacy permission, that it isn't muted, and its level/boost.")
    print("         Falling back to the system default. Run `python listener.py` "
          "to re-test after each change, or set JARVIS_MIC_INDEX=<n>.")
    return None


# Resolved once at import so both calibrate() and listen() open the same mic.
MIC_INDEX = _pick_input_device()


def calibrate():
    # A longer sample gives a more stable ambient-noise floor than the old 2s.
    with sr.Microphone(device_index=MIC_INDEX) as source:
        print("Calibrating for ambient noise...")
        recognizer.adjust_for_ambient_noise(source, duration=3)
    # Leave dynamic energy adjustment ON so the speech/silence threshold tracks
    # changing room noise (fans, music, background chatter) instead of being
    # frozen at one calibrated value. Calibrating first gives it a sane starting
    # point; the built-in adjustment then nudges it up and down from there.
    #   damping  -> how fast it reacts (lower = quicker to follow noise changes)
    #   ratio    -> how far above the noise floor counts as speech
    recognizer.dynamic_energy_threshold = True
    recognizer.dynamic_energy_adjustment_damping = 0.15
    recognizer.dynamic_energy_ratio = 1.5
    print(f"Calibrated. Starting energy threshold: {recognizer.energy_threshold:.0f} "
          f"(adaptive)")
    # A sane close-talk wake-word threshold is a few hundred to low thousands. A
    # huge value means the selected input is sitting on constant loud noise or
    # garbage, so normal speech won't clear the bar (or clipping drowns it) and
    # listen() will fail instantly on every phrase. Flag it rather than pretend.
    if recognizer.energy_threshold > 4000:
        print("WARNING: that energy threshold is abnormally high — the mic is "
              "picking up constant loud noise/garbage, so speech may not "
              "register. Fix the mic level/permission in Windows (see the device "
              "warning above), or run `python listener.py` to re-check.")


# ============================================
# FEATURE ADDED: silence/inactivity detection in listen() (timeout param -> None)
# ============================================
def listen(timeout=None):
    """Capture one spoken phrase and return the recognized lowercase text.

    Args:
        timeout: max seconds to wait for speech to *start* before giving up.
            None (default) blocks until someone speaks. Conversation mode passes
            a value so a stretch of silence ends the follow-up window.

    Returns:
        - the recognized command (non-empty str) on success
        - "" when audio was captured but not understood, or on a mic/API error
        - None when `timeout` elapsed with no speech (silence). Only possible
          when `timeout` is set; lets the caller detect inactivity.
    """
    try:
        with sr.Microphone(device_index=MIC_INDEX) as source:
            print("Listening...")
            # PHRASE_TIME_LIMIT is the hard cap on one phrase's length; the short
            # pause_threshold above is what actually ends normal phrases quickly,
            # so this cap almost never bites (see its definition for details).
            audio = recognizer.listen(
                source, timeout=timeout, phrase_time_limit=PHRASE_TIME_LIMIT
            )
    except sr.WaitTimeoutError:
        return None  # silence — no phrase began within `timeout`
    except Exception as e:
        print(f"Microphone error: {e}")
        return ""

    try:
        command = recognizer.recognize_google(audio, language="en-US")
        command = command.lower()
        print("You said:", command)
        return command
    except sr.UnknownValueError:
        print("Could not understand audio")
        return ""
    except sr.RequestError:
        print("API error")
        return ""
# ============================================
# END: silence/inactivity detection in listen()
# ============================================


if __name__ == "__main__":
    # Mic doctor: `python listener.py` classifies every input device and shows
    # which (if any) is selectable, so you can re-test after each Windows mic
    # change without launching the whole assistant.
    print("=== JARVIS mic doctor ===")
    print(f"Windows default input: {_default_input_name() or '(none)'}")
    print("Per-device classification (usable = a real, non-saturated mic):")
    picked = _pick_input_device(verbose=True)
    print(f"\nWould select: {'device #' + str(picked) if picked is not None else 'system default (no usable mic found)'}")
    if picked is not None:
        print("Calibrating the selected device...")
        calibrate()
