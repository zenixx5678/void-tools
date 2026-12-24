import os
import time

import pytest

from voidtools import sorter
from voidtools.journal import Journal
from voidtools.rules import DEFAULT_RULES


def _write(path, data=b"x"):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


def test_is_ignored():
    assert sorter.is_ignored("movie.mp4.crdownload")
    assert sorter.is_ignored("Thumbs.db")
    assert sorter.is_ignored("~$document.docx")
    assert sorter.is_ignored("archive.part")
    assert not sorter.is_ignored("photo.jpg")


def test_default_matching_basic():
    rules = DEFAULT_RULES
    assert sorter.match_category("photo.jpg", "x/photo.jpg", rules)[0] == "Images"
    assert sorter.match_category("movie.MP4", "x/movie.MP4", rules)[0] == "Videos"
    assert sorter.match_category("report.pdf", "x/report.pdf", rules)[0] == "PDF_Other"
    assert sorter.match_category("file.unknownext", "x/file.unknownext", rules) is None


def test_pdf_rules_size_and_keywords(tmp_path):
    rules = {
        "PDF_Books": {"folder": "PDF/Books", "extensions": [".pdf"], "name_contains": ["book"],
                      "size_min_mb": 1},
        "PDF_Other": {"folder": "PDF/Other", "extensions": [".pdf"], "is_default_pdf": True},
    }
    big_book = _write(tmp_path / "my book.pdf", b"a" * (2 * 1024 * 1024))
    small_book = _write(tmp_path / "book_small.pdf", b"a" * 1000)
    other = _write(tmp_path / "other.pdf", b"a" * 1000)
    assert sorter.match_category(big_book.name, str(big_book), rules)[0] == "PDF_Books"
    assert sorter.match_category(small_book.name, str(small_book), rules)[0] == "PDF_Other"
    assert sorter.match_category(other.name, str(other), rules)[0] == "PDF_Other"


def test_nested_conditions_and():
    rules = {
        "Invoices": {
            "folder": "Invoices", "extensions": [".txt"],
            "conditions": {"logic": "AND", "rules": [
                {"type": "name_contains", "keywords": ["invoice"]},
                {"type": "size_min", "value": 1},
            ]},
        },
        "Rest": {"folder": "Rest", "extensions": [".txt"], "is_default_pdf": True},
    }
    assert sorter.match_rule("invoice_2026.txt", "x/invoice_2026.txt", rules["Invoices"], None) is False
    # размер проверяется по реальному файлу
    import tempfile
    from pathlib import Path
    with tempfile.TemporaryDirectory() as tmp:
        big = Path(tmp) / "invoice_big.txt"
        big.write_bytes(b"0" * (2 * 1024 * 1024))
        small = Path(tmp) / "invoice_small.txt"
        small.write_bytes(b"0" * 10)
        assert sorter.match_rule(big.name, str(big), rules["Invoices"], None) is True
        assert sorter.match_rule(small.name, str(small), rules["Invoices"], None) is False
        plain = Path(tmp) / "letter.txt"
        plain.write_bytes(b"0" * (2 * 1024 * 1024))
        assert sorter.match_rule(plain.name, str(plain), rules["Invoices"], None) is False


def test_regex_matching_case_insensitive():
    rule = {"folder": "F", "extensions": [".log"], "regex": [r"error|fail"]}
    assert sorter.match_rule("app_ERROR.log", "x/app_ERROR.log", rule)
    assert not sorter.match_rule("app_info.log", "x/app_info.log", rule)


def test_build_plan_makes_no_changes(tmp_path):
    folder = tmp_path / "Downloads"
    _write(folder / "photo.jpg")
    _write(folder / "film.mp4")
    _write(folder / "partial.crdownload")
    _write(folder / "unknown.xyz")
    folder.joinpath("subdir").mkdir()

    plan = sorter.build_plan(str(folder), DEFAULT_RULES)
    assert plan["exists"] is True
    names = {m["name"]: m for m in plan["moves"]}
    assert set(names) == {"photo.jpg", "film.mp4"}
    assert names["photo.jpg"]["category"] == "Images"
    assert names["film.mp4"]["category"] == "Videos"
    skipped_names = {s["name"] for s in plan["skipped"]}
    assert skipped_names == {"partial.crdownload", "unknown.xyz"}
    assert plan["total_bytes"] == 2
    # на диске ничего не изменилось
    assert not (folder / "Images").exists()
    assert (folder / "photo.jpg").exists()


