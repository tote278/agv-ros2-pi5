"""Focused MOCK-only issuer/core integration. No key/token files or live actions."""
import copy

import pytest

from test_commissioning_authorization import gate, KEY
from test_commissioning_operator_approval import module, review


def bound_review(review, gate):
    document, _, root = review
    authorization, _, wall = gate
    document['context'] = authorization.context()
    for name, item in document['artifacts'].items():
        if item['provenance'] == 'CURRENT_BOOT_PHYSICAL':
            key = 'connection_epoch_nonce' if name in ('current_boot_readback', 'current_geometry') else 'epoch_nonce'
            item['epoch_nonce'] = document['context'][key]
    return document, root, authorization, wall[0]


def test_mock_issuer_core_two_scopes_and_wrong_commission_digest(module, review, gate):
    document, root, authorization, now = bound_review(review, gate)
    payload = module.review_payload(document, authorization.context(), root,
                                    scope='ULTRASONIC_COMMISSIONING', now=now)
    receipt = module.sign_payload(payload, KEY)
    assert authorization.accept(receipt, scope='ULTRASONIC_COMMISSIONING', stationary=True)
    assert not authorization.motion_authorized
    document['operator']['scope'] = 'MOTION_TEST'
    document['commissioning_token_sha256'] = 'e'*64
    wrong = module.review_payload(document, authorization.context(), root, scope='MOTION_TEST', now=now)
    assert not authorization.accept(module.sign_payload(wrong, KEY), scope='MOTION_TEST', stationary=True)
    document['commissioning_token_sha256'] = authorization.commissioning_digest
    correct = module.review_payload(document, authorization.context(), root, scope='MOTION_TEST', now=now)
    assert authorization.accept(module.sign_payload(correct, KEY), scope='MOTION_TEST', stationary=True)


@pytest.mark.parametrize('key', ['connection_epoch_nonce', 'epoch_nonce'])
def test_mock_issuer_rejects_changed_current_epoch(module, review, gate, key):
    document, root, authorization, now = bound_review(review, gate)
    changed = copy.deepcopy(authorization.context())
    changed[key] = 'MOCK_DIFFERENT_EPOCH'
    with pytest.raises(ValueError):
        module.review_payload(document, changed, root, scope='ULTRASONIC_COMMISSIONING', now=now)


def test_mock_issuer_rejects_current_geometry_symlink(module, review, gate):
    document, root, authorization, now = bound_review(review, gate)
    alias = root/'MOCK_geometry_symlink.bin'
    alias.symlink_to(document['artifacts']['current_geometry']['path'])
    document['artifacts']['current_geometry']['path'] = alias.name
    with pytest.raises(ValueError):
        module.review_payload(document, authorization.context(), root, scope='ULTRASONIC_COMMISSIONING', now=now)
