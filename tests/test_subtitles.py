import json

from fabra_subs.subtitles import Layout, Word, build_cues, to_json, to_srt, to_txt, to_vtt, wrap_lines


def words(spec):
    """spec: [(text, start, end), ...]"""
    return [Word(t, s, e) for t, s, e in spec]


def test_srt_timestamps_and_numbering():
    cues = build_cues(words([("bon", 0.0, 0.3), ("dia", 0.35, 0.7), ("a", 5.0, 5.1), ("tothom", 5.15, 5.6)]))
    srt = to_srt(cues)
    assert srt.startswith("1\n00:00:00,000 --> 00:00:01,000\nbon dia\n")
    assert "2\n00:00:05,000 --> 00:00:06,000\na tothom\n" in srt


def test_vtt_header_and_dot_separator():
    vtt = to_vtt(build_cues(words([("hola", 3661.5, 3662.0)])))
    assert vtt.startswith("WEBVTT\n")
    assert "01:01:01.500 --> 01:01:02.500" in vtt


def test_gap_opens_new_cue():
    cues = build_cues(words([("una", 0, 0.3), ("dues", 0.4, 0.7), ("tres", 2.0, 2.3)]))
    assert [c.text for c in cues] == ["una dues", "tres"]


def test_duration_limit():
    ws = [Word(f"p{i}", i * 0.5, i * 0.5 + 0.4) for i in range(30)]
    cues = build_cues(ws, Layout(max_duration=6.0))
    assert all(c.end - c.start <= 6.0 + 1e-9 for c in cues)
    assert sum(len(c.words) for c in cues) == 30


def test_char_limit_and_wrapping():
    text = "el model fabra transcriu en català amb una taxa d'error molt baixa a la majoria de conjunts"
    ws = [Word(t, i * 0.2, i * 0.2 + 0.15) for i, t in enumerate(text.split())]
    layout = Layout(max_chars=42, max_lines=2, max_duration=60)
    cues = build_cues(ws, layout)
    for c in cues:
        lines = wrap_lines(c.text, 42, 2)
        assert len(lines) <= 2
        assert all(len(line) <= 42 for line in lines)
    assert " ".join(c.text for c in cues) == text


def test_wrap_balances_lines():
    lines = wrap_lines("aquesta és una frase prou llarga per ocupar dues línies", 42, 2)
    assert len(lines) == 2
    assert abs(len(lines[0]) - len(lines[1])) <= 8


def test_cues_never_overlap_and_min_duration():
    cues = build_cues(words([("a", 0.0, 0.05), ("b", 0.9, 0.95), ("c", 1.1, 1.15)]), Layout(max_gap=0.5))
    for a, b in zip(cues, cues[1:]):
        assert a.end <= b.start
    assert cues[-1].end - cues[-1].start >= 1.0 - 1e-9


def test_txt_paragraphs():
    cues = build_cues(words([("primer", 0, 0.5), ("segon", 10, 10.5)]))
    assert to_txt(cues) == "primer\n\nsegon\n"


def test_json_roundtrip():
    data = json.loads(to_json(build_cues(words([("això", 1.0, 1.4)])), model="m"))
    assert data["model"] == "m"
    assert data["segments"][0]["text"] == "això"
    assert data["segments"][0]["words"][0] == {"text": "això", "start": 1.0, "end": 1.4}


def test_empty():
    assert to_srt(build_cues([])) == ""
    assert to_txt(build_cues([])) == ""


def test_wrap_single_long_word():
    w = "x" * 60
    assert wrap_lines(w, 42, 2) == [w]
    assert w in to_srt(build_cues([Word(w, 0, 1)]))


def test_no_overlap_when_next_cue_starts_right_after():
    # cas real vist amb NeMo: l'últim mot d'un tros i el primer del següent gairebé es toquen
    cues = build_cues(words([("a", 11.92, 11.96), ("b", 12.0, 12.4), ("c", 12.5, 12.6)]),
                      Layout(max_gap=0.01))
    for x, y in zip(cues, cues[1:]):
        assert x.start < x.end <= y.start


def test_words_with_identical_times_still_give_valid_cues():
    ws = [Word("paraula", 33.38, 33.38) for _ in range(20)]
    cues = build_cues(ws)
    assert sum(len(c.words) for c in cues) == 20
    for x, y in zip(cues, cues[1:]):
        assert x.start < x.end <= y.start


