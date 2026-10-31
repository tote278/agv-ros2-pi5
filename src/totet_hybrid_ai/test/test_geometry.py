"""Hand-derived body-frame fixtures, never published into ROS production."""
import importlib
import importlib.util
import math
import numpy as np
import pytest


def core():
    assert importlib.util.find_spec('totet_hybrid_ai.geometry'), 'Geometry adapter not implemented'
    return importlib.import_module('totet_hybrid_ai.geometry')


def test_scan_adapter_exists():
    assert importlib.util.find_spec('totet_hybrid_ai'), 'Shadow package not implemented'


def test_yaw_pi_applied_once():
    m = core()
    result = m.scan_features([.319, 1.], -math.pi, math.pi/2, .05, 4, math.pi)
    np.testing.assert_allclose(result['points'][0], [.319, 0], atol=1e-8)
    assert result['features'].shape == (2, 144)
    assert result['coverage'] == pytest.approx(2/144)


def test_invalid_beams_keep_unknown_mask():
    result = core().scan_features([math.inf, math.nan, -1, 0, .01, 5, .2],
                                 -1., .1, .05, 4, 0)
    assert len(result['points']) == 1
    assert np.count_nonzero(result['features'][1]) == 1
    assert np.isfinite(result['features']).all()


@pytest.mark.parametrize('args', [([], 0, .1, .05, 4, 0),
    ([1], 0, 0, .05, 4, 0), ([1], 0, .1, 4, .05, 0),
    ([1], math.nan, .1, .05, 4, 0), ([1], 0, .1, .05, 4, None)])
def test_invalid_scan_metadata_rejected(args):
    with pytest.raises(ValueError): core().scan_features(*args)


def test_duplicate_bins_choose_nearest_return():
    r = core().scan_features([1., .3], 0., 1e-5, .05, 4, 0)
    assert np.count_nonzero(r['features'][1]) == 1
    assert r['features'][0, 72] == pytest.approx(.075)


def test_unknown_scan_cannot_report_clear():
    r = core().geometry_risk(np.array([[3., 0.]]), .2)
    assert r['state'] == 'UNKNOWN'
    assert r['provenance'] == 'ALGORITHMIC_BASELINE'
    assert r['confidence'] is None


def test_observed_danger_not_hidden_by_unknown_coverage():
    r = core().geometry_risk(np.array([[.11, 0.]]), .2)
    assert r['state'] == 'DANGER'
    assert r['min_clearance_m'] == pytest.approx(.02)
    assert r['motion_permission'] is False


def test_full_scan_distant_returns_low_observed_risk_not_safety_permission():
    r = core().geometry_risk(np.array([[2., 0.], [-2., 0.]]), 1.)
    assert r['state'] == 'LOW_OBSERVED_RISK'
    assert r['motion_permission'] is False


def test_translation_not_assumed_centered():
    r = core().scan_features([1.], 0, .1, .05, 4, 0, (.2, -.1))
    np.testing.assert_allclose(r['points'][0], [1.2, -.1])
