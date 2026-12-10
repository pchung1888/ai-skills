# Ask like an expert: moving an ASP Classic app to .NET

## Bottom line

Goal: move a live ASP Classic app to .NET without a big-bang cutover. Field: software
modernization (a migration architect).

Term check: you said "port". Experts call a page-by-page move the strangler fig pattern.
Status check: ASP Classic is legacy but still ships in IIS (INFERRED, see appendix).
Counter-option: YARP as the routing layer in front of both apps.
Missing blind spots: shared session across old and new; rollback per page.

Expert answers: start from the IIS logs and page inventory; route with YARP; test each moved
page against the old one with the same requests; a second reviewer signs off each cutover.

```text
Plan a strangler fig migration of an ASP Classic app to ASP.NET Core. Use YARP as the
routing layer. Start from the IIS request logs to rank pages by traffic. For each page:
move it, replay the same requests against old and new, and keep a per-page rollback.
Explain how login and session state are shared during the move.
```

Questions only you can answer:

1. Do pages share Session state? Recommended: assume yes until checked.
2. Is there a deadline for the first page? Recommended: pick the lowest-traffic page first.

## TL;DR

- Ask for a strangler fig migration, not a port.
- Route both apps through YARP.
- Replay real requests to prove each moved page.

Rate it: /personal-ask-like-expert rate <1-5> <note>

## Appendix

The four expert answers in full, the full blind-spot list, the terms, the unverified list and
the sources go here.
