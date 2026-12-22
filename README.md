<a href="https://www.raushan7.com.np">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/raushan2015/raushan2015/6aad2a071892e0b0b2d2e2f6ece39a24abc7014f/dark_mode.svg">
    <img alt="Raushan Kumar Chaudhary: infrastructure engineer and full-stack developer in Japan. Runs a home lab on Linux, Docker and Nginx, and builds Servix and TECHSHAN-IMS." src="https://raw.githubusercontent.com/raushan2015/raushan2015/6aad2a071892e0b0b2d2e2f6ece39a24abc7014f/light_mode.svg">
  </picture>
</a>

## Projects

### 🖥️ [Servix](https://techshan.app) · server management software

A panel for your own Linux server: manage almost everything on it from the browser instead of over SSH, or ask the built-in AI assistant to do it. It runs on your machine, and your data stays there.

| | |
|---|---|
| **Server** | Dashboard, Docker, KVM virtual machines with a browser console, files and SMB shares, storage pools, network, firewall, users, backups and a terminal |
| **AI** | AI Chat that runs commands on the server and asks before changing anything, the same from Telegram, one-click install of coding agents, shared skills |
| **Install** | One command, no Docker needed: `curl -fsSL https://techshan.app/install.sh \| sudo sh` |
| **Stack** | TypeScript · NestJS · Next.js · PostgreSQL · Redis · BullMQ · pnpm + Turborepo monorepo |

