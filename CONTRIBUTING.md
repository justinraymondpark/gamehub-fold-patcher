# Contributing

Contributions should be narrowly scoped original patch logic, tests, or
documentation. By submitting a change, you confirm that you have the right to
license your contribution under this repository's MIT license.

Never commit or attach GameHub/PC-engine APKs, reconstructed vendor source,
decompiled trees, extracted resources, patched outputs, signing keys,
credentials, app data, saves, screenshots, device identifiers, or unredacted
logs. Do not disguise binaries with another extension or Git LFS. Pull requests
that contain those materials cannot be accepted.

Before opening a pull request, run:

```bash
bash -n build.sh bootstrap.sh
python3 -m compileall -q scripts tests
python3 -m unittest discover -s tests -p 'test_*.py' -v
python3 scripts/check_repository.py
```

New upstream support must add a distinct exact-hash profile and follow
[docs/UPDATING.md](docs/UPDATING.md). Never weaken a hash gate or reuse an old
obfuscated offset without a semantic re-audit. CI must stay source-only and
must not fetch, cache, or upload proprietary inputs or generated APKs.
