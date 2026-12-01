"""Offline, deterministic reliability manifest comparisons."""
from functools import partial
from .catalog import DOMAINS, RULESET_VERSION
from .reliability_catalog import RELIABILITY_RULES


def compare(rule,material,checkpoint):
    rows=material.get('materials',{}).get(rule['materialKey'],[])
    category=next(c for i,t,c in DOMAINS if i==rule['domainId'])
    result=dict(ruleId=rule['ruleId'],domainId=rule['domainId'],reviewGroup='DATA_RELIABILITY',
                category=category,ruleVersion=RULESET_VERSION,scope='submitted_materials_only',findings=[])
    if not rows:return dict(result,outcome='not_tested',reasonCode='missing_material',missingMaterials=[rule['materialKey']]),{}
    if rule['domainId']=='B1' and material.get('openapi') is None:
        return dict(result,outcome='not_tested',reasonCode='missing_material',missingMaterials=['openapi']),{}
    evidence=[];unknown=[]
    def mismatch(index,code,**details):evidence.append(dict(materialIndex=index,reasonCode=code,**details))
    def missing(index,expected,actual,code):
        absent=sorted(set(expected)-set(actual))
        if absent:mismatch(index,code,missing=absent)
    def needed(index,row,pairs):
        for requirement,configured,code in pairs:
            if row[requirement] and not row[configured]:mismatch(index,code)
    for index,row in enumerate(rows):
        checkpoint();domain=rule['domainId']
        if domain=='B1':
            for operation in row['operations']:
                checkpoint()
                item=material['openapi']['paths'].get(operation['path'],{}).get(operation['method'].lower())
                if item is None:
                    if material.get('referenceCount'):unknown.append(dict(materialIndex=index,reasonCode='unresolved_contract_reference'))
                    else:mismatch(index,'workflow_operation_missing',method=operation['method'],pathTemplate=operation['path'])
                elif item.get('unsupported'):unknown.append(dict(materialIndex=index,reasonCode='unsupported_operation_reference'))
        elif domain=='B2':
            states=set(row['states']);initial=row['initialState'];terminal=set(row['terminalStates'])
            if len(states)!=len(row['states']):mismatch(index,'duplicate_states')
            if initial not in states:mismatch(index,'initial_state_undefined')
            missing(index,terminal,states,'terminal_state_undefined')
            edges={(t['fromState'],t['toState']) for t in row['transitions']}
            for start,end in edges:
                checkpoint()
                if start not in states or end not in states:mismatch(index,'transition_state_undefined',fromState=start,toState=end)
            for transition in row['requiredTransitions']:
                checkpoint()
                if (transition['fromState'],transition['toState']) not in edges:mismatch(index,'required_transition_missing',**transition)
            reached={initial} if initial in states else set();pending=list(reached)
            adjacency={state:[] for state in states}
            for start,end in edges:
                if start in states and end in states:adjacency[start].append(end)
            while pending:
                checkpoint()
                for end in adjacency[pending.pop()]:
                    if end not in reached:reached.add(end);pending.append(end)
            missing(index,terminal & states,reached,'terminal_state_unreachable')
        elif domain=='B3':
            missing(index,row['requiredConstraints'],row['declaredConstraints'],'model_constraints_missing')
            needed(index,row,[('migrationRequired','migrationProvided','migration_not_declared')])
        elif domain=='B4':missing(index,row['requiredGuarantees'],row['declaredGuarantees'],'consistency_guarantees_missing')
        elif domain=='B5':
            if row['configuredTimeoutMs'] is None or row['configuredTimeoutMs']>row['timeoutBudgetMs']:mismatch(index,'timeout_exceeds_budget')
            if row['configuredRetries']>row['maxAllowedRetries']:mismatch(index,'retries_exceed_budget')
            if row['configuredRetries'] and row['retryScope']=='any_failure' and row['writes'] and not row['idempotent']:mismatch(index,'non_idempotent_write_retry')
            if row['configuredRetries'] and row['retryScope']=='never':mismatch(index,'retry_scope_conflict')
        elif domain=='B6':
            if row['configuredAttempts']>row['maxAllowedAttempts']:mismatch(index,'job_attempts_exceed_budget')
            needed(index,row,[('cancellationRequired','cancellationSupported','job_cancellation_missing'),('cleanupRequired','cleanupConfigured','job_cleanup_missing')])
            if row['restartPolicy']=='replay' and not row['idempotent']:mismatch(index,'non_idempotent_job_replay')
        elif domain=='B7':
            for expected,actual,code in [('maxUnits','configuredMaxUnits','resource_quota_exceeds_budget'),('maxCostMicros','configuredCostCapMicros','cost_cap_exceeds_budget')]:
                if row[actual] is None or row[actual]>row[expected]:mismatch(index,code,unit=row['unit'] if expected=='maxUnits' else 'micros')
        elif domain=='B8':
            missing(index,row['requiredVariables'],row['declaredVariables'],'environment_variable_names_missing')
            missing(index,row['supportedPlatforms'],row['configuredPlatforms'],'platform_support_missing')
        elif domain=='B9':needed(index,row,[('lockfileRequired','lockfileProvided','lockfile_not_declared'),('integrityCheckRequired','integrityCheckConfigured','integrity_check_missing')])
        elif domain=='B10':
            if row['nonRootRequired'] and row['runAsRoot']:mismatch(index,'root_execution_conflicts_policy')
            needed(index,row,[('persistenceRequired','persistenceConfigured','persistence_missing'),('backupRequired','backupConfigured','backup_missing'),('rollbackRequired','rollbackConfigured','rollback_missing')])
        elif domain=='B11':
            missing(index,row['requiredEventFields'],row['configuredEventFields'],'audit_event_fields_missing')
            forbidden=sorted(set(row['forbiddenLogFields']) & set(row['configuredLogFields']))
            if forbidden:mismatch(index,'forbidden_fields_in_logging_config',fields=forbidden)
            if row['configuredRetentionDays'] is None or row['configuredRetentionDays']>row['retentionLimitDays']:mismatch(index,'log_retention_exceeds_limit')
        elif domain=='B12':
            missing(index,row['affectedAreas'],row['regressionAreas'],'affected_areas_without_regression')
            missing(index,row['requiredTestKinds'],row['configuredTestKinds'],'required_test_kinds_missing')
    outcome='fail' if evidence else 'inconclusive' if unknown else 'pass'
    if evidence:
        result['findings']=[dict(ruleId=rule['ruleId'],domainId=rule['domainId'],reviewGroup='DATA_RELIABILITY',category=category,
            ruleVersion=RULESET_VERSION,schemaVersion='1.2',title=rule['title']+'：材料存在不一致',severity='info',reliability='needs_review',
            scope='submitted_materials_only',evidence=evidence,limitation='仅核对提交的声明与配置摘要；未执行被测系统，不能证明实际可靠性或故障恢复能力。')]
    return dict(result,outcome=outcome,reasonCode='material_mismatch' if evidence else 'partial_support' if unknown else 'material_consistent',
                evidence=evidence,limitations=unknown,checkedMaterials=len(rows)),{}


def register():return {rule['ruleId']:partial(compare,rule) for rule in RELIABILITY_RULES}
