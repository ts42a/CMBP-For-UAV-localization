# Independent check of the sealed P3 distribution

**Passed on 21 December 2026.** A separate Codex reviewer checked the four files in `output/pdf/P3` on the same Mac. This review sits outside the sealed supplement.

| File | SHA-256 |
|---|---|
| `UAV_Localization_Transfer.docx` | `ae710a908c17966cb4b7c17b5138a42cc43a3dbe285f5b9c5948e3c7b381c481` |
| `UAV_Localization_Transfer.pdf` | `8d08c588230bfc6fa8e8092ec40392793f28b5587b3148a710724c8afb5c7cd0` |
| `UAV_Study_Supplement_dfbbb14f1e55403f.zip` | `dfbbb14f1e55403f5bdf30374373b92e49c9ae772304552fc22a12b5a14dbf68` |
| `SHA256SUMS` | `7db93774447b1192fa2038d1c5b334a823013d4fe7343497fc040b21b05f03a1` |

## Verification

- The three delivery entries and separately supplied ZIP digest matched. An independent reader found 469 unique regular files, including the manifest, with no unsafe paths, links or extra members. All 468 inner digests, 45 P1 entries and 86 P2 entries matched. All 467 disk inputs matched the archive. Repacking a fresh extraction reproduced the ZIP byte for byte.
- Eight publication tests passed. The [public rebuild](reproduce.md) reproduced the five tables, six PNG figures and Word document byte for byte. The Word check matched the recorded third revision, including 266 table cells, six equations and the declaration text. Both document formats linked to the same 19 reference targets. I found no tracked edits, comments or PDF attachments.
- The delivered PDF matched the reviewed PDF byte for byte. I exported the rebuilt Word file separately with bundled LibreOfficeDev and compared all 16 A4 pages using Poppler at 88 dpi. Each page image matched the delivery and the recorded render byte for byte. I inspected every page for clipping, overlap and illegible material and found no blocking defect. Other fonts or renderers can change pagination.

## Limits

The [data statement](../../DATA_STATEMENT.md) and [Swiss procedure](../p1/procedure.md) guided inspection. I found no raw imagery, per-capture coordinates, model weights, private Swiss identifiers or ledgers, credentials or internal editorial note. The named manuscript includes author contact details. Historical files include Chinese development filenames. The supplement also includes rounded group locations and relative case offsets. It is unsuitable for anonymous review.

At review, 258 packaged disk inputs were untracked and four tracked inputs differed from Git revision `6defe7d`. Preserve the sealed archive and separate digest for reconstruction. I did not access restricted study inputs, open reserves, repeat inference or verify the underlying survey truth. These local checks confer no independent timestamp, rights clearance or author approval. Author verification, funding and competing interests remain pending.
