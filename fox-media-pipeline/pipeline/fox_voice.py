#!/usr/bin/env python3
"""DARK TRACE voice: Kokoro-82M (Apache-2.0) with word timestamps taken from the model itself.

The stock kokoro-v1.0.onnx does not expose its per-phoneme durations. make_timed_model() adds the
predicted-duration tensor ('/encoder/Gather_output_0') as a graph output named 'duration', which
kokoro-onnx (>=0.6) reads to report when each phoneme is spoken. The audio is generated FROM these
durations, so caption timings are the actual speech timings, not estimates.
"""
import os, re
import numpy as np

# Pronunciation lexicon (IPA, Kokoro/misaki symbols). Keys are matched case-insensitively.
LEXICON = {
    "dyatlov": "djˈɑːtlɔf",
    "ural": "jˈʊɹəl",
    "shud": "ʃˈʊd",
    "somerton": "sˈʌmɚtən",
    "tamám": "tæmˈɑːm",
    "tamam": "tæmˈɑːm",
}


def make_timed_model(src, dst):
    if os.path.exists(dst):
        return dst
    import onnx
    from onnx import helper, TensorProto
    m = onnx.load(src)
    m.graph.node.append(helper.make_node("Identity", ["/encoder/Gather_output_0"], ["duration"]))
    m.graph.output.append(helper.make_tensor_value_info("duration", TensorProto.INT64, ["n"]))
    onnx.save(m, dst)
    return dst


class Voice:
    def __init__(self, model, voices, voice="am_fenrir", speed=0.92):
        from kokoro_onnx import Kokoro
        timed = make_timed_model(model, model.replace(".onnx", "-timed.onnx"))
        self.k = Kokoro(timed, voices)
        assert self.k.has_timings, "model does not report durations"
        self.speed = speed
        # voice may be a blend: "am_michael:0.6+am_fenrir:0.4"
        if "+" in voice or ":" in voice:
            parts = [(v.split(":")[0], float(v.split(":")[1]) if ":" in v else 1.0) for v in voice.split("+")]
            tot = sum(w for _, w in parts)
            self.voice = sum(self.k.get_voice_style(n) * (w / tot) for n, w in parts)
        else:
            self.voice = voice

    def _ph(self, text):
        return self.k.tokenizer.phonemize(text, "en-us").strip()

    def phonemes(self, text):
        ph = self._ph(text)
        for w in re.findall(r"[\wÀ-ž]+", text):
            key = w.lower()
            if key in LEXICON:
                default = self._ph(w)
                if default and default in ph:
                    ph = ph.replace(default, LEXICON[key], 1)
        return " ".join(ph.split())

    def say(self, tts_text):
        """Returns audio (float32, 24 kHz), sample rate, and per-tts-word (start, end) in seconds."""
        ph = self.phonemes(tts_text)
        audio, sr, spoken = self.k.create_timed(ph, voice=self.voice, speed=self.speed, is_phonemes=True)
        # Align per-word phonemes to the spoken phoneme stream (espeak merges small words like
        # "from the" -> "fɹʌmðɪ", so we align characters instead of counting spaces).
        strip = lambda c: c in "ˈˌ .,!?;:—-'\"" 
        sent = [(i, t.phoneme) for i, t in enumerate(spoken) if not strip(t.phoneme)]
        words = tts_text.split()
        wchars, owner = [], []
        for wi, w in enumerate(words):
            for c in self.phonemes(w):
                if not strip(c):
                    wchars.append(c); owner.append(wi)
        import difflib
        sm = difflib.SequenceMatcher(a=wchars, b=[c for _, c in sent], autojunk=False)
        first, last = [None] * len(words), [None] * len(words)
        for blk in sm.get_matching_blocks():
            for k in range(blk.size):
                wi = owner[blk.a + k]; ti = sent[blk.b + k][0]
                if first[wi] is None:
                    first[wi] = ti
                last[wi] = ti
        wt = []
        for wi in range(len(words)):
            if first[wi] is None:
                wt.append(None)
            else:
                wt.append((spoken[first[wi]].start, spoken[last[wi]].end))
        exact = sum(x is not None for x in wt)
        # fill unmatched words between neighbours
        for wi in range(len(words)):
            if wt[wi] is None:
                prev = next((wt[j][1] for j in range(wi - 1, -1, -1) if wt[j]), spoken[0].start)
                nxt = next((wt[j][0] for j in range(wi + 1, len(words)) if wt[j]), spoken[-1].end)
                wt[wi] = (prev, max(prev, nxt))
        for wi in range(1, len(words)):  # keep monotonic
            if wt[wi][0] < wt[wi - 1][0]:
                wt[wi] = (wt[wi - 1][1], max(wt[wi - 1][1], wt[wi][1]))
        return np.asarray(audio, np.float32), sr, wt, exact / len(words)


