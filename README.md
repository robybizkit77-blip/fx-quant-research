# fx-quant-research

## Canonical frontend — Visual Forex 28
Owner-approved baseline, 7 December 2026. Noncommercial research for the owner and three invited friends.

- Library artifact: `FX-Quant-Research_Visual_Forex_28_STAGING.html`, `libfile_7957076b0d0c81918f425fd8595a6f11`.
- Verified exact bytes: 17,009,899; SHA-256 `8bdddc35489f00d00e0d7e91bef7595acb866ee5ba610eb501973db249e9059c`.
- Existing acquisition/validation work: this public repository (visibility changed by owner 9 December 2026). Upstream legacy data engine: `robybizkit77-blip/global-macro-fx-quant`. Its V2 Pages site is NOT the canonical Visual 28 frontend.
- Visual 28 embeds a JSON snapshot containing 1,240 Macro series across 8 currencies, plus rates, FX, OIS, liquidity, cross-asset, banks, briefing, COT and price data. No runtime fetch calls were found in the baseline. Automatic delivery into this frontend is not yet certified.
- Read-only reconciliation dated 2026-12-07: `fx_visual28_full_raw_reconciliation_final(1).json` (`libfile_6353a4d8d1b081919597099b87e261ae`), 565,492 site Macro observations, 204 upstream series screened, 147 exact-overlap, 57 exceptions; no production authorization. The earlier upstream snapshot was older for 69 series. Do not treat this receipt as a fresh comparison after later upstream changes.
- Preserve the approved frontend bytes and longer histories until a staged candidate passes exact identity, units, frequency, overlap, revisions, source rights, historical preservation and UI regression checks. Never replace Visual 28 with legacy V2 or create a parallel site. No additional schedules or paid services. Final graphic refinements only after data automation is stable, per owner direction.
- Next: refresh the upstream-versus-Visual-28 reconciliation and promote only explicitly verified source contracts; preserve all other site series. Publication and access remain separate from technical validation.

## Public repository transition — 9 December 2026

The owner changed repository visibility to public. Repository identity and checkpoint hashes remain pinned. Read-only preflight verifies the canonical locked ZIP and builds the same frontend in temporary runner storage without uploading data or changing the checkpoint. Existing data-bearing jobs in the extended workflow remain gated on FXQ_PUBLIC_DATA_APPROVED=true when public; this is an attestation of verified redistribution rights, not a license check. Scheduled runs retain the existing FXQ_FREE_AUTOMATION gate. Historical private releases, branches, logs, artifacts and datasets may already be visible after the visibility change and require separate review. No Pages deployment is authorized by this preflight.

## Automatic Pages delivery

The Pages workflow listens to completion of the existing acquisition workflow on main. It checks that the current authenticated lock was produced by that exact successful scheduled or manual acquisition run, and that FXQ_PUBLIC_DATA_APPROVED is true. Unchanged checkpoints, preflight-only runs and failed acquisitions leave the published site untouched. The manual owner-confirmed deployment remains available. The weekday 15:15 Europe/Rome acquisition schedule retains its existing cost and rights gates. Neither gate is changed by this commit; the owner's acceptance of risk does not certify third-party rights. Full automatic acquisition, rotation and deployment still require a real end-to-end run.

## Public operational switch

`FXQ_ENABLE_PUBLIC_UPDATES=true` is an explicit repository-owner opt-in for public main persistence, the existing weekday 15:15 Europe/Rome schedule and subsequent Pages deployment. It records operational consent and is not evidence that third-party licenses were cleared. Do not set `FXQ_PUBLIC_DATA_APPROVED` merely to enable operations. Confirm applicable zero-spend budget and stop-usage safeguards before setting the operational switch. The public path is constrained to this public repository and standard Ubuntu runners, with temporary assembly artifact retention reduced to one day. The private schedule keeps its existing separate cost gate. Research diagnostics and shadow/view modes retain their rights gates. Removing the operational variable stops the public schedule. No new schedule, site or paid runner was added. Existing license and secret/history review remains open.
