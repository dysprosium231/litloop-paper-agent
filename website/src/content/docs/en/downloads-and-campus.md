---
title: Downloads and campus networks
description: Multi-route download cascade, 15-site academic route benchmark, WebVPN, CARSI, EZProxy, and proxy bypass rules.
order: 4
lang: en
slugName: downloads-and-campus
---

## Multi-route download cascade

LitLoop prefers the published Version of Record over preprints. It holds preprints while remaining routes run, and marks a file `_preprint` only if no published PDF is available:

1. **Open access and API fast lane**: OpenAlex, Unpaywall, Semantic Scholar, PMC, EuropePMC, CORE, arXiv, MDPI CDN, SciOpen, and configured Elsevier or Springer Nature TDM APIs.
2. **Publisher website**: direct access on campus IP or authenticated browser sessions.
3. **Institutional routes**: configured WebVPN, CARSI (Shibboleth), or EZProxy.

Whenever a publisher asks for institutional login or human verification, LitLoop opens the page in your browser and shows an amber prompt until you finish. **LitLoop stores no passwords and does not bypass captchas.**

## 15-site academic route benchmark

Mixing campus academic gateways with personal proxies can break institutional IP recognition on subscription publishers, while public repositories still benefit from proxies. Under **Settings → Network**, run the **Academic route benchmark** to measure direct vs. proxy latency across 15 common sites and apply `host_proxy_hosts` recommendations while keeping campus-sensitive publishers direct.

Browse built-in universities on the [Supported universities page](/en/schools). You can still configure unlisted universities manually or use CARSI or EZProxy.
