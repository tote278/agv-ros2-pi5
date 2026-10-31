import time
import pytest
from totet_command_arbiter.node import CommandArbiter


def test_legacy_driver_boundary_never_counts_as_mux_motion_health():
    n=object.__new__(CommandArbiter)
    n.key=b'T'*32;n.guard_at=time.monotonic();n.graph=lambda:[]
    context={'host_boot_id':'test','source_sha256':'c'*64,'epoch_nonce':'a'*32,'connection_epoch_nonce':'b'*32}
    n.authority_context=context
    n.guard={'commissioning':{'context':context,'commissioned':True,'motion_authorized':True},
             'hardware_verified':True,'latched':False,'blocked':False,'measurement_age_verified':True,
             'command_boundary':{'require_arbiter':False,'owner_fault':False}}
    assert n.health()[0] is False


def binding_health_fixture(context, role='LEGACY_INTERLOCK'):
    """Pure SYNTHETIC_TEST_ONLY health evaluation; never construct a ROS node."""
    n=object.__new__(CommandArbiter)
    n.key=b'T'*32;n.guard_at=time.monotonic();n.graph=lambda:[]
    n.authority_context={k:context.get(k) for k in ('host_boot_id','source_sha256','epoch_nonce','connection_epoch_nonce')}
    n.guard={'commissioning':{'context':context,'commissioned':True,'motion_authorized':True},
             'hardware_verified':True,'latched':False,'blocked':False,'measurement_age_verified':True,
             'command_boundary':{'require_arbiter':True,'owner_fault':False},'ultrasonic_role':role}
    return n


def complete_binding():
    return {'host_boot_id':'65023022-b430-4071-a766-ed9b89f035a5',
            'source_sha256':'a'*64,'epoch_nonce':'b'*32,'connection_epoch_nonce':'c'*32}


@pytest.mark.parametrize('fault',['missing_ids','empty_nonce','wrong_type'])
def test_motion_health_rejects_incomplete_transport_binding(fault):
    context=complete_binding()
    if fault=='missing_ids':context={}
    if fault=='empty_nonce':context['epoch_nonce']=' '
    if fault=='wrong_type':context['source_sha256']=True
    # Both sides match; equality alone must not prove a usable identity.
    assert binding_health_fixture(context).health()[0] is False


def test_motion_health_complete_binding_preserves_legacy_predicates():
    assert binding_health_fixture(complete_binding()).health()[0] is True


def test_motion_health_complete_binding_cannot_unlock_optional_profile():
    assert binding_health_fixture(complete_binding(),'OPTIONAL_TELEMETRY').health()[0] is False