🔗 [techshan.app](https://techshan.app) · [github.com/raushan2015/servix](https://github.com/raushan2015/servix)

### 📦 [TECHSHAN-IMS](https://ims.techshan.app) · inventory management software

A multi-tenant ERP and inventory system for retail and wholesale businesses: double-entry accounting, POS, warehouse management, manufacturing, HR/payroll and a customer-facing storefront, in the shop's own language and currency.

| | |
|---|---|
| **Clients** | Web dashboard, tenant storefronts, marketplace, Electron desktop that works offline and syncs, Expo mobile app |
| **Backend** | 189 controllers · 140 services · public API with 122 routes · 64 integration test suites |
| **Database** | 339 tables · 141 migrations · PostgreSQL row-level security for tenant isolation |
| **Stack** | TypeScript · Node.js · Express · Next.js · React · PostgreSQL · Redis · BullMQ · MinIO · Electron · Expo · Docker |

🔗 [ims.techshan.app](https://ims.techshan.app)

<!-- GITHUB_TRAFFIC_START -->

## Public GitHub repository traffic

Aggregated traffic for my public repositories, collected automatically from GitHub's official Traffic API.

| Monitoring summary | Value |
|---|---:|
| Public repositories verified | 11 |
| Repositories updated this run | 11/11 |
| Tracked view events | **215** |
| Tracked clone events | **16,804** |
| 14-day view events (updated repositories) | 162 |
| 14-day clone events (updated repositories) | 16,037 |
| Tracking began | 2026-11-19 |
| Last successful collection run | 2026-12-22 04:20 UTC |

| Public repository | Tracked views | Tracked clones | Latest 14-day views (unique) | Latest 14-day clones (unique) | Sampled (UTC) |
|---|---:|---:|---:|---:|---:|
| [raushan2015](https://github.com/raushan2015/raushan2015) | 38 | 492 | 21 (2) | 302 (105) | 2026-12-22 |
| [FounderOS-DEMO](https://github.com/raushan2015/FounderOS-DEMO) | 7 | 73 | 5 (1) | 55 (23) | 2026-12-22 |
| [servix](https://github.com/raushan2015/servix) | 112 | 727 | 112 (15) | 727 (250) | 2026-12-22 |
| [Pocket-Diary](https://github.com/raushan2015/Pocket-Diary) | 8 | 222 | 5 (3) | 39 (24) | 2026-12-22 |
| [rea](https://github.com/raushan2015/rea) | 6 | 11,848 | 6 (2) | 11,847 (7) | 2026-12-22 |
| [mactahoe-ubuntu](https://github.com/raushan2015/mactahoe-ubuntu) | 4 | 62 | 2 (1) | 5 (5) | 2026-12-22 |
| [techshan-home](https://github.com/raushan2015/techshan-home) | 5 | 86 | 1 (1) | 37 (20) | 2026-12-22 |
| [freevideo](https://github.com/raushan2015/freevideo) | 5 | 632 | 2 (1) | 576 (23) | 2026-12-22 |
| [phonebox](https://github.com/raushan2015/phonebox) | 8 | 695 | 2 (1) | 646 (15) | 2026-12-22 |
| [dualboot-switch](https://github.com/raushan2015/dualboot-switch) | 15 | 66 | 2 (2) | 6 (6) | 2026-12-22 |
| [ai-engineering-from-scratch](https://github.com/raushan2015/ai-engineering-from-scratch) | 7 | 1,901 | 4 (1) | 1,797 (489) | 2026-12-22 |

*Tracked totals are sums of saved daily events since monitoring began; they are not GitHub lifetime totals. The latest 14-day columns show GitHub's rolling window at the most recent successful collection for each repository. Summary 14-day totals and card totals include only repositories refreshed in this run; stale rows retain their previous sample dates. Unique counts are repository/window-level figures and must not be added across days or repositories to infer distinct people.*

**Data and implementation:** [Historical traffic JSON](data/github-traffic.json) · [Collector source](scripts/collect_github_traffic.py) · [Setup instructions](docs/github-traffic.md)

<!-- GITHUB_TRAFFIC_END -->

## Home lab

TECHSHAN-IMS runs in production on a home lab I built and look after by myself: Linux, Docker, an Nginx reverse proxy with SSL/TLS, Pi-hole for DNS, VPN for remote access, with automated backups and deployments.

```mermaid
flowchart LR
    U([Internet]) --> CF[Cloudflare DNS]
    CF --> R[Router<br/>Port-forward + Firewall]
    V([VPN client]) --> R
    R --> H[Linux host]
    H --> N[Nginx<br/>Reverse proxy + SSL]
    H --> PH[Pi-hole DNS]
    N --> APP[Servix · TECHSHAN-IMS · Plex]
    APP --> DB[(PostgreSQL · Redis · MinIO)]
```

When something breaks I don't guess. I check layer by layer (process → port → DNS → router → ISP), fix it, write down what happened, and automate the fix.

## Education and certifications

| | |
|---|---|
| **Global Information Career Academy** (Japan) | Information Systems · 2025 – 2027 |
| **Tokyo Management College, Global Study Center** (Japan) | Japanese language · 2023 – 2025 |
| **Reliance International Academy** (Nepal) | +2 (Higher Secondary) · 2016 – 2018 |
| **TOEIC 835** · **JLPT N3** | 2024 |

<p align="center">
  <a href="https://techshan.app"><img src="https://img.shields.io/badge/Servix-techshan.app-16a34a?style=flat-square&logo=linux&logoColor=white" alt="Servix" /></a>
  <a href="https://www.raushan7.com.np"><img src="https://img.shields.io/badge/Portfolio-raushan7.com.np-0ea5e9?style=flat-square&logo=googlechrome&logoColor=white" alt="Portfolio" /></a>
  <a href="mailto:mail@raushan7.com.np"><img src="https://img.shields.io/badge/Email-mail%40raushan7.com.np-D14836?style=flat-square&logo=gmail&logoColor=white" alt="Email" /></a>
  <a href="https://www.linkedin.com/in/raushan2015"><img src="https://img.shields.io/badge/LinkedIn-raushan2015-0A66C2?style=flat-square" alt="LinkedIn" /></a>
  <a href="https://instagram.com/raushan.2015"><img src="https://img.shields.io/badge/Instagram-E4405F?style=flat-square&logo=instagram&logoColor=white" alt="Instagram" /></a>
  <a href="https://facebook.com/raushanchy7"><img src="https://img.shields.io/badge/Facebook-1877F2?style=flat-square&logo=facebook&logoColor=white" alt="Facebook" /></a>
</p>
