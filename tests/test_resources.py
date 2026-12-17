from importlib.resources import files

import pytest

from saxs_toolbox.b21.reduce import DEFAULT_CONSTANTS, PIPELINE

yaml = pytest.importorskip("yaml")

PACKAGE = files("saxs_toolbox")


def test_pipeline_is_packaged():
    resource = PACKAGE / "pipelines" / PIPELINE
    assert resource.is_file()
    pipeline = yaml.safe_load(resource.read_text())
    assert isinstance(pipeline, dict)
    assert pipeline["name"].startswith("B21 DAWN cross-check")
    assert "steps" in pipeline


def test_default_constants_are_packaged():
    resource = PACKAGE / "config" / DEFAULT_CONSTANTS
    assert resource.is_file()
    constants = yaml.safe_load(resource.read_text())
    factor = constants["dawn"]["absolute_intensity_factor"]
    assert factor["value"] == 174.21121487575917
    assert factor["units"] == "dimensionless"
