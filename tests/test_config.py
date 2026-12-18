"""Tests for non-secret config persistence."""

from __future__ import annotations

import json

from intervalssync.gui import config as config_module


def test_defaults():
    cfg = config_module.AppConfig()
    assert cfg.enable_igpsport is True
    assert cfg.igp_region == "international"
    assert cfg.enable_bryton is False
    assert cfg.bryton_region == "international"
    assert cfg.delete_after_upload is True
    assert cfg.force_resync is False
    assert cfg.activity_type == ""  # "" = leave the uploaded sport untouched
    assert cfg.max_activities == 5
    assert cfg.upload_dropbox is False
    assert cfg.dropbox_folder == "/intervalssync-fit"
    assert cfg.dropbox_date_filenames is True
    assert cfg.uploaded_workouts == {}
    assert cfg.uploaded_activities == {}
    assert cfg.uploaded_bryton_workouts == {}
    assert cfg.workout_days_ahead == 1
    assert cfg.lifetime_activities_uploaded == 0
    assert cfg.lifetime_workouts_uploaded == 0
    assert cfg.celebrated_milestones == []
    assert cfg.stats_seeded is False
    assert config_module.total_uploads(cfg) == 0
    assert config_module.any_source_enabled(cfg) is True


def test_save_and_load_roundtrip(tmp_path, monkeypatch):
    # Redirect the config file into a temp dir so the real one is untouched.
    path = tmp_path / "config.json"
    monkeypatch.setattr(config_module, "CONFIG_DIR", tmp_path)
    monkeypatch.setattr(config_module, "CONFIG_PATH", path)

    cfg = config_module.AppConfig(
        igp_user="me@example.com",
        max_activities=3,
        activity_type="GravelRide",
        delete_after_upload=False,
        upload_dropbox=True,
        dropbox_folder="/rides",
        dropbox_date_filenames=False,
        uploaded_activities={"123": "existing-activity"},
    )
    config_module.save(cfg)
    assert path.exists()

    loaded = config_module.load()
    assert loaded.igp_user == "me@example.com"
    assert loaded.max_activities == 3
    assert loaded.activity_type == "GravelRide"
    assert loaded.delete_after_upload is False
    assert loaded.upload_dropbox is True
    assert loaded.dropbox_folder == "/rides"
    assert loaded.dropbox_date_filenames is False
    assert loaded.uploaded_activities == {"123": "existing-activity"}


def test_load_ignores_unknown_keys(tmp_path, monkeypatch):
    path = tmp_path / "config.json"
    path.write_text('{"igp_user": "x@y.com", "obsolete_key": 1}', encoding="utf-8")
    monkeypatch.setattr(config_module, "CONFIG_DIR", tmp_path)
    monkeypatch.setattr(config_module, "CONFIG_PATH", path)

    loaded = config_module.load()
    assert loaded.igp_user == "x@y.com"
    assert not hasattr(loaded, "obsolete_key")


def test_legacy_full_config_keeps_bryton_dropbox_and_sync_fields(
    tmp_path, monkeypatch
):
    path = tmp_path / "config.json"
    legacy = {
        "enable_igpsport": True,
        "enable_bryton": True,
        "igp_user": "igp@example.com",
        "igp_region": "china",
        "bryton_user": "bryton@example.com",
        "bryton_region": "china",
        "max_activities": 12,
        "download_dir": "/legacy/downloads",
        "delete_after_upload": False,
        "force_resync": True,
        "activity_type": "GravelRide",
        "save_to_downloads": True,
        "step_list_activities": False,
        "step_get_download_url": False,
        "step_download_fit": True,
        "step_upload_intervals": False,
        "upload_dropbox": True,
        "dropbox_folder": "/legacy-fit",
        "dropbox_date_filenames": False,
        "uploaded_activities": {"123": "activity-1"},
        "uploaded_workouts": {"event-1": 101},
        "uploaded_bryton_workouts": {"event-2": "file-a"},
        "workout_days_ahead": 4,
        "profile_sync_declined_fingerprint": "legacy-fingerprint",
        "profile_sync_check_on_launch": False,
        "lifetime_activities_uploaded": 7,
        "lifetime_workouts_uploaded": 2,
        "celebrated_milestones": [5],
        "stats_seeded": True,
    }
    path.write_text(json.dumps(legacy), encoding="utf-8")
    monkeypatch.setattr(config_module, "CONFIG_DIR", tmp_path)
    monkeypatch.setattr(config_module, "CONFIG_PATH", path)

    loaded = config_module.load()

    for key, expected in legacy.items():
        assert getattr(loaded, key) == expected, key
    # Saving the loaded object must not drop or rename those fields.
    config_module.save(loaded)
    assert json.loads(path.read_text(encoding="utf-8")) == legacy


