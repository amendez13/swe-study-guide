# Security

## Least privilege and defense in depth

The principle of least privilege says every person, service and process gets only the access it needs, for only as long as it needs it. A reporting service gets read access to one schema, not database admin rights. A deployment pipeline can update one Kubernetes namespace, not the whole cluster. If a component is compromised, the attacker inherits only its narrow rights, which limits the damage.

Defense in depth means layering several independent controls so that one failure does not expose everything. Microservices help here: splitting a system into services with separate credentials, networks and data stores creates natural compartments, so a breach of the recommendations service need not reach payment data. Combine network controls (Kubernetes NetworkPolicies, security groups), identity (service accounts and mutual TLS), application checks (authorization on every request), and data protection (encryption, minimal retention). The flip side is a larger attack surface: more endpoints, more credentials, more network traffic. In interviews, apply least privilege concretely (name the role and its exact permissions) and describe at least three layers between an attacker and sensitive data.

```json
{
  "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Allow",
    "Action": ["s3:GetObject"],
    "Resource": "arn:aws:s3:::invoices-pdf/2026/*"
  }]
}
```

Give each identity only the access it needs and layer independent controls, so one compromised component cannot reach everything.

![Least privilege and defense in depth](/content/15_Building_Microservices/11_Security/diagrams/security-1-least-privilege-and-defense-in-depth.png)

*Source: [`diagrams/security.drawio`](/content/15_Building_Microservices/11_Security/diagrams/security.drawio), page 1.*

## Automation and security in the delivery process

Microservices multiply the number of things to secure: more services, credentials, dependencies, images and deployments. Doing security by hand does not scale, so automate it. Rotate credentials automatically, provision infrastructure from reviewed code, rebuild images regularly with patched base layers, and enforce policies with tools such as Open Policy Agent (OPA) Gatekeeper or Kyverno, which can reject Kubernetes workloads that run as root or pull images from untrusted registries.

