"""Persisted Nav2 YAML invariants; no runtime parameter writes."""
from pathlib import Path
import yaml


def test_local_global_inflation_and_collision_layers_preserved():
    root=Path(__file__).resolve().parents[2]
    config=yaml.safe_load((root/'src/pi_esp32_bridge/config/nav2_conservative.yaml').read_text())
    assert (root/'src/pi_esp32_bridge/config/nav2_conservative.yaml').read_text().count('inflation_radius: 0.15')==2
    for name in ('local_costmap','global_costmap'):
        p=config[name][name]['ros__parameters']
        assert p['inflation_layer']['inflation_radius']==.15
        assert p['inflation_layer']['cost_scaling_factor']==4.
        assert p['footprint_padding']==.02
        assert p['footprint']=='[[0.07, 0.13], [0.07, -0.13], [-0.07, -0.13], [-0.07, 0.13]]'
        assert p['obstacle_layer']['enabled'] and p['inflation_layer'].get('enabled',True)
        assert 'obstacle_layer' in p['plugins'] and 'inflation_layer' in p['plugins']
        scan=p['obstacle_layer']['scan']
        assert scan['marking'] and scan['clearing']
    assert config['velocity_smoother']['ros__parameters']['feedback']=='OPEN_LOOP'
