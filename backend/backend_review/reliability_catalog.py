"""One concrete static comparison per reliability domain; no runtime claims."""
RELIABILITY_RULES=[
    dict(ruleId='BE-B1-WORKFLOW-001',domainId='B1',title='工作流接口引用闭环',materialKey='workflows',description='对照工作流步骤与契约中的方法和路径；不执行端到端流程。'),
    dict(ruleId='BE-B2-STATES-001',domainId='B2',title='状态机声明一致性',materialKey='stateMachines',description='检查状态定义、必需迁移与终态可达性；不推断未提供的业务约束。'),
    dict(ruleId='BE-B3-MODEL-001',domainId='B3',title='约束与迁移声明对照',materialKey='dataModels',description='对照必需约束及迁移材料声明；不连接数据库或执行迁移。'),
    dict(ruleId='BE-B4-CONSISTENCY-001',domainId='B4',title='事务与一致性保障声明',materialKey='consistencyPolicies',description='对照原子写、幂等、并发控制及缓存失效要求；不发起并发写入。'),
    dict(ruleId='BE-B5-RECOVERY-001',domainId='B5',title='超时与重试配置边界',materialKey='recoveryPolicies',description='核对超时预算、重试上限及非幂等写的重试范围；不注入故障。'),
    dict(ruleId='BE-B6-JOBS-001',domainId='B6',title='异步任务与资源策略',materialKey='asyncJobs',description='核对尝试次数、取消、清理及重启重放策略；不执行任务。'),
    dict(ruleId='BE-B7-BUDGET-001',domainId='B7',title='资源与成本预算对照',materialKey='resourceBudgets',description='比较资源配额与单任务成本上限；不做性能测量或估算真实账单。'),
    dict(ruleId='BE-B8-ENVIRONMENT-001',domainId='B8',title='变量名与平台声明对照',materialKey='environmentPolicies',description='只比较变量名及支持平台；不读取环境文件或配置值。'),
    dict(ruleId='BE-B9-SUPPLY-001',domainId='B9',title='锁文件与安装校验声明',materialKey='supplyChainPolicies',description='对照锁文件与完整性校验要求；不安装依赖或查询漏洞情报。'),
    dict(ruleId='BE-B10-DEPLOYMENT-001',domainId='B10',title='部署、备份与回滚策略',materialKey='deploymentPolicies',description='对照非 root、持久化、备份与回滚声明；不构建或运行容器。'),
    dict(ruleId='BE-B11-OBSERVABILITY-001',domainId='B11',title='审计字段与日志保留策略',materialKey='observabilityPolicies',description='核对事件字段、禁止记录字段与保留期；不读取真实日志或身份值。'),
    dict(ruleId='BE-B12-REGRESSION-001',domainId='B12',title='变更回归覆盖声明',materialKey='regressionPolicies',description='对照受影响领域与配置的回归范围及测试类型；不声称测试已运行。'),
]

RELIABILITY_EXAMPLES={
 'workflows':[dict(workflow='查询组件',operations=[dict(method='GET',path='/widgets')])],
 'stateMachines':[dict(entity='order',states=['new','paid','done'],initialState='new',terminalStates=['done'],transitions=[dict(fromState='new',toState='paid'),dict(fromState='paid',toState='done')],requiredTransitions=[dict(fromState='new',toState='paid')])],
 'dataModels':[dict(model='order',requiredConstraints=['unique:external_id'],declaredConstraints=['unique:external_id'],migrationRequired=True,migrationProvided=True)],
 'consistencyPolicies':[dict(operation='create_order',requiredGuarantees=['atomicWrite','idempotency'],declaredGuarantees=['atomicWrite','idempotency'])],
 'recoveryPolicies':[dict(dependency='inventory',timeoutBudgetMs=5000,configuredTimeoutMs=3000,maxAllowedRetries=2,configuredRetries=1,writes=False,idempotent=True,retryScope='any_failure')],
 'asyncJobs':[dict(job='build_report',maxAllowedAttempts=3,configuredAttempts=2,cancellationRequired=True,cancellationSupported=True,cleanupRequired=True,cleanupConfigured=True,restartPolicy='fail',idempotent=False)],
 'resourceBudgets':[dict(resource='report',unit='requests',maxUnits=30,configuredMaxUnits=20,maxCostMicros=100000,configuredCostCapMicros=50000)],
 'environmentPolicies':[dict(service='api',requiredVariables=['APP_DATA_DIR'],declaredVariables=['APP_DATA_DIR'],supportedPlatforms=['linux'],configuredPlatforms=['linux'])],
 'supplyChainPolicies':[dict(packageManager='pip',lockfileRequired=True,lockfileProvided=True,integrityCheckRequired=True,integrityCheckConfigured=True)],
 'deploymentPolicies':[dict(deployment='local-api',nonRootRequired=True,runAsRoot=False,persistenceRequired=True,persistenceConfigured=True,backupRequired=True,backupConfigured=True,rollbackRequired=True,rollbackConfigured=True)],
 'observabilityPolicies':[dict(service='api',requiredEventFields=['requestId','taskId'],configuredEventFields=['requestId','taskId'],forbiddenLogFields=['authorization','cookie'],configuredLogFields=['requestId','taskId'],retentionLimitDays=7,configuredRetentionDays=7)],
 'regressionPolicies':[dict(change='order-update',affectedAreas=['orders'],regressionAreas=['orders'],requiredTestKinds=['negative','ownership'],configuredTestKinds=['negative','ownership'])],
}
