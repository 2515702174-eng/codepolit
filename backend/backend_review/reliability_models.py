"""Strict, value-free configuration manifests for reliability comparisons."""
from typing import Literal, Annotated
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

VariableName=Annotated[str,StringConstraints(pattern=r'^[A-Za-z_][A-Za-z0-9_]{0,127}$')]


class Policy(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)


class Step(Policy):
    method: Literal['GET','POST','PUT','PATCH','DELETE','HEAD','OPTIONS','TRACE']
    path: str=Field(pattern=r'^/[^?#]*$',max_length=2048)


class Workflow(Policy):
    workflow: str=Field(min_length=1,max_length=120)
    operations: list[Step]=Field(min_length=1,max_length=100)


class Transition(Policy):
    fromState: str=Field(min_length=1,max_length=80)
    toState: str=Field(min_length=1,max_length=80)


class StateMachine(Policy):
    entity: str=Field(min_length=1,max_length=120)
    states: list[str]=Field(min_length=1,max_length=200)
    initialState: str=Field(min_length=1,max_length=80)
    terminalStates: list[str]=Field(min_length=1,max_length=100)
    transitions: list[Transition]=Field(max_length=500)
    requiredTransitions: list[Transition]=Field(max_length=500)


class DataModel(Policy):
    model: str=Field(min_length=1,max_length=120)
    requiredConstraints: list[str]=Field(max_length=100)
    declaredConstraints: list[str]=Field(max_length=100)
    migrationRequired: bool
    migrationProvided: bool


Guarantee=Literal['atomicWrite','idempotency','concurrencyControl','cacheInvalidation']


class Consistency(Policy):
    operation: str=Field(min_length=1,max_length=120)
    requiredGuarantees: list[Guarantee]=Field(max_length=4)
    declaredGuarantees: list[Guarantee]=Field(max_length=4)


class Recovery(Policy):
    dependency: str=Field(min_length=1,max_length=120)
    timeoutBudgetMs: int=Field(gt=0,le=3600000)
    configuredTimeoutMs: int|None=Field(gt=0,le=3600000)
    maxAllowedRetries: int=Field(ge=0,le=100)
    configuredRetries: int=Field(ge=0,le=100)
    writes: bool
    idempotent: bool
    retryScope: Literal['before_send','any_failure','never']


class AsyncJob(Policy):
    job: str=Field(min_length=1,max_length=120)
    maxAllowedAttempts: int=Field(ge=1,le=100)
    configuredAttempts: int=Field(ge=1,le=100)
    cancellationRequired: bool
    cancellationSupported: bool
    cleanupRequired: bool
    cleanupConfigured: bool
    restartPolicy: Literal['fail','resume','replay']
    idempotent: bool


class Budget(Policy):
    resource: str=Field(min_length=1,max_length=120)
    unit: Literal['requests','bytes','items','milliseconds']
    maxUnits: int=Field(gt=0,le=10**12)
    configuredMaxUnits: int|None=Field(gt=0,le=10**12)
    maxCostMicros: int=Field(ge=0,le=10**12)
    configuredCostCapMicros: int|None=Field(ge=0,le=10**12)


class Environment(Policy):
    service: str=Field(min_length=1,max_length=120)
    requiredVariables: list[VariableName]=Field(max_length=200)
    declaredVariables: list[VariableName]=Field(max_length=200)
    supportedPlatforms: list[Literal['linux','windows','macos']]=Field(max_length=3)
    configuredPlatforms: list[Literal['linux','windows','macos']]=Field(max_length=3)


class SupplyChain(Policy):
    packageManager: Literal['pip','npm','pnpm','yarn','uv','go','cargo','composer']
    lockfileRequired: bool
    lockfileProvided: bool
    integrityCheckRequired: bool
    integrityCheckConfigured: bool


class Deployment(Policy):
    deployment: str=Field(min_length=1,max_length=120)
    nonRootRequired: bool
    runAsRoot: bool
    persistenceRequired: bool
    persistenceConfigured: bool
    backupRequired: bool
    backupConfigured: bool
    rollbackRequired: bool
    rollbackConfigured: bool


class Observability(Policy):
    service: str=Field(min_length=1,max_length=120)
    requiredEventFields: list[str]=Field(max_length=100)
    configuredEventFields: list[str]=Field(max_length=100)
    forbiddenLogFields: list[str]=Field(max_length=100)
    configuredLogFields: list[str]=Field(max_length=100)
    retentionLimitDays: int=Field(ge=1,le=3650)
    configuredRetentionDays: int|None=Field(ge=1,le=3650)


class Regression(Policy):
    change: str=Field(min_length=1,max_length=120)
    affectedAreas: list[str]=Field(min_length=1,max_length=100)
    regressionAreas: list[str]=Field(max_length=100)
    requiredTestKinds: list[str]=Field(max_length=100)
    configuredTestKinds: list[str]=Field(max_length=100)
