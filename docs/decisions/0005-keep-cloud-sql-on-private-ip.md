---
status: accepted
date: 2026-12-18
---

# 0005: Keep Cloud SQL on private IP behind an IAP bastion

How Cloud Run and developers reach the session database.

## Context

Decided in #129, 2026-04-02.

The Cloud SQL instance from [0004: Store sessions in Cloud SQL through DatabaseSessionService](0004-store-sessions-in-cloud-sql.md) started with a public IP and the Auth Proxy. Enterprise organizations commonly set `constraints/sql.restrictPublicIp`, which refuses a public IP on Cloud SQL, so a template that needs one cannot deploy there.

With a private IP, three paths need a route to the instance. Cloud Run needs egress into the VPC. Developers need to reach it from a laptop, for Docker Compose and `uv run server`. The Auth Proxy authenticates and encrypts but does not carry traffic across networks: it still connects directly to the instance's private IP. IAP TCP forwarding reaches only Compute Engine instances, not managed services like Cloud SQL.

## Options

### Public IP with the Auth Proxy

- Good, because developers connect from anywhere with the proxy and IAM
- Bad, because organizations that restrict public IPs on Cloud SQL refuse it
- Bad, because the database stays publicly routable, protected only by authentication

### Private IP with a VPN

- Good, because developer machines join the VPC directly
- Bad, because Cloud VPN adds an hourly gateway charge and client configuration for every developer
- Bad, because a self-run VPN (OpenVPN, WireGuard, Tailscale) on a VM adds a dependency and another surface to secure

### Private IP with an IAP bastion

- Good, because developers reach the instance with one `gcloud` tunnel and the IAM they already have
- Good, because the bastion has no public IP, and IAP authenticates a Google identity before any TCP connection opens
- Bad, because the template owns a small VM and its startup configuration

For Cloud Run, the choice was between a Serverless VPC Access connector and direct VPC egress. The connector is another billed component to run and secure; direct VPC egress needs neither.

## Decision

Chosen option: "Private IP with an IAP bastion", because it deploys under a public-IP restriction and keeps the database off the internet while leaving developer access to one tunnel command.

Cloud SQL has `ipv4_enabled = false` and is reachable only through Private Services Access. Cloud Run uses direct VPC egress (`PRIVATE_RANGES_ONLY`) and its Auth Proxy sidecar. A Container-Optimized OS bastion runs the Auth Proxy as the app service account, and firewall rules admit only IAP's range on ports 22 and 5432. An IAP tunnel carries `localhost:5432` on a developer's machine to the bastion. The server enforces both the proxy (`connector_enforcement = "REQUIRED"`) and mutual TLS.

## Consequences

- Good, because the template deploys in organizations that restrict public IPs on Cloud SQL
- Good, because no network path reaches the database or the bastion without a Google identity
- Bad, because a running bastion is an IAP-reachable host that can impersonate the app service account, so it stays powered off between developer sessions (#402)
- Bad, because a developer needs IAP tunnel access and permission to start the bastion

## Sources

- #129, #402
- `terraform/main/network.tf`, `terraform/main/database.tf`, `terraform/main/bastion.tf`
- [Bastion and IAP tunnel](../references/bastion.md)
- [Security posture: Network layer](../references/security-posture.md#network-layer)
- [Private Services Access](https://cloud.google.com/sql/docs/postgres/configure-private-services-access), [IAP TCP forwarding](https://cloud.google.com/iap/docs/using-tcp-forwarding), [Direct VPC egress](https://cloud.google.com/run/docs/configuring/vpc-direct-vpc)

← [Back to Decisions](README.md) | [Documentation](../README.md)
