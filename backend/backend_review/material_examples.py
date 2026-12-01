"""Synthetic format examples, never submitted or executed automatically."""
OP={'method':'GET','path':'/widgets'}
EXAMPLES={
    'frontendCalls':[dict(OP)],
    'authPolicies':[dict(OP,protected=True)],
    'accessPolicies':[dict(OP,allowedRoles=['member'],configuredRoles=['member'],ownershipRequired=True,ownershipEnforced=True,tenantRequired=False,tenantEnforced=False)],
    'fieldPolicies':[dict(OP,direction='response',allowedFields=['id','name'])],
    'storagePolicies':[dict(resource='private-attachments',expectedVisibility='private',configuredVisibility='private',anonymousWriteAllowed=False,anonymousWriteConfigured=False)],
    'inputPolicies':[dict(OP,maxAllowedBytes=1048576,configuredMaxBytes=1048576,allowedOrigins=['https://example.org'],configuredOrigins=['https://example.org'])],
    'callbackPolicies':[dict(method='POST',path='/callbacks/payment',signatureRequired=True,signatureVerified=True,replayProtectionRequired=True,replayProtectionEnabled=True,idempotencyRequired=True,idempotencyEnabled=True)],
    'agentPolicies':[dict(agentId='support-agent',allowedTools=['search_docs'],grantedTools=['search_docs'],isolationRequired=True,externalContentIsolated=True,approvalRequired=True,approvalEnforced=True)],
}