def test_save_and_load_bryton_flags(tmp_path, monkeypatch):
    path = tmp_path / "config.json"
    monkeypatch.setattr(config_module, "CONFIG_DIR", tmp_path)
    monkeypatch.setattr(config_module, "CONFIG_PATH", path)

    cfg = config_module.AppConfig(
        enable_igpsport=False,
        enable_bryton=True,
        bryton_user="rider@example.com",
        bryton_region="china",
    )
    config_module.save(cfg)

    loaded = config_module.load()
    assert loaded.enable_igpsport is False
    assert loaded.enable_bryton is True
    assert loaded.bryton_user == "rider@example.com"
    assert loaded.bryton_region == "china"
    assert "activity_source" not in json.loads(path.read_text(encoding="utf-8"))


def test_load_migrates_activity_source_bryton(tmp_path, monkeypatch):
    path = tmp_path / "config.json"
    path.write_text(
        '{"activity_source": "bryton", "bryton_user": "a@b.com"}',
        encoding="utf-8",
    )
    monkeypatch.setattr(config_module, "CONFIG_DIR", tmp_path)
    monkeypatch.setattr(config_module, "CONFIG_PATH", path)

    loaded = config_module.load()
    assert loaded.enable_bryton is True
    assert loaded.enable_igpsport is False
    assert loaded.bryton_user == "a@b.com"


def test_load_migrates_activity_source_igpsport(tmp_path, monkeypatch):
    path = tmp_path / "config.json"
    path.write_text('{"activity_source": "igpsport", "igp_user": "u@x.com"}', encoding="utf-8")
    monkeypatch.setattr(config_module, "CONFIG_DIR", tmp_path)
    monkeypatch.setattr(config_module, "CONFIG_PATH", path)

    loaded = config_module.load()
    assert loaded.enable_igpsport is True
    assert loaded.enable_bryton is False
    assert loaded.igp_user == "u@x.com"


def test_load_seeds_workout_stats_from_maps(tmp_path, monkeypatch):
    path = tmp_path / "config.json"
    path.write_text(
        json.dumps(
            {
                "uploaded_workouts": {"evt1": 101, "evt2": 102},
                "uploaded_bryton_workouts": {"evt3": "file-a"},
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(config_module, "CONFIG_DIR", tmp_path)
    monkeypatch.setattr(config_module, "CONFIG_PATH", path)

    loaded = config_module.load()
    assert loaded.lifetime_workouts_uploaded == 3
    assert loaded.lifetime_activities_uploaded == 0
    assert loaded.stats_seeded is True
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved["lifetime_workouts_uploaded"] == 3
    assert saved["stats_seeded"] is True


def test_save_and_load_lifetime_stats(tmp_path, monkeypatch):
    path = tmp_path / "config.json"
    monkeypatch.setattr(config_module, "CONFIG_DIR", tmp_path)
    monkeypatch.setattr(config_module, "CONFIG_PATH", path)

    cfg = config_module.AppConfig(
        lifetime_activities_uploaded=42,
        lifetime_workouts_uploaded=8,
        celebrated_milestones=[1, 5, 10],
        stats_seeded=True,
    )
    config_module.save(cfg)

    loaded = config_module.load()
    assert loaded.lifetime_activities_uploaded == 42
    assert loaded.lifetime_workouts_uploaded == 8
    assert loaded.celebrated_milestones == [1, 5, 10]
    assert loaded.stats_seeded is True
    assert config_module.total_uploads(loaded) == 50


def test_save_and_load_igp_region(tmp_path, monkeypatch):
    path = tmp_path / "config.json"
    monkeypatch.setattr(config_module, "CONFIG_DIR", tmp_path)
    monkeypatch.setattr(config_module, "CONFIG_PATH", path)

    cfg = config_module.AppConfig(igp_user="13800000000", igp_region="china")
    config_module.save(cfg)

    loaded = config_module.load()
    assert loaded.igp_region == "china"
    assert loaded.igp_user == "13800000000"
