import copy
import json

from voidtools.config import DEFAULTS, Config


def test_defaults_created(tmp_path):
    cfg = Config(tmp_path / "settings.json")
    assert cfg.get("auto_sort_minutes") == DEFAULTS["auto_sort_minutes"]
    assert cfg.path.exists()


def test_save_and_reload(tmp_path):
    path = tmp_path / "settings.json"
    cfg = Config(path)
    cfg.set("sort_by_date", True)
    cfg.set("auto_sort_minutes", 45)
    cfg.save()
    again = Config(path)
    assert again.get("sort_by_date") is True
    assert again.get("auto_sort_minutes") == 45


def test_out_of_range_values_clamped_on_load(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"auto_sort_minutes": 99999, "temp_min_age_hours": 0}), encoding="utf-8")
    cfg = Config(path)
    assert cfg.get("auto_sort_minutes") == 1440
    assert cfg.get("temp_min_age_hours") == 1


def test_corrupt_file_is_backed_up(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text("{not valid json", encoding="utf-8")
    cfg = Config(path)
    assert cfg.get("auto_sort_minutes") == DEFAULTS["auto_sort_minutes"]
    assert (tmp_path / "settings.corrupt.json").exists()


def test_unknown_keys_and_wrong_types_ignored(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({
        "unknown": 1,
        "sort_by_date": "yes",
        "auto_sort_minutes": "30",
        "downloads_dir": 42,
        "confirm_before_clean": False,
    }), encoding="utf-8")
    cfg = Config(path)
    assert "unknown" not in cfg.data
    assert cfg.get("sort_by_date") is False
    assert cfg.get("auto_sort_minutes") == DEFAULTS["auto_sort_minutes"]
    assert cfg.get("downloads_dir") == ""
    assert cfg.get("confirm_before_clean") is False


def test_update_and_reset(tmp_path):
    cfg = Config(tmp_path / "settings.json")
    cfg.update({"sort_by_date": True, "content_detection": True})
    assert cfg.get("sort_by_date") is True
    cfg.reset()
    assert cfg.data == copy.deepcopy(DEFAULTS)
