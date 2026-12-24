import json

from voidtools.journal import Journal


def test_add_and_persist(tmp_path):
    path = tmp_path / "journal.json"
    journal = Journal(path)
    entry = journal.add("sort", "Сортировка: C:/Downloads", "Перемещено файлов: 2",
                        meta={"folder": "C:/Downloads", "moved": 2},
                        moves=[{"src": "a", "dst": "b"}, {"src": "c", "dst": "d"}])
    assert entry["id"] and entry["undone"] is False
    again = Journal(path)
    assert len(again.entries) == 1
    assert again.entries[0]["meta"]["moved"] == 2


def test_last_undoable_sort_skips_other_kinds_and_undone(tmp_path):
    journal = Journal(tmp_path / "journal.json")
    assert journal.last_undoable_sort() is None
    journal.add("clean", "Очистка системы", "ok")
    first = journal.add("sort", "S1", moves=[{"src": "a", "dst": "b"}])
    assert journal.last_undoable_sort()["id"] == first["id"]
    journal.add("undo", "Отмена", "ok")
    assert journal.last_undoable_sort()["id"] == first["id"]
    first["undone"] = True
    journal.update(first)
    assert journal.last_undoable_sort() is None


def test_all_newest_first_and_clear(tmp_path):
    journal = Journal(tmp_path / "journal.json")
    journal.add("clean", "A")
    journal.add("clean", "B")
    titles = [e["title"] for e in journal.all()]
    assert titles == ["B", "A"]
    journal.clear()
    assert journal.all() == []
    assert json.loads((tmp_path / "journal.json").read_text(encoding="utf-8")) == []


def test_corrupt_journal_recovers(tmp_path):
    path = tmp_path / "journal.json"
    path.write_text("oops", encoding="utf-8")
    journal = Journal(path)
    assert journal.entries == []
    journal.add("clean", "ok")
    assert len(Journal(path).entries) == 1
