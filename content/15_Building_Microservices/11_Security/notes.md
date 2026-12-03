# Security

How to secure a system of many services: core principles, the NIST functions, credentials and secrets, patching and backups, zero trust, protecting data in transit and at rest, and authentication and authorization across services and users.

## Key points

- **Principles** — least privilege, defense in depth, automation, security built into pipelines.
- **NIST functions** — Identify, Protect, Detect, Respond, Recover; Govern added in CSF 2.0.
- **Credentials** — slow salted password hashes; secrets in a manager, injected at runtime.
- **Rotation, revocation, scope** — short-lived, quickly revocable, narrowly scoped credentials.
- **Patching, backups, rebuild** — rebuild images often; test restores; isolate backups; rebuild from code.
- **Zero trust** — authenticate and authorize every request; apply along a spectrum by sensitivity.
- **In transit** — TLS for server identity, mTLS or tokens for client identity, encryption everywhere, message signatures through intermediaries.
- **At rest** — standard algorithms, focus on sensitive data, collect less, envelope encryption with a KMS, encrypted backups.
- **Service authentication** — mTLS identities, OAuth client credentials, workload identity, allow-list policies.
- **Human authentication** — OIDC or SAML SSO; an edge gateway; services validate tokens, not headers.
- **Authorization** — fine-grained checks in the owning service; avoid the confused deputy; policy engines for consistency.
- **JWTs** — validate signature, issuer, audience, expiry; short-lived; no secrets in claims.

## Example

Check object-level access for the end user, not just the calling service:

```python
docs = {"d1": "tenant-a", "d2": "tenant-b"}
def can_read(doc_id, user_tenant, caller):
    return caller == "web-bff" and docs.get(doc_id) == user_tenant

print(can_read("d1", "tenant-a", "web-bff"), can_read("d2", "tenant-a", "web-bff"))
# Output:
# True False
```

Both the caller and the end user's rights on the object are checked.

## Prerequisites

- [Topic 5](#15_Building_Microservices/05_Implementing_Microservice_Communication/concepts/api-gateways): API gateways and service meshes.
- [Topic 8](#15_Building_Microservices/08_Deployment/concepts/automation-and-infrastructure-as-code): infrastructure as code.
- Helpful: [api gateway](#09_System_Design_Interview/10_Networking_and_Communication/concepts/api-gateway) in the system-design course.
