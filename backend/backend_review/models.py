from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from .catalog import AVAILABLE
from .reliability_models import Workflow, StateMachine, DataModel, Consistency, Recovery, AsyncJob, Budget, Environment, SupplyChain, Deployment, Observability, Regression


class MaterialModel(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)


class Operation(MaterialModel):
    method: Literal['GET','POST','PUT','PATCH','DELETE','HEAD','OPTIONS','TRACE']
    path: str = Field(pattern=r'^/[^?#]*$', max_length=2048)


class AuthPolicy(Operation):
    protected: bool


class AccessPolicy(Operation):
    allowedRoles: list[str] = Field(max_length=100)
    configuredRoles: list[str] = Field(max_length=100)
    ownershipRequired: bool
    ownershipEnforced: bool
    tenantRequired: bool
    tenantEnforced: bool


class FieldPolicy(Operation):
    direction: Literal['request','response']
    allowedFields: list[str] = Field(max_length=500)


class StoragePolicy(MaterialModel):
    resource: str = Field(min_length=1,max_length=120)
    expectedVisibility: Literal['public','private']
    configuredVisibility: Literal['public','private']
    anonymousWriteAllowed: bool
    anonymousWriteConfigured: bool


class InputPolicy(Operation):
    maxAllowedBytes: int = Field(gt=0,le=1073741824)
    configuredMaxBytes: int | None = Field(gt=0,le=1073741824)
    allowedOrigins: list[str] = Field(max_length=100)
    configuredOrigins: list[str] = Field(max_length=100)


class CallbackPolicy(Operation):
    signatureRequired: bool
    signatureVerified: bool
    replayProtectionRequired: bool
    replayProtectionEnabled: bool
    idempotencyRequired: bool
    idempotencyEnabled: bool


class AgentPolicy(MaterialModel):
    agentId: str = Field(min_length=1,max_length=120)
    allowedTools: list[str] = Field(max_length=100)
    grantedTools: list[str] = Field(max_length=100)
    isolationRequired: bool
    externalContentIsolated: bool
    approvalRequired: bool
    approvalEnforced: bool


class Materials(MaterialModel):
    workflows: list[Workflow] = Field(default_factory=list,max_length=500)
    stateMachines: list[StateMachine] = Field(default_factory=list,max_length=500)
    dataModels: list[DataModel] = Field(default_factory=list,max_length=500)
    consistencyPolicies: list[Consistency] = Field(default_factory=list,max_length=500)
    recoveryPolicies: list[Recovery] = Field(default_factory=list,max_length=500)
    asyncJobs: list[AsyncJob] = Field(default_factory=list,max_length=500)
    resourceBudgets: list[Budget] = Field(default_factory=list,max_length=500)
    environmentPolicies: list[Environment] = Field(default_factory=list,max_length=500)
    supplyChainPolicies: list[SupplyChain] = Field(default_factory=list,max_length=500)
    deploymentPolicies: list[Deployment] = Field(default_factory=list,max_length=500)
    observabilityPolicies: list[Observability] = Field(default_factory=list,max_length=500)
    regressionPolicies: list[Regression] = Field(default_factory=list,max_length=500)
    frontendCalls: list[Operation] = Field(default_factory=list,max_length=500)
    authPolicies: list[AuthPolicy] = Field(default_factory=list,max_length=500)
    accessPolicies: list[AccessPolicy] = Field(default_factory=list,max_length=500)
    fieldPolicies: list[FieldPolicy] = Field(default_factory=list,max_length=500)
    storagePolicies: list[StoragePolicy] = Field(default_factory=list,max_length=500)
    inputPolicies: list[InputPolicy] = Field(default_factory=list,max_length=500)
    callbackPolicies: list[CallbackPolicy] = Field(default_factory=list,max_length=500)
    agentPolicies: list[AgentPolicy] = Field(default_factory=list,max_length=500)


class ReviewInput(BaseModel):
    model_config = ConfigDict(extra='forbid', populate_by_name=False)
    project_id: str = Field(alias='projectId', min_length=1, max_length=32)
    input_mode: Literal['contract'] = Field(default='contract', alias='inputMode')
    review_group: Literal['API_SECURITY','DATA_RELIABILITY']|None = Field(default=None,alias='reviewGroup')
    openapi: dict|None = None
    business_notes: str = Field(default='', alias='businessNotes', max_length=10000)
    materials: Materials = Field(default_factory=Materials)
    checks: list[str] = Field(default_factory=lambda:[AVAILABLE], min_length=1, max_length=21)

    @field_validator('checks')
    @classmethod
    def available_checks(cls,values):
        from .catalog import ALL_RULES
        allowed={AVAILABLE,*[r['ruleId'] for r in ALL_RULES]}
        if len(values)!=len(set(values)) or any(v not in allowed for v in values):
            raise ValueError('unsupported_or_duplicate_check')
        return values

    @model_validator(mode='after')
    def consistent_group(self):
        from .catalog import ALL_RULES
        groups={'API_SECURITY' if r['domainId'].startswith('A') else 'DATA_RELIABILITY' for r in ALL_RULES if r['ruleId'] in self.checks}
        if len(groups)>1 or (self.review_group and groups and self.review_group not in groups):
            raise ValueError('mixed_review_groups')
        self.review_group=self.review_group or next(iter(groups),'API_SECURITY')
        if self.review_group=='API_SECURITY' and self.openapi is None:
            raise ValueError('openapi_required_for_api_security')
        return self
