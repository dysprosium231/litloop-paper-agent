---
title: Downloads & Campus Networks
description: Multi-route download cascade, 15-site academic route benchmark, WebVPN / CARSI / EZProxy, and proxy bypass rules.
order: 4
lang: en
slugName: downloads-and-campus
---

## Multi-Route Download Cascade

LitLoop prefers the published Version of Record over preprints (preprints are held while other routes run and marked `_preprint` if no published PDF is found):

1. **Open Access & API Fast Lane**: OpenAlex, Unpaywall, Semantic Scholar, PMC / EuropePMC, CORE, arXiv, MDPI CDN, SciOpen, and configured Elsevier / Springer TDM APIs.
2. **Publisher Website**: direct access on campus IP or authenticated browser sessions.
3. **Institutional Routes**: configured WebVPN, CARSI (Shibboleth), or EZProxy.

Whenever a publisher asks for institutional login or human verification, LitLoop opens the page in your browser and shows an amber prompt until you finish. **LitLoop stores no passwords and does not bypass captchas.**

## 15-Site Academic Route Benchmark

Mixing campus academic gateways with personal proxies often breaks institutional IP recognition on subscription publishers while public repositories still benefit from proxies. Under **Settings → Network**, run the **Academic Route Benchmark** to measure direct vs. proxy latency across 15 common sites and apply `host_proxy_hosts` recommendations while keeping campus-sensitive publishers on direct connections.

Browse the built-in university list on the [Supported Universities page](/en/schools). Unlisted universities can still be configured manually or accessed via CARSI / EZProxy.
