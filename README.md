# uc10-drift-check

Checker and fixture generator for the UC-10 test set (signed evidence that has drifted from the physical world) in [w3c-cg/aikr-trust](https://github.com/w3c-cg/aikr-trust/tree/main/trust/uc10-drift-v0). The fixtures, `expected.json` and the explanation of each case stay there. Only the scripts live here, and that folder's README pins them by commit and checksum.

Python 3.10 or later, standard library only, no network.

```
sha256sum -c SHA256SUMS
python check.py SET                   # expected last line: uc10-drift: 35/35
python check.py SET --negative        # signature-only control: 3/35, exits 1
python check.py SET --same-readings   # every case given one agreeing pair: 32/35, exits 1
python generate.py SET                # rewrites SET/fixtures and SET/SHA256SUMS
```

`SET` is the path to `trust/uc10-drift-v0` in a checkout of aikr-trust.

## The 14 of 17 comparison

`compare_17.py` gives the number quoted in the UC-10 text. It compares two encodings: Xinghua Zhao's rows and Staford Titus S.'s 17 AMEP cases. The mapping between them is written by hand in the script. The two input files are not copied here; download them at these commits, and the script checks their SHA-256 before it runs:

- [embodied_drift_check.py](https://github.com/SynomosAI/open-review-bench/blob/201ec6c126f993553e986d8308aae462ddeecb5f/faruk-uc10-20261217/embodied_drift_check.py)
- [expected.json](https://github.com/stafordtituss/amep/blob/8bdc621ca9dc41f266866c45bbf9fd12aabba4f6/interop/uc10-conditional-authority/expected.json)

```
python compare_17.py embodied_drift_check.py expected.json                           # agree 14/17, differ: c01, c14, c15
python compare_17.py embodied_drift_check.py expected.json --without-policy-fields   # agree 12/17, c04 and c07 differ too
```

c04 and c07 match only because the mapping adds two policy fields that neither checker had: acting on an undetermined check in one direction, and a grant that allows release on a failed check.

Contributed under the [W3C 3-clause BSD License](https://www.w3.org/copyright/3-clause-bsd-license-2008/), as test suites in aikr-trust are.
