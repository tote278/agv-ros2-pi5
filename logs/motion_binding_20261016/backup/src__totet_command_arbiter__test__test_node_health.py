import time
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
