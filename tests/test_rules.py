from voidtools.rules import DEFAULT_RULES, RulesManager


def test_defaults_created_and_saved(tmp_path):
    path = tmp_path / "rules.json"
    manager = RulesManager(path)
    assert "Images" in manager.all()
    assert path.exists()
    assert manager.get("PDF_Other")["is_default_pdf"] is True


def test_add_edit_remove(tmp_path):
    manager = RulesManager(tmp_path / "rules.json")
    manager.set_rule("Design", {"folder": "Design", "extensions": [".psd", ".ai"], "name_contains": [], "regex": []})
    assert manager.get("Design")["extensions"] == [".psd", ".ai"]
    manager.set_rule("Design", {"folder": "Design/Assets", "extensions": [".psd"], "name_contains": [], "regex": []})
    assert manager.get("Design")["folder"] == "Design/Assets"
    assert manager.remove("Design") is True
    assert manager.get("Design") is None
    assert manager.remove("Design") is False
    assert "Design" not in RulesManager(tmp_path / "rules.json").all()


def test_reset_restores_defaults(tmp_path):
    manager = RulesManager(tmp_path / "rules.json")
    manager.remove("Images")
    manager.reset()
    assert manager.all() == DEFAULT_RULES


def test_corrupt_file_recovers(tmp_path):
    path = tmp_path / "rules.json"
    path.write_text("{broken", encoding="utf-8")
    manager = RulesManager(path)
    assert manager.all() == DEFAULT_RULES
    assert (tmp_path / "rules.corrupt.json").exists()


def test_dict_order_preserved(tmp_path):
    path = tmp_path / "rules.json"
    RulesManager(path)
    raw = __import__("json").loads(path.read_text(encoding="utf-8"))
    assert list(raw.keys()) == list(DEFAULT_RULES.keys())