def map_display_words(display, tts, tts_times):
    """Map timings of the spoken (tts) words onto the displayed caption words."""
    import difflib
    norm = lambda w: re.sub(r"[^\w]", "", w.lower())
    d, s = display.split(), tts.split()
    if len(d) == len(s):
        return list(zip(d, tts_times))
    sm = difflib.SequenceMatcher(a=[norm(x) for x in d], b=[norm(x) for x in s], autojunk=False)
    out = [None] * len(d)
    for tag, a0, a1, b0, b1 in sm.get_opcodes():
        if tag == "equal":
            for k in range(a1 - a0):
                out[a0 + k] = tts_times[b0 + k]
        else:
            if b1 > b0:
                t0, t1 = tts_times[b0][0], tts_times[b1 - 1][1]
            else:
                t0 = t1 = tts_times[max(0, b0 - 1)][1]
            n = a1 - a0
            for k in range(n):
                out[a0 + k] = (t0 + (t1 - t0) * k / n, t0 + (t1 - t0) * (k + 1) / n)
    return list(zip(d, out))


# ---------------------------------------------------------------- forced alignment on the finished track
# PocketSphinx (BSD licence, bundled US-English acoustic model) aligns the known narration text to the
# actual audio samples, so caption times are measured from the finished audio, not taken from the TTS.
EXTRA_DICT = {
    "dyatlov": "D Y AA T L AO F",
    "somerton": "S AH M ER T AH N",
    "tamam": "T AH M AA M",
    "shood": "SH UH D",
    "kholat": "K OW L AA T",
    "syakhl": "S Y AA K AH L",
}


def _tokens(text):
    t = re.sub(r"[^a-z' \-]", " ", text.lower().replace("á", "a")).replace("-", " ")
    return t.split()


def _segments_to_word_times(tts, segs):
    """Group decoder token segments into original whitespace-delimited words.

    Return None on any mismatch so callers can use model-derived timestamps.
    """
    result, index = [], 0
    for word in tts.split():
        count = len(_tokens(word))
        if count == 0 or index + count > len(segs):
            return None
        result.append((segs[index][1], segs[index + count - 1][2]))
        index += count
    return result if index == len(segs) else None


def align_lines(pcm16k, lines):
    """pcm16k: int16 mono 16 kHz of the finished mix. lines: list of (tts_text, t_start, t_end) in seconds.
    Returns per line: list of (start, end) for each space-separated tts word, or None if alignment failed."""
    from pocketsphinx import Decoder
    d = Decoder(samprate=16000)
    for w, p in EXTRA_DICT.items():
        if d.lookup_word(w) is None:
            d.add_word(w, p, True)
    out = []
    for tts, t0, t1 in lines:
        off = max(0.0, t0 - 0.3)
        a, b = int(off * 16000), int((t1 + 0.3) * 16000)
        toks = _tokens(tts)
        missing = [w for w in toks if d.lookup_word(w) is None]
        if missing:
            out.append(None); continue
        try:
            d.set_align_text(" ".join(toks))
            d.start_utt(); d.process_raw(pcm16k[a:b].tobytes(), full_utt=True); d.end_utt()
            segs = [(re.sub(r"\(\d+\)", "", s.word), off + s.start_frame / 100, off + (s.end_frame + 1) / 100)
                    for s in d.seg() if not s.word.startswith(("<", "["))]
        except Exception:
            out.append(None); continue
        if [w for w, _, _ in segs] != toks:
            out.append(None); continue
        # Map phoneme-aligned token segments back to whitespace-delimited words.
        # If tokenization and decoder segmentation disagree, fall back to model timings
        # rather than crashing the entire render.
        res = _segments_to_word_times(tts, segs)
        if res is None:
            out.append(None)
            continue
        out.append(res)
    return out
