# Security — Drills

Answer each drill before reading its answer.

## Shrink the blast radius

The `reports` service connects to the shared PostgreSQL cluster as `postgres` (superuser), using a password stored in its Git repository. List the problems and the fixes.

**Answer**

Superuser access violates least privilege: a compromise of `reports` exposes and can destroy every service's data. A password in Git is readable by anyone with repository access, persists in history and is never rotated. Fix: a dedicated read-only role limited to the reporting schema (or a reporting replica); a secret delivered at runtime from Vault or a cloud secrets manager, ideally a short-lived dynamic credential; remove the secret from history and rotate it; add gitleaks to the pipeline. See [least privilege and defense in depth](#15_Building_Microservices/11_Security/concepts/least-privilege-and-defense-in-depth) and [rotation, revocation and limiting scope](#15_Building_Microservices/11_Security/concepts/rotation-revocation-and-limiting-scope).

## Spot the confused deputy

`web-bff` calls `documents` with its own service token: `GET /documents/{id}`. `documents` checks only that the caller is `web-bff`. A user changes the ID in the URL and downloads another customer's contract. Fix the design.

**Answer**

`documents` trusts the deputy's privileges instead of the end user's rights. Pass the end user's identity downstream (a JWT with `sub` and tenant, validated by `documents`), and have `documents` check that this user may read this specific document, returning 404 otherwise. Keep the service-to-service check too, as a second layer. See [fine-grained authorization and the confused deputy](#15_Building_Microservices/11_Security/concepts/fine-grained-authorization-and-the-confused-deputy).

## Validate the token

Which checks must a service perform on an incoming JWT before trusting its claims? Which of these tokens should `invoices` reject?

```python
now = 1_800_000_000
tokens = [
    {"alg": "RS256", "iss": "https://login.example.com", "aud": "invoices", "exp": now + 120},
    {"alg": "none", "iss": "https://login.example.com", "aud": "invoices", "exp": now + 120},
    {"alg": "RS256", "iss": "https://login.example.com", "aud": "payments", "exp": now + 120},
    {"alg": "RS256", "iss": "https://login.example.com", "aud": "invoices", "exp": now - 5},
]
ok = lambda t: t["alg"] == "RS256" and t["iss"] == "https://login.example.com" and t["aud"] == "invoices" and t["exp"] > now
print([ok(t) for t in tokens])
# Output:
# [True, False, False, False]
```

**Answer**

Verify the signature with the issuer's key (from its JWKS, matched by key ID) using an allow-listed algorithm, then check issuer, audience and expiry (and not-before if present). Reject tokens 2 (`alg: none`), 3 (wrong audience: a token meant for `payments` must not work on `invoices`) and 4 (expired). See [JSON Web Tokens](#15_Building_Microservices/11_Security/concepts/json-web-tokens).

## Zero trust where it matters

You have 40 internal services. Security asks for "zero trust everywhere by next quarter". Propose a staged plan.

**Answer**

Treat it as a spectrum. First, enable mTLS for all service traffic (a service mesh in permissive mode, then strict), which gives encryption and workload identity everywhere. Next, add authorization policies that allow only known callers for the most sensitive services (payments, identity, personal data), and pass end-user tokens to them for object-level checks. Lower-risk services follow with default-deny network policies. Measure progress by the share of traffic that is authenticated and authorized. See [implicit trust versus zero trust](#15_Building_Microservices/11_Security/concepts/implicit-trust-versus-zero-trust) and [service-to-service authentication](#15_Building_Microservices/11_Security/concepts/service-to-service-authentication).

## Webhook replay

Your service receives payment webhooks signed with an HMAC over the body. An attacker who captured one valid `payment.succeeded` webhook resends it a day later, and an order is marked paid twice. What was missing?

**Answer**

Replay protection. Sign a timestamp together with the body, reject messages outside a tolerance window (for example five minutes), and deduplicate by event ID so even a fresh duplicate is processed once. Compare signatures with a constant-time function. See [data in transit: visibility and manipulation](#15_Building_Microservices/11_Security/concepts/data-in-transit-visibility-and-manipulation).

## The untested backup

Ransomware encrypts the production database. Nightly backups exist in the same cloud account, written with the same credentials as production. What can go wrong during recovery, and what should have been in place?

**Answer**

The attacker, holding production credentials, may have deleted or encrypted the backups too; and if restores were never tested, they may fail or take far longer than expected. Keep at least one copy immutable or in a separate account with separate credentials (for example S3 Object Lock or a backup vault with retention lock), encrypt backups with separately managed keys, and run automated restore tests that measure restore time. Rebuild infrastructure from code rather than trusting compromised machines. See [patching, backups and rebuild](#15_Building_Microservices/11_Security/concepts/patching-backups-and-rebuild).

## Where does authorization live?

A team proposes that the API gateway decide, for every request, whether the user may perform it, including rules like "a project member may edit tasks in their project but only admins may delete them". What do you recommend?

**Answer**

Authenticate at the gateway, but make fine-grained decisions in the service that owns projects and tasks, because they depend on its data and change with its features. The gateway can enforce coarse rules (valid token, tenant, rate limits). For consistency, use a shared policy engine (OPA, Cedar) or a relationship-based service (OpenFGA, SpiceDB) that the owning service calls. See [centralized versus decentralized authorization](#15_Building_Microservices/11_Security/concepts/centralized-versus-decentralized-authorization).

## Protect a sensitive field

A health-booking service stores appointment notes that may mention medical conditions. The database already has disk encryption enabled. Is that enough? What would you add?

**Answer**

Disk encryption protects against stolen disks, not against anyone with database access or a leaked backup readable by the application. Add field-level encryption for the notes using envelope encryption with a KMS (data keys per tenant, master key in the KMS with audited access), restrict which roles can decrypt, avoid logging the field, and keep only as much history as the law and the product need. See [data at rest](#15_Building_Microservices/11_Security/concepts/data-at-rest).