Build security into the delivery pipeline rather than adding a review at the end. Scan dependencies for known vulnerabilities (Dependabot, Renovate, Snyk, OSV-Scanner), scan container images (Trivy, Grype), detect committed secrets (gitleaks, which this course's own repository runs as a pre-commit hook), run static analysis (Semgrep, CodeQL), and sign artifacts so only verified images deploy. Security specialists then focus on threat modeling, design reviews and coaching, rather than being a release gate. In interviews, list the automated checks in your pipeline and explain how a newly disclosed vulnerability in a common library would be found and patched across 50 services.

```python
findings = [
    {"service": "orders", "package": "jackson-databind", "severity": "high", "fixed_in": "2.18.2"},
    {"service": "search", "package": "lodash", "severity": "low", "fixed_in": "4.17.21"},
    {"service": "billing", "package": "openssl", "severity": "critical", "fixed_in": "3.4.1"},
]
blocking = [f"{f['service']}: {f['package']} -> {f['fixed_in']}" for f in findings
            if f["severity"] in ("high", "critical")]
print("pipeline blocked:" if blocking else "pipeline ok", blocking)
# Output:
# pipeline blocked: ['orders: jackson-databind -> 2.18.2', 'billing: openssl -> 3.4.1']
```

Automate security controls and put scanning, secret detection, policy checks and signing into every service's pipeline, because manual review cannot keep up.

![Automation and security in the delivery process](/content/15_Building_Microservices/11_Security/diagrams/security-2-automation-and-security-in-the-delivery-process.png)

*Source: [`diagrams/security.drawio`](/content/15_Building_Microservices/11_Security/diagrams/security.drawio), page 2.*

## The five functions of cybersecurity

The US National Institute of Standards and Technology (NIST) Cybersecurity Framework groups security work into functions. The original five are Identify, Protect, Detect, Respond and Recover; version 2.0, published in 2024, added a sixth, Govern, covering strategy, roles and policy. The framework is useful because teams tend to over-invest in Protect and neglect the rest.

Identify means knowing what you have and what threatens it: an inventory of services, data and dependencies, plus threat modeling (for example with STRIDE) to see where attacks are likely. Protect covers the controls in this topic: authentication, authorization, encryption, patching and least privilege. Detect means noticing an attack: audit logs, anomaly alerts, intrusion detection, and logs that record who accessed what. Respond is incident response: runbooks, communication, containment and legal obligations such as breach notification (72 hours to the regulator under the GDPR). Recover means restoring service and data, then learning from the incident. In interviews, walk an incident through all five functions; it shows you think beyond prevention.

```text
function  example practice in a microservice system
--------  ---------------------------------------------------------------
identify  service catalog with data classification; threat model per service
protect   mTLS, OAuth 2.0 tokens, encryption at rest, patched base images
detect    audit logs of data access, alerts on unusual token use
respond   incident runbook, credential revocation, customer notification
recover   restore from tested backups, rebuild from code, post-incident review
```

The NIST functions (Identify, Protect, Detect, Respond, Recover, plus Govern since CSF 2.0) remind teams that security is more than prevention.

![The five functions of cybersecurity](/content/15_Building_Microservices/11_Security/diagrams/security-3-the-five-functions-of-cybersecurity.png)

*Source: [`diagrams/security.drawio`](/content/15_Building_Microservices/11_Security/diagrams/security.drawio), page 3.*

## Credentials: user credentials and secrets

Credentials give access to systems: user passwords and tokens, and secrets used by machines, such as database passwords, API keys, TLS private keys and signing keys. Leaked credentials are among the most common causes of breaches, so handle both kinds carefully.

For users, never store passwords in reversible form. Store a salted, slow hash with a password-hashing algorithm: Argon2id, scrypt or bcrypt. Encourage password managers and multi-factor authentication, preferably phishing-resistant methods such as passkeys (WebAuthn), and check new passwords against known breached lists. For services, keep secrets out of source code, images and plain environment files. Store them in a secrets manager such as HashiCorp Vault, AWS Secrets Manager, Google Secret Manager or Azure Key Vault, and inject them at runtime. Kubernetes Secrets are only base64-encoded by default, so enable encryption at rest for etcd or use an external secrets operator. In interviews, explain why password hashing must be slow and where your service gets its database password.

```python
import hashlib, hmac, os

def hash_password(password, salt=None):
    salt = salt or os.urandom(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)
    return salt, digest

def verify(password, salt, digest):
    return hmac.compare_digest(hash_password(password, salt)[1], digest)

salt, stored = hash_password("correct horse battery staple")
print(verify("correct horse battery staple", salt, stored), verify("guess", salt, stored))
# Output:
# True False
```

Hash user passwords with a slow, salted algorithm, and keep machine secrets in a secrets manager that injects them at runtime, never in code or images.

![Credentials: user credentials and secrets](/content/15_Building_Microservices/11_Security/diagrams/security-4-credentials-user-credentials-and-secrets.png)

*Source: [`diagrams/security.drawio`](/content/15_Building_Microservices/11_Security/diagrams/security.drawio), page 4.*

## Rotation, revocation and limiting scope

Assume a credential will leak at some point, and design so that the damage is small and short-lived. Rotation changes credentials regularly, so a stolen one stops working soon. The best credentials are short-lived and issued on demand: Vault's dynamic secrets create a database user with a one-hour lease for each service instance; cloud workload identity (AWS IAM roles for service accounts, GKE Workload Identity) gives pods temporary cloud credentials with no long-lived keys at all.

Revocation is the ability to cancel a credential immediately when you suspect a leak. It must be fast and practiced: know how to revoke an API key, invalidate sessions, rotate a signing key, and what breaks when you do. Limiting scope means each credential grants as little as possible: one service, one database, read-only where possible, and only in one environment. A leaked read-only token for one staging schema is a minor incident; a leaked admin key for production is a disaster. In interviews, show the three together: short lifetime, quick revocation and narrow scope.

```python
import time

class LeaseStore:
    def __init__(self): self.leases = {}
    def issue(self, service, ttl_s, now):
        token = f"db-{service}-{int(now)}"
        self.leases[token] = now + ttl_s; return token
    def valid(self, token, now): return self.leases.get(token, 0) > now
    def revoke(self, token): self.leases.pop(token, None)

store, t = LeaseStore(), time.time()
tok = store.issue("orders", ttl_s=3600, now=t)
print(store.valid(tok, t + 60), store.valid(tok, t + 4000))   # expires on its own
store.revoke(tok); print(store.valid(tok, t + 60))             # or is revoked at once
# Output:
# True False
# False
```

Assume credentials leak, so make them short-lived, revocable at once and limited to the narrowest scope that works.

![Rotation, revocation and limiting scope](/content/15_Building_Microservices/11_Security/diagrams/security-5-rotation-revocation-and-limiting-scope.png)

*Source: [`diagrams/security.drawio`](/content/15_Building_Microservices/11_Security/diagrams/security.drawio), page 5.*

## Patching, backups and rebuild

Many breaches exploit known vulnerabilities for which a patch already existed. With microservices you must patch many layers: the host operating system, the container base image, the language runtime and every library in every service. Containers make this tractable if you rebuild images regularly and redeploy automatically, even when your own code has not changed. Managed platforms (PaaS, FaaS, managed Kubernetes node pools) take some layers off your hands. Track what runs where, so when a critical vulnerability is announced you can list every affected service within minutes.

Backups protect against data loss, ransomware and mistakes. A backup you have never restored is like Schrödinger's cat: you do not know whether it is alive until you open the box. Test restores regularly and automatically, measure how long they take against your recovery time objective, and keep at least one copy isolated from production credentials (immutable or offline), so an attacker who controls production cannot delete them. Rebuild: if you can recreate your whole environment from code (infrastructure as code, images, configuration), you can recover from a compromise by rebuilding clean instead of trusting infected machines. In interviews, mention restore tests and rebuild-from-code.

```python
import sqlite3

prod = sqlite3.connect(":memory:")
prod.execute("create table invoice(id int)"); prod.executemany("insert into invoice values (?)", [(i,) for i in range(250)])
prod.commit()
backup = sqlite3.connect(":memory:"); prod.backup(backup)        # take a backup

restored = sqlite3.connect(":memory:"); backup.backup(restored)  # and actually test a restore
n_prod = prod.execute("select count(*) from invoice").fetchone()[0]
n_restored = restored.execute("select count(*) from invoice").fetchone()[0]
print("restore verified" if n_prod == n_restored else "restore FAILED", n_restored)
# Output:
# restore verified 250
```

Patch every layer by rebuilding images regularly, test backup restores so backups are known to work, and keep environments rebuildable from code.

![Patching, backups and rebuild](/content/15_Building_Microservices/11_Security/diagrams/security-6-patching-backups-and-rebuild.png)

*Source: [`diagrams/security.drawio`](/content/15_Building_Microservices/11_Security/diagrams/security.drawio), page 6.*

## Implicit trust versus zero trust

Implicit trust assumes that anything inside the network perimeter is friendly: once traffic is inside the data center or VPC, services accept it without authentication. It is simple, and many systems still work this way. The problem is that one compromised machine, whether through a vulnerable library or stolen credentials, can then reach everything, and attackers move sideways freely.

Zero trust assumes the network is already hostile. Every request must be authenticated and authorized, whether it comes from the internet or the next pod; traffic is encrypted everywhere; and access decisions use identity and context rather than network location. Google's BeyondCorp papers made the idea mainstream for employee access; for services, mutual TLS through a service mesh and per-request token checks are common implementations. It is a spectrum, not a switch. Highly sensitive services (payments, personal data) deserve full zero-trust treatment, while a low-risk internal service might rely on network policies plus mTLS. In interviews, explain lateral movement as the risk, and say where on the spectrum each part of your system sits and why.

```python
def implicit(request):
    return request["source_ip"].startswith("10.")             # inside the network = trusted

def zero_trust(request):
    return request.get("mtls_identity") in {"spiffe://shop/orders"} and request.get("token_scope") == "invoices:read"

attacker = {"source_ip": "10.0.7.12"}                         # compromised pod inside the VPC
print("implicit trust allows:", implicit(attacker), "| zero trust allows:", zero_trust(attacker))
# Output:
# implicit trust allows: True | zero trust allows: False
```

Implicit trust lets anything inside the network move freely, while zero trust authenticates every request, and real systems choose a point on that spectrum per service.

![Implicit trust versus zero trust](/content/15_Building_Microservices/11_Security/diagrams/security-7-implicit-trust-versus-zero-trust.png)

*Source: [`diagrams/security.drawio`](/content/15_Building_Microservices/11_Security/diagrams/security.drawio), page 7.*

## Data in transit: server and client identity

When services talk over a network, four questions matter: is the server who it claims to be, is the client who it claims to be, can anyone read the data, and can anyone change it? TLS answers the first: the server presents a certificate signed by a trusted certificate authority, and the client checks the name. On the public internet, ACME and Let's Encrypt automate certificates; internally, cert-manager or a mesh's built-in CA issues them. Never disable certificate verification in a client "just for now".

Client identity is the second question. Options include API keys (simple but long-lived and easy to leak), OAuth 2.0 client credentials tokens, and mutual TLS (mTLS), where the client also presents a certificate. Service meshes such as Istio and Linkerd issue short-lived certificates to every workload and enforce mTLS automatically. SPIFFE defines a standard workload identity format (`spiffe://trust-domain/path`), and SPIRE implements it. mTLS proves which workload is calling; it does not tell you which end user the call is for, which needs tokens. In interviews, separate service identity from user identity.

```yaml
# Illustrative Istio policy: require mTLS for every workload in the namespace
apiVersion: security.istio.io/v1
kind: PeerAuthentication
metadata:
  name: default
  namespace: payments
spec:
  mtls:
    mode: STRICT
```

TLS proves the server's identity, and mutual TLS or tokens prove the client's, with service meshes automating short-lived workload certificates.

![Data in transit: server and client identity](/content/15_Building_Microservices/11_Security/diagrams/security-8-data-in-transit-server-and-client-identity.png)

*Source: [`diagrams/security.drawio`](/content/15_Building_Microservices/11_Security/diagrams/security.drawio), page 8.*

## Data in transit: visibility and manipulation

The other two questions are confidentiality and integrity. Encryption keeps data unreadable on the wire: TLS 1.3 (or at least 1.2 with modern ciphers) for HTTP and gRPC, TLS for database connections and brokers (Kafka, RabbitMQ and PostgreSQL all support it). Encrypt internal traffic too: cloud networks are shared, and traffic between zones or regions may cross links you do not control. Visibility can also leak through logs and proxies, so avoid putting personal data in URLs or headers that get logged.

Integrity means detecting tampering. TLS protects data in transit between two endpoints, but some messages travel through intermediaries or are stored and forwarded, such as webhooks, events in a broker or signed URLs. For those, sign the message itself: an HMAC with a shared secret (Stripe and GitHub sign webhooks this way, with a timestamp to block replays), or an asymmetric signature when many parties must verify. Always compare signatures with a constant-time function. In interviews, explain when TLS is enough and when message-level signing is needed.

```python
import hashlib, hmac, time

secret = b"whsec_demo_only"
def sign(body, ts):
    return hmac.new(secret, f"{ts}.{body}".encode(), hashlib.sha256).hexdigest()

def verify(body, ts, signature, now, tolerance_s=300):
    fresh = abs(now - ts) <= tolerance_s                       # blocks old replays
    return fresh and hmac.compare_digest(sign(body, ts), signature)

now = int(time.time()); body = '{"event": "invoice.paid", "id": "in_9"}'
sig = sign(body, now)
print(verify(body, now, sig, now), verify(body.replace("in_9", "in_8"), now, sig, now), verify(body, now - 900, sign(body, now - 900), now))
# Output:
# True False False
```

Encrypt all traffic, including internal traffic, and sign messages that pass through intermediaries so tampering and replays can be detected.

![Data in transit: visibility and manipulation](/content/15_Building_Microservices/11_Security/diagrams/security-9-data-in-transit-visibility-and-manipulation.png)

*Source: [`diagrams/security.drawio`](/content/15_Building_Microservices/11_Security/diagrams/security.drawio), page 9.*

## Data at rest

Data at rest, in databases, object stores, queues, caches and backups, needs protection too. Go with well-known, well-reviewed tools: AES-256-GCM through a standard library or the database's built-in encryption, never a home-made cipher. Most managed services encrypt storage by default (Amazon S3 has encrypted new objects by default since January 2023), which protects against stolen disks but not against someone with valid database access.

So pick your targets: identify the most sensitive data (card numbers, health records, government IDs, credentials) and add application-level or field-level encryption, or tokenization, where it matters. Be frugal: the safest data is data you never collected or have already deleted, which also reduces your obligations under laws such as the GDPR. It is all about the keys: keep them in a key management service (AWS KMS, Google Cloud KMS, Azure Key Vault, Vault Transit) using envelope encryption, where data keys encrypt data and a master key in the KMS encrypts the data keys, so keys can be rotated and access audited. Encrypt backups too, with keys stored separately. In interviews, explain envelope encryption.

```text
envelope encryption
  KMS master key (never leaves KMS, access logged)
        │ encrypts
        ▼
  data key per tenant or per file   ── stored encrypted next to the data
        │ encrypts (AES-256-GCM)
        ▼
  customer records, backups, exports

rotate master key -> re-encrypt data keys only, not all the data
```

Protect stored data with standard encryption, extra protection for the most sensitive fields, minimal collection, and keys managed in a KMS through envelope encryption.

![Data at rest](/content/15_Building_Microservices/11_Security/diagrams/security-10-data-at-rest.png)

*Source: [`diagrams/security.drawio`](/content/15_Building_Microservices/11_Security/diagrams/security.drawio), page 10.*

## Service-to-service authentication

Services must prove their identity to each other. Network location ("it came from inside the VPC") is not proof. Common mechanisms are mutual TLS, where each workload has a certificate (often issued by a service mesh or SPIRE), and bearer tokens obtained with the OAuth 2.0 client credentials grant, where a service exchanges its credentials for a short-lived access token from an authorization server such as Keycloak, Auth0, Okta or a cloud identity service.

Cloud platforms also provide workload identity: a Kubernetes service account mapped to a cloud role, so a pod can call cloud APIs without stored keys. Whatever the mechanism, the receiving service must check the caller and decide whether that caller may perform this operation; a common pattern is an authorization policy in the mesh (Istio `AuthorizationPolicy`) that only allows `orders` to call `payments`' charge endpoint. Avoid shared static API keys across services: they are hard to rotate and cannot tell callers apart. In interviews, describe both the identity mechanism and the policy that uses it.

```python
allowed = {("spiffe://shop/ns/orders/sa/orders", "POST", "/charges"),
           ("spiffe://shop/ns/refunds/sa/refunds", "POST", "/refunds")}

def authorize(caller_identity, method, path):
    return (caller_identity, method, path) in allowed

print(authorize("spiffe://shop/ns/orders/sa/orders", "POST", "/charges"))
print(authorize("spiffe://shop/ns/search/sa/search", "POST", "/charges"))
# Output:
# True
# False
```

Services authenticate each other with mTLS identities or short-lived OAuth tokens, and each receiver enforces which callers may do which operations.

![Service-to-service authentication](/content/15_Building_Microservices/11_Security/diagrams/security-11-service-to-service-authentication.png)

*Source: [`diagrams/security.drawio`](/content/15_Building_Microservices/11_Security/diagrams/security.drawio), page 11.*

## Human authentication and single sign-on

Human users authenticate once with an identity provider (IdP) and then use many applications without logging in again: single sign-on (SSO). The common protocols are OpenID Connect (OIDC), an identity layer on top of OAuth 2.0 that returns an ID token (a JWT) describing the user, and SAML 2.0, an older XML-based standard still common in enterprises. IdPs include Okta, Microsoft Entra ID (formerly Azure AD), Google, Auth0 and the open-source Keycloak.

In a microservice system you do not want every service to implement the login flow. A common approach is an SSO gateway: a component at the edge (an API gateway, an ingress with an authentication plugin, or a proxy such as oauth2-proxy) handles the redirect to the IdP, validates the session, and forwards requests with verified identity, usually as a token. Downstream services then validate that token rather than talking to the IdP. The risk is relying only on the gateway: if services trust any header that claims a user ID, anyone who reaches them directly can impersonate users. In interviews, use OIDC for SSO and have services validate tokens, not plain headers.

```python
TRUSTED_ISSUER = "https://login.example.com"

def service_accepts(request):
    claims = request.get("verified_claims")            # set only after signature validation
    if not claims or claims["iss"] != TRUSTED_ISSUER:
        return False
    return True

print(service_accepts({"headers": {"X-User-Id": "admin"}}))        # spoofed header, no token
print(service_accepts({"verified_claims": {"iss": TRUSTED_ISSUER, "sub": "u-17"}}))
# Output:
# False
# True
```

Users sign on once through an identity provider using OIDC or SAML, an edge gateway handles the flow, and services validate tokens rather than trusting headers.

![Human authentication and single sign-on](/content/15_Building_Microservices/11_Security/diagrams/security-12-human-authentication-and-single-sign-on.png)

*Source: [`diagrams/security.drawio`](/content/15_Building_Microservices/11_Security/diagrams/security.drawio), page 12.*

## Fine-grained authorization and the confused deputy

Authentication says who the caller is; authorization decides what they may do. Coarse rules ("is staff") belong at the edge, but fine-grained rules ("may this user see invoice 9?", "may this support agent refund more than 500 EUR?") depend on domain data, so they belong in the service that owns that data. Keep roles and rules close to the domain logic, and centralize only identity and broad group membership.

The confused deputy problem appears when a service with broad privileges acts on behalf of a caller without checking the caller's own rights. Suppose `invoices` trusts any request from `web-bff`, and the BFF passes along an invoice ID from the user. An attacker changes the ID in their browser, and the BFF (the deputy) fetches someone else's invoice with its own privileges. Fix it by passing the end user's identity downstream (in a token) and having the owning service check that this user may access this resource. This is also known as broken object-level authorization, number one in the OWASP API Security Top 10. In interviews, show the object-level check.

```python
invoices = {9: {"owner": "u-17", "total": 4200}, 10: {"owner": "u-23", "total": 990}}

def get_invoice(invoice_id, end_user):            # check the end user, not just the calling service
    inv = invoices.get(invoice_id)
    if inv is None or inv["owner"] != end_user:
        return 404, None                           # do not reveal that it exists
    return 200, inv

print(get_invoice(9, end_user="u-17"))
print(get_invoice(10, end_user="u-17"))
# Output:
# (200, {'owner': 'u-17', 'total': 4200})
# (404, None)
```

Fine-grained authorization belongs in the service that owns the data, and it must check the end user's rights on each object to avoid the confused deputy problem.

![Fine-grained authorization and the confused deputy](/content/15_Building_Microservices/11_Security/diagrams/security-13-fine-grained-authorization-and-the-confused.png)

*Source: [`diagrams/security.drawio`](/content/15_Building_Microservices/11_Security/diagrams/security.drawio), page 13.*

## Centralized versus decentralized authorization

One approach is centralized, upstream authorization: the gateway or a central service decides whether each request is allowed before it reaches the services. It is easy to audit, but the central component must understand every service's domain rules, which couples it to all of them and makes it a bottleneck for change. It also tends to make only coarse decisions, leaving object-level checks undone.

Decentralized authorization pushes decisions into each service, which knows its own resources and rules. The edge authenticates the user and passes identity and coarse claims (such as roles or tenant) downstream; each service makes the fine-grained decision. To keep rules consistent and reviewable without centralizing them, teams use policy engines embedded per service: Open Policy Agent with Rego policies, Cedar (used by Amazon Verified Permissions), or relationship-based systems inspired by Google's Zanzibar such as OpenFGA and SpiceDB, which answer "can user X view document Y?" from a graph of relationships. In interviews, recommend authentication at the edge and authorization in the services, with shared tooling for policies.

```python
policy = {"refund": lambda user, amount: "support" in user["roles"] and (amount <= 50_000 or "lead" in user["roles"])}

def can(action, user, **ctx):
    return policy[action](user, **ctx)

agent = {"sub": "u-5", "roles": {"support"}}
lead = {"sub": "u-6", "roles": {"support", "lead"}}
print(can("refund", agent, amount=20_000), can("refund", agent, amount=90_000), can("refund", lead, amount=90_000))
# Output:
# True False True
```

Authenticate at the edge but authorize inside each service, using shared policy tooling such as OPA, Cedar or Zanzibar-style systems to keep rules consistent.

![Centralized versus decentralized authorization](/content/15_Building_Microservices/11_Security/diagrams/security-14-centralized-versus-decentralized-authorization.png)

*Source: [`diagrams/security.drawio`](/content/15_Building_Microservices/11_Security/diagrams/security.drawio), page 14.*

## JSON Web Tokens

A JSON Web Token (JWT, RFC 7519) is a compact, signed set of claims. It has three base64url-encoded parts separated by dots: a header (algorithm and key ID), a payload of claims (`iss` issuer, `sub` subject, `aud` audience, `exp` expiry, plus custom claims such as roles or tenant) and a signature. Services verify the signature with the issuer's public key (fetched from its JWKS endpoint for RS256 or ES256) or a shared secret (HS256), then trust the claims without calling the issuer. That makes JWTs a natural way to carry end-user identity between services.

Using them well needs care. Validate signature, issuer, audience and expiry on every request, and reject the `none` algorithm. Keep tokens short-lived (minutes), because a signed token cannot easily be revoked before it expires; use refresh tokens and, if needed, a deny list. Do not put secrets or personal data in claims, since the payload is only encoded, not encrypted. Large tokens bloat every request. A common pattern is to exchange the external token at the edge for an internal one with only the claims services need. In summary, secure microservices with least privilege, automation, short-lived credentials, encryption in transit and at rest, authentication at every hop and authorization in the service that owns the data. In interviews, list the validation checks and the revocation trade-off.

```python
import base64, hashlib, hmac, json, time

b64 = lambda b: base64.urlsafe_b64encode(b).rstrip(b"=").decode()
def sign(claims, key):
    head = b64(json.dumps({"alg": "HS256", "typ": "JWT"}).encode()); body = b64(json.dumps(claims).encode())
    return f"{head}.{body}.{b64(hmac.new(key, f'{head}.{body}'.encode(), hashlib.sha256).digest())}"

def verify(token, key, aud, now):
    head, body, sig = token.split(".")
    good = hmac.compare_digest(sig, b64(hmac.new(key, f"{head}.{body}".encode(), hashlib.sha256).digest()))
    claims = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
    return good and claims["aud"] == aud and claims["exp"] > now

key, now = b"demo-secret", int(time.time())
tok = sign({"sub": "u-17", "aud": "invoices", "exp": now + 300}, key)
print(verify(tok, key, "invoices", now), verify(tok, key, "payments", now), verify(tok, key, "invoices", now + 600))
# Output:
# True False False
```

JWTs carry signed identity claims between services, but every service must validate signature, issuer, audience and expiry, and short lifetimes stand in for revocation.

![JSON Web Tokens](/content/15_Building_Microservices/11_Security/diagrams/security-15-json-web-tokens.png)

*Source: [`diagrams/security.drawio`](/content/15_Building_Microservices/11_Security/diagrams/security.drawio), page 15.*
