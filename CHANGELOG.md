# Changelog

## 0.5.1 (2026-12-02)

- README: the "equivalent to" examples now unwrap the `{"log": ...}` object (`loads(...)["log"]`), so they work on real browser HAR files.
- First release through the GitHub trusted-publishing workflow.

## 0.5.0 (2026-12-02)

Works on Python 3.10 to 3.15. Changes compared with 0.4.1.

### Behaviour changes (HAR 1.2 conformance)

- **Numbers are no longer truncated.** Every `[number]` field of the spec used `int()`, so
  fractional milliseconds from browsers were cut off (`send: 0.123` became `0`,
  `wait: 45.678` became `45`). They now use the new `harparser.number` cast: ints stay ints,
  floats stay floats, numeric strings are parsed (`"12"` -> `12`, `"1.5"` -> `1.5`).
  - Whole-number floats stay floats: `5.0` loads as `5.0`, not `5`, and JSON output changes
    from `5` to `5.0`.
  - Numeric strings such as `"1e3"` and `"200.0"` now parse (0.4.1 raised `ValueError`).
  - A `Decimal` becomes an int when whole, else a float.
  - NaN and infinity raise `ValueError` (0.4.1 rejected them too, through `int()`: `ValueError` for NaN, `OverflowError` for infinity).

  Affected fields:
  - `entries.time`
  - `timings.blocked`, `dns`, `connect`, `send`, `wait`, `receive`, `ssl`
  - `pageTimings.onContentLoad`, `onLoad`
  - `request.headersSize`, `bodySize`; `response.status`, `headersSize`, `bodySize`
  - `content.size`, `compression`
  - `beforeRequest.hitCount`, `afterRequest.hitCount`
- **`content.encoding`** (string, optional) added to the map. It used to pass through
  without a type.
- **JSON `null` is kept as `None`.** Before, a null string field became the string
  `"None"` and a null object (`cache.beforeRequest: null`, used in the spec's own example)
  raised `AttributeError`. A null value is not validated, so a required key that is present
  but `null` passes.
- **Any callable in a custom `__required__`/`__optional__` map is applied** to the value
  (0.4.1 applied only plain types such as `str` or `int`).
- **`postData` with both `text` and `params` is accepted.** One of the two is still required
  (`KeyError` otherwise). The spec calls them mutually exclusive, but Firefox always and
  Chrome for url-encoded forms write both, and 0.4.1 raised `Exception` on such files.
  `HAREncodable.__required_exclusives__` now defaults to `{}` on the base class.
- Checked against the spec and left as they were: `pages.pageTimings` stays optional (the
  spec lists it without "optional", but requiring it would reject files 0.4.1 loaded);
  custom `_fields` are still stored untouched.

### Error type

- A missing `text`/`params` in `postData` raises `KeyError("one of 'params', 'text'")`
  (0.4.1 raised `KeyError('params')`); still a `KeyError`.

### Packaging

- `harparser.py` became the package `harparser/` (`harparser/__init__.py` plus `py.typed`).
  `import harparser`, `from harparser import HAR, _HAR, HAREncodable` are unchanged.
- Build backend: hatchling (was setuptools). `requires-python = ">=3.10"`, classifiers,
  SPDX license `MIT`.
- `README` renamed to `README.md`.
- Type hints on the public API; `mypy --strict` clean.

### Project

- Tests moved to pytest (`test/test_log.py` still runs under `unittest`), with synthetic
  Chrome and Firefox HAR files.
- GitHub Actions: tests on ubuntu and windows for Python 3.10 to 3.15; publishing to PyPI
  through trusted publishing when a GitHub release is published.

## 0.4.1 (2026-12-01)

- Imports on Python 3.10 and newer: `MutableMapping` comes from `collections.abc` (PR #9).
- `compress()` returns bytes and `decompress()` takes bytes (UTF-8 json, zlib compressed)
  on Python 3 (PR #10).
- `json()` accepts the `{"log": ...}` wrapper that it writes itself (PR #10).
- Packaging through `pyproject.toml` (PR #10).

## 0.4 (2018-03-15)

Python 3 compatibility fix (`iteritems` -> `items`, PR #6).

## 0.3 (2018-01-15)

`postData` `text`/`params` handled as exclusive keys (issue #4).

## 0.2 (2015-04-23)

`HAR.log` json wrapper recognised for derived classes; first tests.

## 0.1 (2014-11-15)

First release.