def test_apply_plan_moves_and_journal_then_undo(tmp_path):
    folder = tmp_path / "Downloads"
    _write(folder / "photo.jpg", b"12345")
    _write(folder / "report.pdf", b"%PDF-1.4")
    _write(folder / "notes.txt", b"hello")
    journal = Journal(tmp_path / "journal.json")

    plan = sorter.build_plan(str(folder), DEFAULT_RULES)
    result = sorter.apply_plan(plan, journal)
    assert result["moved"] == 3
    assert (folder / "Images" / "photo.jpg").exists()
    assert (folder / "PDF" / "Other" / "report.pdf").exists()
    assert (folder / "Documents" / "notes.txt").exists()
    assert not (folder / "photo.jpg").exists()
    entry = journal.last_undoable_sort()
    assert entry and len(entry["moves"]) == 3

    undo = sorter.undo_last_sort(journal)
    assert undo["restored"] == 3 and undo["failed"] == 0
    assert (folder / "photo.jpg").exists()
    assert (folder / "notes.txt").exists()
    assert not (folder / "Images").exists() or not any((folder / "Images").iterdir())
    assert journal.last_undoable_sort() is None
    assert any(e["kind"] == "undo" for e in journal.entries)


def test_conflict_renames_and_undo_returns_to_original_name(tmp_path):
    folder = tmp_path / "Downloads"
    _write(folder / "photo.jpg", b"new")
    _write(folder / "Images" / "photo.jpg", b"old")
    journal = Journal(tmp_path / "journal.json")

    plan = sorter.build_plan(str(folder), DEFAULT_RULES)
    assert plan["moves"][0]["conflict"] is True
    sorter.apply_plan(plan, journal)
    assert (folder / "Images" / "photo.jpg").read_bytes() == b"old"
    assert (folder / "Images" / "photo_1.jpg").read_bytes() == b"new"

    sorter.undo_last_sort(journal)
    assert (folder / "photo.jpg").read_bytes() == b"new"
    assert (folder / "Images" / "photo.jpg").read_bytes() == b"old"
    assert not (folder / "Images" / "photo_1.jpg").exists()


def test_undo_does_not_overwrite_existing_source(tmp_path):
    folder = tmp_path / "Downloads"
    _write(folder / "photo.jpg", b"one")
    journal = Journal(tmp_path / "journal.json")
    plan = sorter.build_plan(str(folder), DEFAULT_RULES)
    sorter.apply_plan(plan, journal)
    # пользователь создал новый файл с тем же именем на старом месте
    _write(folder / "photo.jpg", b"two")
    undo = sorter.undo_last_sort(journal)
    assert undo["restored"] == 0 and undo["failed"] == 1
    assert (folder / "photo.jpg").read_bytes() == b"two"
    assert (folder / "Images" / "photo.jpg").read_bytes() == b"one"
    # запись остаётся в журнале, чтобы можно было повторить попытку
    assert journal.last_undoable_sort() is not None


def test_sort_by_date_folder(tmp_path):
    folder = tmp_path / "Downloads"
    photo = _write(folder / "photo.jpg", b"x")
    stamp = time.mktime((2024, 5, 17, 12, 0, 0, 0, 0, -1))
    os.utime(photo, (stamp, stamp))
    plan = sorter.build_plan(str(folder), DEFAULT_RULES, sort_by_date=True)
    assert plan["moves"][0]["dest_dir"].endswith(os.path.join("Images", "2024-05"))


def test_content_detection_overrides_wrong_extension(tmp_path):
    folder = tmp_path / "Downloads"
    _write(folder / "fake_text.txt", b"\x89PNG\r\n\x1a\n" + b"0" * 32)
    _write(folder / "doc.docx", b"PK\x03\x04" + b"0" * 32)  # контейнер не переопределяется

    plan_off = sorter.build_plan(str(folder), DEFAULT_RULES, content_detection=False)
    cats_off = {m["name"]: m["category"] for m in plan_off["moves"]}
    assert cats_off["fake_text.txt"] == "Documents"

    plan_on = sorter.build_plan(str(folder), DEFAULT_RULES, content_detection=True)
    cats_on = {m["name"]: m["category"] for m in plan_on["moves"]}
    assert cats_on["fake_text.txt"] == "Images"
    assert cats_on["doc.docx"] == "Documents"


def test_missing_folder_plan(tmp_path):
    journal = Journal(tmp_path / "journal.json")
    plan = sorter.build_plan(str(tmp_path / "nope"), DEFAULT_RULES)
    assert plan["exists"] is False and plan["moves"] == []
    result = sorter.apply_plan(plan, journal)
    assert result["moved"] == 0
    assert journal.last_undoable_sort() is None


def test_undo_without_history_returns_none(tmp_path):
    journal = Journal(tmp_path / "journal.json")
    assert sorter.undo_last_sort(journal) is None


def test_multiple_sessions_undo_only_last(tmp_path):
    folder = tmp_path / "Downloads"
    journal = Journal(tmp_path / "journal.json")
    _write(folder / "a.jpg", b"1")
    sorter.apply_plan(sorter.build_plan(str(folder), DEFAULT_RULES), journal)
    _write(folder / "b.mp4", b"2")
    sorter.apply_plan(sorter.build_plan(str(folder), DEFAULT_RULES), journal)
    undo = sorter.undo_last_sort(journal)
    assert undo["restored"] == 1
    assert (folder / "b.mp4").exists()
    assert (folder / "Images" / "a.jpg").exists()
    assert journal.last_undoable_sort()["meta"]["moved"] == 1
