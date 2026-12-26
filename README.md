# uc10-drift-check

Checker and fixture generator for the UC-10 test set (signed evidence that has drifted from the physical world) in [w3c-cg/aikr-trust](https://github.com/w3c-cg/aikr-trust/tree/main/trust/uc10-drift-v0). The fixtures, `expected.json` and the explanation of each case stay there. Only the scripts live here, and that folder's README pins them by commit and checksum.

Python 3.10 or later, standard library only, no network.

```
sha256sum -c SHA256SUMS
python check.py SET                   # expected last line: uc10-drift: 27/27
python check.py SET --negative        # signature-only control: 3/27, exits 1
python check.py SET --same-readings   # every case given one agreeing pair: 25/27, exits 1
python generate.py SET                # rewrites SET/fixtures and SET/SHA256SUMS
```

`SET` is the path to `trust/uc10-drift-v0` in a checkout of aikr-trust.

Contributed under the [W3C 3-clause BSD License](https://www.w3.org/copyright/3-clause-bsd-license-2008/), as test suites in aikr-trust are.
