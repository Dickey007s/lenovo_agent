# FIX20-04b: A Rejection Gate for Verified PPT Transition Slices

## Preregistration

This is a supplemental, non-blind development diagnostic on the same frozen 20-task FIX20-04 panel. It does not modify FIX20-04 files, tools, receipts, or its formal score ledger. FIX20-04 A is the baseline route for every task. Only a task that A globally rejected despite an explicit, supported PPT transition repair may differ. The prepared panel currently binds that condition to `officeval_067`, requirement `pptx.slide.transitions`, selected from A's frozen U001 receipt. There are no model calls and no second proposal: the candidate is generated once by the exact frozen FIX20-04 local `apply` function with the same source file and selected ID.

The comparison is between two gates on that same proposal:

| Gate | Admission rule |
| --- | --- |
| Whole requirement | Require the frozen local adapter's full `verify` to pass and `inspect` to report `met`. |
| Verified slice | Require exact equal known endpoints; a strict reduction in identified known missing/repeated positions; no newly missing position; unknown positions unchanged byte-for-byte; all previously correct slides unchanged; only identified failing slides changed; target slide canonical XML excluding `p:transition` unchanged; and every non-slide ZIP member byte-identical. |

Unknown slides remain unknown. They are neither treated as correct nor used to claim the whole requirement is met. A valid slice may be accepted while the complete PPT requirement remains unverified. If any gate check is uncertain or fails, retain A's original route.

## Fixed Panel and Source

Use task ordering, source hashes, packet hashes, output-contract inventory, and B/C origin from `outputs/officeval-fix20-04-20261125/freeze.json`, its manifest, and the immutable FIX20-04 A receipts. Before preparation, verify the exact frozen adapter hash from the FIX20-04 freeze. Do not inspect or use official grades to select the target, candidate, IDs, or gate rules. Source/task packets and A execution receipts may be read for provenance; the FIX20-04 `formal/` directory is not an input to preparation.

All other 19 task routes remain exactly A, with their A result receipt hashes and complete delivery hash maps recorded in 04b. The only possible new graded artifact is the unique accepted PPT candidate for the preregistered target. The original A receipt remains unchanged and visible.

## Preservation Gate

The gate derives slide order from `ppt/presentation.xml` relationships and reads the actual native transition XML. Supported explicit effects are compared by their flat XML effect signatures. It records known missing/repeated positions separately from unknown positions. The following are mandatory for the slice route:

- first and last slides have known, equal transition signatures before and after, unchanged;
- the set of known missing/repeated interior positions strictly shrinks;
- no new missing or unknown position is introduced;
- every unknown slide part remains byte-identical;
- every previously correct slide part remains byte-identical;
- changed slide parts are a subset of source-identified failing positions;
- canonical slide XML after removing `p:transition` is identical before and after;
- all ZIP members outside slide XML are byte-identical and package inventories are unchanged.

This gate establishes bounded structural progress only. It does not establish playback in Microsoft PowerPoint, semantic correctness of animations, or user value.

## Freeze and Scoring

The policy and acceptance checks are written before candidate generation. Candidate bytes, input hashes, the frozen A receipts, whole-gate result, slice-gate receipt, and exact 04b methods are frozen before scoring. Do not rerun preparation over an existing 04b output.

After the FIX20-04 main formal ledger is complete, score only the unique actual 04b slice candidate with the same designated `outputs/officeval-full-20261123/scorer-venv/Scripts/python.exe` environment and the local official verifier. Never write to FIX20-04 `formal/`. Reuse the existing formal A score receipts for the unchanged 19-task route and the original A target receipt as the whole-gate rejected baseline. A scorer result is evidence about the official metric, not proof that unknown transitions work or that the full instruction was completed.
