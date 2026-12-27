# Source records for UAV-VisLoc

**20 December 2026.** I found no independently timed exposure positions,
survey points or camera calibration for the disputed photographs in the
public sources checked. Keep [the development quarantine](../p0/README.md)
and the v1.1 reservation unchanged. This search covered public records and
local archives. Unpublished logs could still exist.

## What changed after v1.1

The [Zenodo version history](https://zenodo.org/api/records/24082148/versions)
leads to a [22 November release](https://zenodo.org/records/24442075)
after [v1.1](https://zenodo.org/records/24082148). The archives for flights
01–21 have different published checksums. The newer release no longer
lists a separate patch. The [new README](https://zenodo.org/records/24442075/files/README.md)
describes image-level metadata, chips and labels generated from coordinates.
It lists no independent flight or control survey.

I checked the 06 ZIP central directory and the first compressed CSV using
[the publisher’s 06 file](https://zenodo.org/api/records/24442075/files/06.zip/content),
byte ranges 860292084–860554227 and 0–65535, respectively. The 44,857-byte
CSV passed its member CRC and was byte-identical to
`updated_v1.1/06/06-UAV-coordinates.csv`. Its SHA-256 was
`64ccb2ceea6167d09584713e7832ee0a39858b3cf4c8fc171f0c30836a92b3ef`.
All 338 query filenames, uncompressed sizes and CRC-32 values matched the
v1.1 directory. This directory comparison does not certify all image bytes.
The release still skips 93–98 and retains the same image-to-row assignments
for 99–184. It supplies no new basis to clear the disputed interval.
No reserved query image or match outcome was opened.

## Other public evidence

- The [authors’ original repository](https://github.com/IntelliSensing/UAV-VisLoc)
  and [technical report](https://arxiv.org/abs/2405.11936) describe the target
  centre. I checked all 11 public issues and their comments. Requests for
  [IMU data](https://github.com/IntelliSensing/UAV-VisLoc/issues/7),
  [camera parameters](https://github.com/IntelliSensing/UAV-VisLoc/issues/8)
  and [hardware details](https://github.com/IntelliSensing/UAV-VisLoc/issues/11)
  contained no matching source record. [The 06 report](https://github.com/IntelliSensing/UAV-VisLoc/issues/10)
  also has no published fix in that thread.
- [The original offset report](https://github.com/IntelliSensing/UAV-VisLoc/issues/5)
  describes visual relabelling on Google Maps. [Edvard Sire’s 04 annotations](https://github.com/EdvardSire/UAV-VisLoc/issues/1)
  are pixel positions on the supplied map. [VistaLoc-Set](https://github.com/Sea-hy/VistaLoc-Set)
  manually matches nearby landmarks using Google Earth. Such annotations
  can check relative image alignment. None supplies a surveyed time-linked
  reference for 06.
- [GeoAnchor](https://github.com/YusufGUNEL/GeoAnchor) assesses track smoothness.
  A straight path can retain a low cross-track scatter when the photograph
  sequence is displaced along the path. This check cannot bound absolute
  centre error.

The [Swiss instrumented flights](https://infoscience.epfl.ch/entities/publication/8ced2343-8bf9-4e8a-a742-84421f5e2aa3)
offer a separate way to evaluate projection and control. Their evidence
cannot validate an earlier flight over another country.