def test_cue_breaks_when_lines_cannot_fit():
    # cas real amb FABRA: 83 caràcters en total, però no hi ha cap tall que deixi dues línies de ≤42
    text = "l'absolutisme al republicanisme nacionalisme i la creença que el país pertany al"
    ws = [Word(t, i * 0.2, i * 0.2 + 0.15) for i, t in enumerate(text.split())]
    for c in build_cues(ws, Layout(max_duration=60)):
        assert all(len(line) <= 42 for line in wrap_lines(c.text, 42, 2))


def test_sentence_end_closes_cue():
    cues = build_cues(words([("Hola.", 0.0, 0.4), ("Com", 0.5, 0.7), ("va?", 0.75, 1.0),
                             ("Molt", 1.3, 1.5), ("bé.", 1.55, 1.8), ("I", 1.9, 2.0), ("tu?", 2.05, 2.3)]))
    assert [c.text for c in cues] == ["Hola. Com va?", "Molt bé. I tu?"]


def test_full_cue_breaks_after_last_comma_not_orphan():
    text = ("la policia ha dit que el cos, segons sembla, havia estat allà durant aproximadament un dia "
            "sencer abans de trobar-lo")
    toks = text.split()
    ws = [Word(t, i * 0.25, i * 0.25 + 0.2) for i, t in enumerate(toks)]
    cues = build_cues(ws, Layout(max_duration=60))
    assert cues[0].text.endswith("sembla,")
    assert all(len(c.words) > 1 for c in cues)


def test_no_single_word_tail_cue():
    text = "la policia ha dit que el cos semblava haver estat allà durant aproximadament un dia."
    ws = [Word(t, i * 0.3, i * 0.3 + 0.25) for i, t in enumerate(text.split())]
    cues = build_cues(ws, Layout(max_duration=60))
    assert len(cues) == 2
    assert len(cues[1].text) >= 16
    assert " ".join(c.text for c in cues) == text


def test_ass_karaoke():
    from fabra_subs.subtitles import to_ass

    ass = to_ass(build_cues(words([("Bon", 1.0, 1.3), ("dia.", 1.4, 1.8)])))
    assert "[Events]" in ass and "Style: Default" in ass
    line = [l for l in ass.splitlines() if l.startswith("Dialogue:")][0]
    assert line.startswith("Dialogue: 0,0:00:01.00,0:00:02.00,Default")
    assert "{\\kf30}Bon {\\kf50}dia." in line


def test_speaker_change_breaks_cue_and_labels():
    from fabra_subs.subtitles import to_txt, to_vtt

    ws = [Word("Hola,", 0.0, 0.3, 1), Word("què", 0.35, 0.5, 1), Word("tal?", 0.55, 0.8, 1),
          Word("Molt", 0.9, 1.1, 2), Word("bé.", 1.15, 1.4, 2)]
    cues = build_cues(ws)
    assert [c.text for c in cues] == ["Hola, què tal?", "Molt bé."]
    srt = to_srt(cues)
    assert "[P1] Hola, què tal?" in srt and "[P2] Molt bé." in srt
    assert "<v Parlant 2>Molt bé." in to_vtt(cues)
    assert to_txt(cues) == "Parlant 1: Hola, què tal?\n\nParlant 2: Molt bé.\n"


def test_single_speaker_has_no_labels():
    ws = [Word("Hola.", 0.0, 0.3, 1), Word("Adéu.", 5.0, 5.3, 1)]
    assert "[P" not in to_srt(build_cues(ws))


def test_cli_survives_cp1252_console(monkeypatch, capsys):
    import io
    import sys

    from fabra_subs import cli

    class Console(io.TextIOWrapper):  # una consola de Windows de veritat (no un fitxer)
        def isatty(self):
            return True

    out = Console(io.BytesIO(), encoding="cp1252", newline="\n")
    err = Console(io.BytesIO(), encoding="cp1252", newline="\n")
    monkeypatch.setattr(sys, "stdout", out)
    monkeypatch.setattr(sys, "stderr", err)
    assert cli._safe_console() == "OK"
    print("✓ dàlmata·", file=sys.stderr)  # no peta: el caràcter que no hi cap passa a «?»
    err.flush()
    assert err.buffer.getvalue() == "? dàlmata·\n".encode("cp1252")


def test_cli_writes_utf8_when_redirected(monkeypatch):
    import io
    import sys

    from fabra_subs import cli

    err = io.TextIOWrapper(io.BytesIO(), encoding="cp1252", newline="\n")
    monkeypatch.setattr(sys, "stderr", err)
    monkeypatch.setattr(sys, "stdout", io.TextIOWrapper(io.BytesIO(), encoding="cp1252", newline="\n"))
    cli._safe_console()
    print("→ àudio", file=sys.stderr)
    sys.stderr.flush()
    assert err.buffer.getvalue() == "→ àudio\n".encode("utf-8")
