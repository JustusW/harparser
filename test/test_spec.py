import json
from decimal import Decimal
from pathlib import Path

import pytest

from harparser import HAR, number

DATA = Path(__file__).parent / "data"


def load(name):
    return (DATA / name).read_text(encoding="utf-8")


def minimal_entry(**overrides):
    entry = {
        "startedDateTime": "2026-01-01T10:00:00.000Z",
        "time": 1,
        "request": {"method": "GET", "url": "https://example.com/", "httpVersion": "HTTP/1.1",
                    "cookies": [], "headers": [], "queryString": [], "headersSize": -1, "bodySize": 0},
        "response": {"status": 200, "statusText": "OK", "httpVersion": "HTTP/1.1", "cookies": [],
                     "headers": [], "content": {"size": 0, "mimeType": "text/plain"},
                     "redirectURL": "", "headersSize": -1, "bodySize": 0},
        "cache": {},
        "timings": {"send": 0, "wait": 0, "receive": 0},
    }
    entry.update(overrides)
    return entry


def minimal_log(**overrides):
    log = {"version": "1.2", "creator": {"name": "test", "version": "1"}, "entries": [minimal_entry()]}
    log.update(overrides)
    return log


@pytest.mark.parametrize("name", ["chrome.har", "firefox.har"])
def test_browser_har_round_trip(name):
    source = load(name)

    har = HAR.log()
    har.json(source)

    assert isinstance(har["entries"][0], HAR.entries)
    assert isinstance(har["entries"][0]["timings"], HAR.timings)
    assert json.loads(har.json()) == json.loads(source)

    again = HAR.log()
    again.json(har.json())
    assert again.json() == har.json()


@pytest.mark.parametrize("name", ["chrome.har", "firefox.har"])
def test_browser_har_compress_round_trip(name):
    har = HAR.log()
    har.json(load(name))

    restored = HAR.log()
    restored.decompress(har.compress())

    assert restored.json() == har.json()


def test_float_timings_are_not_truncated():
    timings = HAR.timings({"send": 0.123, "wait": 45.678, "receive": 1.5})

    assert dict(timings) == {"send": 0.123, "wait": 45.678, "receive": 1.5}


def test_int_numbers_stay_int():
    timings = HAR.timings({"send": 1, "wait": 2, "receive": -1})

    assert all(type(v) is int for v in timings.values())


def test_numeric_strings_are_parsed():
    timings = HAR.timings({"send": "1", "wait": "2.5", "receive": "-1"})

    assert dict(timings) == {"send": 1, "wait": 2.5, "receive": -1}


def test_float_fields_across_objects():
    har = HAR.log()
    har.json(load("chrome.har"))
    entry = har["entries"][0]

    assert entry["time"] == 120.71299999952316
    assert har["pages"][0]["pageTimings"]["onLoad"] == 593.334
    assert entry["timings"]["blocked"] == 2.0559999990463257


def test_custom_underscore_fields_kept_untouched():
    har = HAR.log()
    har.json(load("chrome.har"))
    entry = har["entries"][1]

    assert entry["_resourceType"] == "xhr"
    assert entry["_initiator"] == {"type": "script", "stack": {"callFrames": [
        {"functionName": "send", "url": "https://example.com/app.js", "lineNumber": 1, "columnNumber": 2}]}}
    assert type(entry["_initiator"]) is dict
    assert entry["response"]["_error"] is None
    assert har["entries"][0]["timings"]["_blocked_queueing"] == 1.3049999997019768


def test_pages_optional():
    log = HAR.log(minimal_log())

    assert "pages" not in log
    assert json.loads(log.json())["log"]["entries"][0]["time"] == 1


def test_content_encoding():
    content = HAR.content({"size": 4, "mimeType": "text/plain", "text": "dGVzdA==", "encoding": "base64"})

    assert content["encoding"] == "base64"


def test_cache_null_entries():
    cache = HAR.cache({"beforeRequest": None, "afterRequest": None})

    assert cache["beforeRequest"] is None
    assert json.loads(HAR.entries(minimal_entry(cache=dict(cache))).json())["cache"] == {
        "beforeRequest": None, "afterRequest": None}


@pytest.mark.parametrize("key", ["version", "creator", "entries"])
def test_missing_required_log_field(key):
    data = minimal_log()
    del data[key]

    with pytest.raises(KeyError):
        HAR.log(data)


@pytest.mark.parametrize("key", ["send", "wait", "receive"])
def test_missing_required_timing(key):
    data = {"send": 0, "wait": 0, "receive": 0}
    del data[key]

    with pytest.raises(KeyError):
        HAR.timings(data)


def test_missing_required_nested_field():
    entry = minimal_entry()
    del entry["request"]["url"]

    with pytest.raises(KeyError):
        HAR.log(minimal_log(entries=[entry]))


def test_empty_constructor_skips_checks():
    assert len(HAR.log()) == 0


def test_post_data_text_only():
    post = HAR.postData({"mimeType": "text/plain", "text": "hello"})

    assert post["text"] == "hello"


def test_post_data_params_only():
    post = HAR.postData({"mimeType": "application/x-www-form-urlencoded", "params": [{"name": "a", "value": "1"}]})

    assert isinstance(post["params"][0], HAR.params)


def test_post_data_needs_text_or_params():
    with pytest.raises(KeyError):
        HAR.postData({"mimeType": "text/plain"})


def test_post_data_with_text_and_params_is_accepted():
    # Spec: mutually exclusive. Firefox and Chrome emit both, so both load.
    post = HAR.postData({"mimeType": "application/x-www-form-urlencoded", "text": "a=1",
                         "params": [{"name": "a", "value": "1"}]})

    assert post["text"] == "a=1"
    assert post["params"][0]["name"] == "a"


@pytest.mark.parametrize("value, expected", [
    (Decimal("12"), 12), (Decimal("5.0"), 5), (Decimal("1.5"), 1.5), (Decimal("-1"), -1),
    (True, 1), (False, 0), ("1e3", 1000.0), ("200.0", 200.0), (-1, -1), (1.0, 1.0),
    (10 ** 400, 10 ** 400), ("9" * 400, int("9" * 400)),
])
def test_number(value, expected):
    result = number(value)

    assert result == expected
    assert type(result) is type(expected)


@pytest.mark.parametrize("value", [
    "", "abc", float("nan"), float("inf"), float("-inf"), "nan", "inf", "-inf", "1e400",
    Decimal("NaN"), Decimal("Infinity"),
])
def test_number_rejects_non_numbers_and_non_finite(value):
    with pytest.raises(ValueError):
        number(value)


def test_required_key_present_but_null_passes():
    # Documented: null is stored as None and not validated, even for required keys.
    timings = HAR.timings({"send": None, "wait": 0, "receive": 0})

    assert timings["send"] is None
