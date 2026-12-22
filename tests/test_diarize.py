"""La part pròpia de la diarització (finestres, memòria de parlants i trams), sense baixar cap model."""

import numpy as np
import pytest

from fabra_subs import diarize, nemotron
from fabra_subs.nemotron import CACHE, CHUNK, FACTOR, HIDDEN, HOP, LOOKAHEAD, MAX_SPEAKERS, Nemotron, SpeakerCache


def reference_select(probs):
    """Traducció línia a línia, amb bucles, de SelectFrames de sherpa-onnx."""
    f = np.float32
    count, stride, inf = len(probs), len(probs) + 1, f(np.inf)
    boost, budget = f(np.log(f(2))), CACHE // MAX_SPEAKERS - 1
    scores = [-inf] * (MAX_SPEAKERS * stride)
    for t in range(count):
        comp = [np.log(max(f(0.25), 1 - probs[t][k])) for k in range(MAX_SPEAKERS)]
        total = f(0)
        for c in comp:
            total += c
        for k in range(MAX_SPEAKERS):
            if probs[t][k] > 0.5:
                scores[k * stride + t] = np.log(probs[t][k]) - comp[k] + total + boost
    for k in range(MAX_SPEAKERS):
        base = k * stride
        positive = sum(s > 0 for s in scores[base : base + count])
        for t in range(count):
            if positive >= budget // 2 and scores[base + t] <= 0:
                scores[base + t] = -inf
            elif t >= CACHE:
                scores[base + t] += f(0.05)
        order = sorted(range(base, base + count), key=lambda i: (-scores[i], i))
        for rank, i in enumerate(order[: min(count, budget * 3 // 2)]):
            if rank < budget * 3 // 4:
                scores[i] += 2 * boost
            scores[i] += boost
        scores[base + count] = inf
    order = sorted(range(len(scores)), key=lambda i: (-scores[i], i))[:CACHE]
    order = sorted(i if scores[i] != -inf else len(scores) for i in order)
    order += [len(scores)] * (CACHE - len(order))
    return [count if i == len(scores) else i % stride for i in order]


@pytest.mark.parametrize("speakers", [1, 2, 5, 8])
@pytest.mark.parametrize("frames", [300, 564])
def test_select_frames_matches_reference(speakers, frames):
    rng = np.random.default_rng(speakers * frames)
    probs = rng.beta(0.3, 0.3 * speakers, size=(frames, MAX_SPEAKERS)).astype(np.float32)
    probs[:, speakers:] = 0.01
    assert nemotron.select_frames(probs).tolist() == reference_select(probs)


def test_select_frames_keeps_a_quiet_speaker():
    probs = np.full((564, MAX_SPEAKERS), 0.01, dtype=np.float32)
    probs[:540, 0] = 0.99
    probs[540:, 1] = 0.9  # parla molt poc i menys clar
    chosen = nemotron.select_frames(probs)
    assert len(chosen) == CACHE
    assert set(range(540, 564)) <= set(chosen.tolist())


def test_cache_fills_then_stays_bounded():
    cache, rng = SpeakerCache(), np.random.default_rng(0)
    for _ in range(5):
        rows = len(cache.context) + CHUNK + LOOKAHEAD
        cache.update(rng.normal(size=(rows, HIDDEN)).astype(np.float32),
                     rng.normal(size=(rows * FACTOR, MAX_SPEAKERS)).astype(np.float32),
                     np.zeros(HIDDEN, dtype=np.float32))
        assert cache.cached == CACHE and CACHE <= len(cache.context) <= CACHE + nemotron.FIFO


class LoudnessSession:
    """Fa de model: el parlant 0 «parla» a les trames on l'àudio no és zero."""

    def run(self, _names, inputs):
        window, context = inputs["frontend/preemphasized"][0], inputs["context_embeds"][0]
        frames = (len(window) - nemotron.FFT) // HOP + 1
        rows = len(context) + -(-frames // FACTOR)
        logits = np.full((1, rows * FACTOR, MAX_SPEAKERS), -5, dtype=np.float32)
        for t in range(frames):
            center = window[t * HOP + nemotron.FFT // 2 :][:HOP]
            if np.abs(center).max(initial=0) > 0:
                logits[0, len(context) * FACTOR + t, 0] = 5
        embeds = np.zeros((1, rows, HIDDEN), dtype=np.float32)
        return logits, embeds, np.zeros(HIDDEN, dtype=np.float32)


@pytest.mark.parametrize("seconds", [0.005, 1.0, 27.2, 30.4, 30.41, 95.123])
def test_windows_cover_the_audio_once_and_in_place(seconds):
    model = Nemotron.__new__(Nemotron)
    model.session = LoudnessSession()
    audio = np.zeros(int(seconds * 16000), dtype=np.float32)
    rng = np.random.default_rng(1)
    loud = np.repeat(rng.random(len(audio) // HOP + 1) > 0.5, HOP)[: len(audio)]
    audio[loud] = rng.normal(size=loud.sum()) + 3
    got = model.activity(audio)
    assert got.shape == (len(audio) // HOP, MAX_SPEAKERS)
    # la primera mostra d'un silenci encara arrossega l'anterior per la preèmfasi: es mira des de la segona
    want = np.abs(audio[: len(got) * HOP].reshape(-1, HOP)[:, 1:]).max(1, initial=0) > 0
    tail = np.r_[False, want[:-1]] & ~want
    assert (got[:, 0] == (want | tail)).all()


def test_activity_to_segments_with_overlap():
    active = np.zeros((300, MAX_SPEAKERS), dtype=bool)
    active[0:200, 0] = True
    active[150:300, 3] = True
    assert nemotron.activity_to_segments(active, 2.995) == [(0.0, 2.0, 0), (1.5, 2.995, 3)]


def test_keep_main_speakers():
    segs = [(0.0, 5.0, 0), (5.0, 5.2, 1), (6.0, 9.0, 2)]
    assert diarize.keep_main_speakers(segs, 2) == [segs[0], segs[2]]
    assert diarize.keep_main_speakers(segs, 5) == segs


@pytest.mark.parametrize("n, nemotron_used", [(-1, True), (2, True), (8, True), (9, False)])
def test_diarizer_engine_by_number_of_speakers(monkeypatch, n, nemotron_used):
    monkeypatch.setattr(diarize, "ensure_nemotron", lambda: "model.onnx")
    monkeypatch.setattr(diarize, "Nemotron", lambda path, threads=None: "nemotron")
    monkeypatch.setattr(diarize, "ClusteringDiarizer", lambda n, threads=None: "clustering")
    d = diarize.Diarizer(n)
    assert (d.nemotron, d.clustering) == (("nemotron", None) if nemotron_used else (None, "clustering"))


def test_download_rejects_a_wrong_file(tmp_path):
    source = tmp_path / "a.bin"
    source.write_bytes(b"res")
    with pytest.raises(RuntimeError, match="SHA-256"):
        diarize._download(source.as_uri(), tmp_path / "b.bin", sha256="00")
    assert not (tmp_path / "b.bin").exists() and not (tmp_path / "b.bin.part").exists()
