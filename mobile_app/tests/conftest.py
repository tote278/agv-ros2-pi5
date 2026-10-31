import sys
import copy
from pathlib import Path
import pytest


BACKEND = Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))


@pytest.fixture(autouse=True)
def isolated_operator_settings(monkeypatch):
    """Never use an operator's configured PIN or live enablement in unit tests."""
    import agv_mobile_api as api
    original = api.load_control_config
    def config():
        value = copy.deepcopy(original())
        value['safety']['live_commands_enabled'] = False
        return value
    monkeypatch.setattr(api, 'load_control_config', config)
    monkeypatch.setattr(api.ControlAuth, '_stored_pin', lambda self: None)
    monkeypatch.delenv('AGV_CONTROL_PIN', raising=False)
