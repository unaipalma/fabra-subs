import subprocess
import shutil
import types

import numpy as np
import pytest

from fabra_subs.asr import finalize_word_ends, proportional_words, tokens_to_words
from fabra_subs.nemo_engine import hypothesis_words
from fabra_subs.audio import SAMPLE_RATE, load_audio, split_on_silence, write_wav

SR = SAMPLE_RATE


def tone(seconds, freq=220.0, amp=0.3):
    t = np.arange(int(seconds * SR)) / SR
    return (amp * np.sin(2 * np.pi * freq * t)).astype(np.float32)


def silence(seconds):
    return np.zeros(int(seconds * SR), dtype=np.float32)


def test_short_audio_is_one_chunk():
    chunks = split_on_silence(tone(8))
    assert len(chunks) == 1
    assert chunks[0].start == 0 and chunks[0].end == 8 * SR


def test_cuts_land_in_silence():
    # 3 "frases" de 9 s separades per 1 s de silenci → els talls han de caure als silencis
    audio = np.concatenate([tone(9), silence(1), tone(9), silence(1), tone(9)])
    chunks = split_on_silence(audio, max_seconds=20)
    assert all(c.end - c.start <= 20 * SR for c in chunks)
    for c in chunks[:-1]:
        cut = c.end / SR
        assert 9.0 <= cut <= 10.0 or 19.0 <= cut <= 20.0
    # cobreix tot el so
    assert chunks[0].start == 0 and chunks[-1].end == len(audio)


def test_pure_silence_is_dropped():
    audio = np.concatenate([tone(5), silence(25), tone(5)])
    chunks = split_on_silence(audio, max_seconds=10)
    total_voiced = sum(c.end - c.start for c in chunks)
    assert total_voiced < len(audio)
    assert split_on_silence(silence(30)) == []


def test_chunks_respect_max_without_silence():
    chunks = split_on_silence(tone(65), max_seconds=20)
    assert len(chunks) >= 4
    assert all(c.end - c.start <= 20 * SR for c in chunks)
    assert sum(c.end - c.start for c in chunks) == 65 * SR


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="cal ffmpeg")
def test_load_audio_resamples_video(tmp_path):
    wav = tmp_path / "in.wav"
    write_wav(wav, tone(2))
    mp4 = tmp_path / "in.mp4"
    subprocess.run(
        ["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=black:s=64x64:d=2",
         "-i", str(wav), "-ar", "44100", "-ac", "2", "-shortest", "-c:v", "libx264", "-c:a", "aac", str(mp4)],
        check=True,
    )
    audio = load_audio(mp4)
    assert audio.dtype == np.float32
    assert abs(len(audio) / SR - 2.0) < 0.1


def test_hypothesis_words_with_seconds():
    hyp = types.SimpleNamespace(
        text="bon dia",
        timestamp={"word": [{"word": "bon", "start": 0.2, "end": 0.4}, {"word": "dia", "start": 0.5, "end": 0.8}]},
    )
    ws, exact = hypothesis_words(hyp, 10.0, 15.0, 0.04)
    assert exact
    assert [(w.text, w.start, w.end) for w in ws] == [("bon", 10.2, 10.4), ("dia", 10.5, 10.8)]


def test_hypothesis_words_with_frame_offsets():
    hyp = types.SimpleNamespace(text="hola", timestamp={"word": [{"word": "hola", "start_offset": 5, "end_offset": 10}]})
    ws, exact = hypothesis_words(hyp, 1.0, 5.0, 0.04)
    assert exact
    assert ws[0].start == pytest.approx(1.2) and ws[0].end == pytest.approx(1.4)


def test_hypothesis_without_timestamps_falls_back():
    ws, exact = hypothesis_words("un dos tres", 0.0, 3.0, None)
    assert not exact
    assert [w.text for w in ws] == ["un", "dos", "tres"]
    assert ws[0].start == 0.0 and ws[-1].end == pytest.approx(3.0)


def test_proportional_words_empty():
    assert proportional_words("", 0, 1) == []


def test_finalize_gives_single_frame_words_a_duration():
    from fabra_subs.subtitles import Word

    ws = finalize_word_ends([Word("a", 1.0, 1.04), Word("b", 1.3, 1.34), Word("c", 5.0, 5.04)])
    assert ws[0].end == pytest.approx(1.3)   # fins a la següent
    assert ws[1].end == pytest.approx(1.9)   # màxim 0,6 s
    assert ws[2].end == pytest.approx(5.6)


def test_tokens_to_words_sherpa_style():
    # sherpa-onnx dona subparaules amb espai inicial i el temps de cada una
    toks = [" el", " g", "u", "an", "y", "ador", " de"]
    times = [0.0, 0.24, 0.32, 0.36, 0.44, 0.52, 0.8]
    ws = tokens_to_words(toks, times, offset=10.0, chunk_end=20.0)
    assert [w.text for w in ws] == ["el", "guanyador", "de"]
    assert ws[1].start == pytest.approx(10.24) and ws[1].end == pytest.approx(10.52)


def test_tokens_to_words_sentencepiece_marker():
    ws = tokens_to_words(["▁bon", "▁di", "a"], [0.1, 0.5, 0.6], offset=0.0, chunk_end=5.0)
    assert [w.text for w in ws] == ["bon", "dia"]


def test_tokens_to_words_space_only_token():
    # vist amb FABRA a sherpa-onnx: «▁» sol i després «olímpics» → paraula nova
    ws = tokens_to_words([" jocs", " ", "olímpics"], [0.0, 0.3, 0.32], offset=0.0, chunk_end=5.0)
    assert [w.text for w in ws] == ["jocs", "olímpics"]


def test_assign_speakers_by_overlap_and_order():
    from fabra_subs.diarize import assign_speakers
    from fabra_subs.subtitles import Word

    ws = [Word("a", 0.0, 0.5), Word("b", 1.0, 1.5), Word("c", 3.0, 3.4), Word("d", 9.0, 9.2)]
    segs = [(0.0, 2.0, 5), (2.5, 4.0, 0)]
    out = assign_speakers(ws, segs)
    assert [w.speaker for w in out] == [1, 1, 2, 2]  # «d» no té segment: el més proper


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="cal ffmpeg")
def test_selftest_runs():
    pytest.importorskip("sherpa_onnx")
    from fabra_subs.selftest import run

    assert len(run()) >= 3  # 4 si hi ha faster-whisper
