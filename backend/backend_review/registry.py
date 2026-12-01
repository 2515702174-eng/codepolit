"""Execution extension point: offline runners receive material and checkpoint.

checkpoint enforces cancellation/budget. Runtime/source runners are deliberately
absent; future network executors must use a separately controlled boundary.
"""
from .adapters import read_contract
from .catalog import AVAILABLE


def read_material(material,checkpoint):
    if material['openapi'] is None:return dict(ruleId=AVAILABLE,outcome='not_tested',reasonCode='missing_material',missingMaterials=['openapi']),{}
    parsed=read_contract(material['openapi'],checkpoint)
    parsed.update(limitations=material['limitations'],referenceCount=material['referenceCount'])
    return dict(ruleId=AVAILABLE,outcome='pass',reasonCode='structure_read',
                evidence={'operationCount':len(parsed['operations'])}),parsed


RUNNERS={AVAILABLE:read_material}
from .static_rules import register
RUNNERS.update(register())
from .reliability_rules import register as register_reliability
RUNNERS.update(register_reliability())
