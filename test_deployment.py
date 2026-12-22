"""Deployment regressions with isolated setup data."""
import json
from unittest.mock import Mock

import deployment
import import_planning
import import_localities

def ready_files(folder, monkeypatch):
    monkeypatch.setattr(deployment, "DATA", folder)
    (folder / "pcbs.csv").write_text("ready", encoding="utf-8")
    (folder / "planning_legend.json").write_text(json.dumps([
        {"text":"Reviewed legend","page":1,"url":"https://example.org",
         "municipality":"Ramallah","plan":"Legend"}
    ]), encoding="utf-8")

def test_rebuild_index_without_official_consent(tmp_path, monkeypatch):
    ready_files(tmp_path,monkeypatch)
    planning = Mock(side_effect=AssertionError("No network allowed"))
    monkeypatch.setattr(import_planning,"import_landuse",planning)
    state = {"official_data":"decline"}
    deployment.prepare_data(state,headless=True,accept_official=False,retry=False)
    assert json.loads((tmp_path / "planning_index.json").read_text())[0]["page"] == 1
    planning.assert_not_called()

def test_resume_only_missing_official_layer(tmp_path, monkeypatch):
    ready_files(tmp_path,monkeypatch)
    (tmp_path / "landuse.geojson").write_text("cached",encoding="utf-8")
    (tmp_path / "planned_roads.geojson").write_text("cached",encoding="utf-8")
    planning, boundaries = Mock(), Mock()
    monkeypatch.setattr(import_planning,"import_landuse",planning)
    monkeypatch.setattr(import_localities,"main",boundaries)
    state = {}
    deployment.prepare_data(state,headless=True,accept_official=True,retry=False)
    assert state["official_data"] == "allow"
    planning.assert_not_called()
    boundaries.assert_called_once_with()

def test_existing_model_digest_fast_path(monkeypatch):
    monkeypatch.setattr(deployment.agent,"URL",deployment.LOCAL + "/v1")
    monkeypatch.setattr(deployment.agent,"MODEL","qwen2.5:3b")
    monkeypatch.setattr(deployment,"local_tags",lambda:[{"name":"qwen2.5:3b","digest":"fixture"}])
    generate = Mock(side_effect=AssertionError("Cached inference was already verified"))
    monkeypatch.setattr(deployment.requests,"post",generate)
    deployment.verify_llm({"inference":{"model":"qwen2.5:3b","digest":"fixture"}},True,False,[])
    generate.assert_not_called()
