# Scope of the public release

The public checkout provides code, configuration, aggregate evidence and audit records. It omits earlier manuscripts, author notes, publisher PDFs and text extracts, flight tracks, map-linked diagnostic files and individual prediction tables. The code and data have separate [terms of use](../DATA_STATEMENT.md).

## Material retained in controlled storage

| Prior files | Contents excluded from this release |
|---|---|
| 11 candidate tables | Prior coordinates, tile bounds and identifiers |
| 16 outcome tables | Prior and predicted coordinates, offsets and tile identifiers |
| 1 split table | Latitude and longitude |
| 38 diagnostic files | Winning tile and raster identifiers |
| 12 manifests | Per-frame annotations, dates, heights and orientation |
| 3 articles and 3 extracts | Third-party material |
| 81 manuscript paths | Earlier Word and PDF files, rendered pages and manuscript text |
| 4 graphics | Flight tracks |
| 18 CSV files | Individual photos linked through filenames |
| 3 related files | Delivery notes, manuscript tables and a sample issue log |

Counts refer to paths in earlier snapshots. Duplicate files can share a digest. Replacing coordinates alone cannot remove all ways of linking observations to images. The project therefore withholds these tables in full. The [original replay registry](../reports/p3/reproduction.csv) still identifies historical inputs by their original hashes.

A small number of historical scripts, control definitions and exclusion lists refer to Chinese development filenames. These include previously identified disputed images. The reports retain rounded group centres, aggregate counts and relative distances, public Swiss survey control examples and map coverage metadata. The release does not give per-image reference positions or private Swiss attempt identifiers. The two producer receipts under `results/` supply checksums for the historical model and feature contracts. Private pilot keys remain necessary for controlled replay.

## Checks on staged files and accessible history

Run these checks from a complete checkout of the public repository.

```sh
python3 -B research/check_distribution.py
python3 -B research/check_distribution.py --history
```

The first command reads the Git index, including staged file bytes. It checks file types, selected private paths, names of third-party papers, location and identifier fields in JSON and CSV, and the SHA-256 digest of each file. The second also checks names, regular file modes, text content and CSV and JSON fields throughout each reachable revision. It scans the reachable file contents against the [149 distinct file digests](withheld.sha256) corresponding to the 190 paths above. A shallow clone cannot complete the historical scan. This historical check identifies exact copies even under a new name. It cannot detect all transformations, new types of personal information or objects outside the inspected references.

The public history is a filtered record. Its revision identifiers differ from those in the preserved study environment. Archived input digests and source revision identifiers in the frozen records describe that earlier environment. Older links, internal paths and private dependencies in historical reports may require controlled access. Follow the [verification instructions](verification.md) for this release. Old clones, forks, saved downloads and cached objects can retain older material.


## Delayed-feedback releases

The feedback and US study folders distribute protocols, source code, checksums and group-level summaries. The US comparison omits several overlapping subsets and fine-grained bounds that could isolate a particular decision. Original images, location records, event ledgers, individual probabilities, decisions and unpublished papers stay outside the repository. The public checks cannot replace a controlled rerun of the original sensor or image data.
