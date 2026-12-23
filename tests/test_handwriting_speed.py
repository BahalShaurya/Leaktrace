"""Synthetic fixtures for automatic rotation and reader selection."""
import cv2
import numpy as np
import pytest

from decode import handwriting as hw


def mock_page():
    image = np.full((480, 880, 3), 255, np.uint8)
    for idx, text in enumerate(["Name two sources of energy.", "List the parts of a plant.",
                                "Describe their functions.", "What is a renewable resource?"]):
        cv2.putText(image, text, (45, 80 + 96 * idx), cv2.FONT_HERSHEY_SIMPLEX,
                    1.35, (90, 40, 20), 2, cv2.LINE_AA)
    return image


@pytest.mark.parametrize("turn", range(4))
def test_quick_rotation_without_loading_trocr(turn, monkeypatch):
    monkeypatch.setattr(hw, "trocr", lambda: pytest.fail("quick read must not load TrOCR"))
    image = mock_page()
    result, angle, mode = hw.read_oriented(np.rot90(image, turn).copy())
    assert angle == 90 * turn and mode == "fast"
    assert len(result) == 4
    assert "energy" in result[0][0]["text"].lower()


def test_blank_full_and_manual_mode(monkeypatch):
    monkeypatch.setattr(hw, "trocr", lambda: pytest.fail("blank page should not load TrOCR"))
    blank = np.full((100, 180, 3), 255, np.uint8)
    assert hw.read_oriented(blank, mode="full")[0] == []
    assert hw.read_oriented(blank, rotation=270)[1] == 270
    with pytest.raises(ValueError):
        hw.read_oriented(blank, rotation=30)
    monkeypatch.setattr(hw, "trocr", lambda: None)
    assert hw.read_oriented(mock_page(), mode="full", rotation=0)[2] == "fast"


def test_only_unclear_lines_are_read_again(monkeypatch):
    page, rows, seen = mock_page(), [[1], [2], [3], [4]], []
    quick = [dict(text="clear", uncertain=False), dict(text="maname two", uncertain=True), dict(text="Same words", uncertain=True), dict(text="guess", uncertain=True)]
    monkeypatch.setattr(hw, "row_crop", lambda image, row: row[0])
    monkeypatch.setattr(hw, "trocr", lambda: "model")
    monkeypatch.setattr(hw, "read_lines", lambda crops, model: seen.extend(crops) or [("Name two", .95), ("same words.", .5), ("other", .4)])
    result, reader = hw._unclear(page, rows, quick)
    assert seen == [2, 3, 4] and reader == "both"
    assert result[0] == (quick[0], None)                                   # clear lines are left alone
    assert result[1][0] == dict(text="Name two", uncertain=True) and result[1][1]["text"] == "maname two"
    assert result[2][0]["uncertain"] is False                               # both readers agree
    assert result[3][0]["text"] == "guess" and result[3][1]["text"] == "other"      # an unsure second reading never replaces the first
    monkeypatch.setattr(hw, "trocr", lambda: None)
    assert hw._unclear(page, rows, quick)[1] == "fast"


def test_blurred_writing_is_noticed():
    page = mock_page()
    assert not hw.blurred(page) and not hw.blurred(np.rot90(page, 1).copy(), 90)
    assert hw.blurred(cv2.GaussianBlur(page, (0, 0), 6))
    assert not hw.blurred(np.full((100, 180, 3), 255, np.uint8))


def test_slanted_baselines_do_not_merge_short_final_line(monkeypatch):
    # Mock detector output must use the detector's 1536-pixel working scale.
    image = np.full((864, 1536, 3), 255, np.uint8)
    probability = np.zeros(image.shape[:2], np.float32)
    cv2.line(probability, (80, 105), (740, 180), 1, 16)
    cv2.line(probability, (80, 145), (240, 164), 1, 16)
    monkeypatch.setattr(hw, "infer", lambda *_: probability[None, :, :])
    rows = list(hw.lines(image, None))
    assert [len(r) for r in rows] == [1, 1]
    crop = hw.row_crop(image, rows[0])
    assert crop.shape[0] < 72 and crop.shape[1] > 600
