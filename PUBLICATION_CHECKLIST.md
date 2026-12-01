# Release checklist

- [x] Standalone stock-to-final patcher added for one verified firmware-volume hash.
- [x] 15-inch and 17-inch exact original reference images reproduce expected final reference images byte-for-byte in offline tests.
- [x] Documentation specifies native UEFI, functional reprogrammed gMux and excludes physically bypassed gMux.
- [x] Credits to LogON, m0bil, protocold.
- [ ] Verify the permanent SPI-flashed firmware on both target boards separately; the user's display/brightness tests do not automatically establish the exact final ROM was flashed.
- [ ] Verify exact upstream m0bil source revision and license notices prior to public release.
- [ ] Independent reproduction on a clean user-owned ROM of the matching revision, with recovery procedure.
- [ ] Confirm whether ROM hashes differ across Apple firmware updates; fail closed on unsupported versions.
- [ ] Publish with example logs free of serial numbers, NVRAM and hardware identifiers.
