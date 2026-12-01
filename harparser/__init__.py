"""
    This module implements HAR as per specification version 1.2.
"""
from __future__ import annotations

import math
import numbers
from collections.abc import Iterator, Mapping, MutableMapping
from decimal import Decimal
from json import dumps, loads
from typing import Any, ClassVar, overload
from zlib import compress, decompress


def number(value: Any) -> int | float:
    """
        Typecast for HAR [number] fields (times in milliseconds, sizes, counts).

        Integers stay integers and floats stay floats, so fractional milliseconds
        as emitted by browsers are not truncated. Strings are parsed the same way
        ("12" -> 12, "1.5" -> 1.5, "1e3" -> 1000.0). A Decimal becomes an int if it
        is whole, else a float. NaN and infinity raise ValueError.
    """
    if isinstance(value, str):
        try:
            return int(value)
        except ValueError:
            result = float(value)
    elif isinstance(value, Decimal):
        if value.is_finite() and value == value.to_integral_value():
            return int(value)
        result = float(value)
    elif isinstance(value, numbers.Integral):
        return int(value)
    elif isinstance(value, numbers.Real):
        result = float(value)
    else:
        return int(value)
    if not math.isfinite(result):
        raise ValueError("HAR number must be finite, got %r" % result)
    return result


class HAREncodable(MutableMapping[str, Any]):
    """
        Base class that allows for recursive HAR structures using HAR as map.
    """
    __required__: ClassVar[dict[str, Any]] = {}
    __optional__: ClassVar[dict[str, Any]] = {}
    __required_exclusives__: ClassVar[dict[str, Any]] = {}

    def __init__(self, *args: Mapping[str, Any], **kwargs: Any) -> None:
        """
            Initialize the private dict that is used to actually store the information.
            Fills it with the content given in args/kwargs then checks against
            __required__ for missing mandatory fields.

            Important: If no parameters are given no checks will be done for convenience.
        """
        self.__dict__ = {}

        data: Mapping[str, Any] = kwargs
        if len(args) > 0:
            data = args[0]
        elif len(kwargs) == 0:
            return

        for key, value in data.items():
            self[key] = value

        for key in self.__required__:
            self[key]

        # At least one of the exclusive keys must be present. The spec calls
        # them mutually exclusive, but browsers (Firefox always, Chrome for
        # url-encoded forms) emit postData with both text and params, so having
        # both is accepted.
        exclusives = self.__required_exclusives__
        if exclusives and not any(key in self for key in exclusives):
            raise KeyError("one of %s" % ", ".join(repr(key) for key in exclusives))

    def __setitem__(self, key: str, value: Any) -> None:
        """
            Exposes self.__dict__.__setitem__ with typecasting.

            Typecast any item to the correct type based on key name and position as
            implicitly provided by __required__ and __optional__. If a key is used
            that is not in the specification it will be added without type casting!
            None (JSON null) is stored as is.
        """
        item_type = self.__required__.get(key, self.__optional__.get(key, self.__required_exclusives__.get(key, None)))
        if value is None:
            pass
        elif isinstance(item_type, list):
            value = [HAR[key](v) for v in value]
        elif isinstance(item_type, dict):
            value = HAR[key](value)
        elif callable(item_type):
            value = item_type(value)
        # If it is None or not in the handled cases we would use pass anyway.

        self.__dict__[key] = value

    def __getitem__(self, key: str) -> Any:
        """
            Directly exposes self.__dict__.__getitem__
        """
        return self.__dict__[key]

    def __delitem__(self, key: str) -> None:
        """
            Directly exposes self.__dict__.__delitem__
        """
        del self.__dict__[key]

    def __len__(self) -> int:
        """
            Directly exposes self.__dict__.__len__
        """
        return len(self.__dict__)

    def __iter__(self) -> Iterator[str]:
        """
            Directly exposes self.__dict__.__iter__
        """
        return iter(self.__dict__)

    @overload
    def json(self, json_string: None = None) -> str: ...

    @overload
    def json(self, json_string: str | bytes) -> None: ...

    def json(self, json_string: str | bytes | None = None) -> str | None:
        """
            Convenience method allowing easy dumping to and loading from json.
        """
        if json_string is not None:
            data = loads(json_string)
            # Accept the {"log": {...}} wrapper that json() emits for HAR.log.
            if isinstance(self, HAR.log) and isinstance(data, dict) and list(data) == ["log"]:
                data = data["log"]
            self.__init__(data)  # type: ignore[misc]
            return None
        dump: Any = self
        if isinstance(self, HAR.log):
            dump = {"log": dump}
        return dumps(dump, default=lambda x: dict(x))

    def compress(self) -> bytes:
        """
            Convenience method for compressing the json output.
            Returns zlib compressed, utf-8 encoded json as bytes.
        """
        return compress(self.json().encode("utf-8"))

    def decompress(self, compressed_json_string: bytes) -> None:
        """
            Convenience method for decompressing json input
            (zlib compressed, utf-8 encoded json bytes as returned by compress()).
        """
        self.json(json_string=decompress(compressed_json_string).decode("utf-8"))


class _HAR(MutableMapping[str, type[HAREncodable]]):
    """
        HAR implementation as per specification version 1.2 ()
        This class maps the specification contained in __map__ to dynamic subclasses stored in __classes__.
        It then exposes all of this by implementing MutableMapping, the generated subclasses being its keys.
    """
    __map__: ClassVar[dict[str, dict[str, dict[str, Any]]]] = {
               "log": {"__required__": {"version": str,
                                        "creator": {},
                                        "entries": [], },
                       "__optional__": {"browser": {},
                                        "pages": [],
                                        "comment": str, }},
               "creator": {"__required__": {"name": str,
                                            "version": str, },
                           "__optional__": {"comment": str}, },
               "browser": {"__required__": {"name": str,
                                            "version": str, },
                           "__optional__": {"comment": str}, },
               "pages": {"__required__": {"startedDateTime": str,
                                          "id": str,
                                          "title": str, },
                         "__optional__": {"pageTimings": {},
                                          "comment": str}, },
               "pageTimings": {"__required__": {},
                               "__optional__": {"onContentLoad": number,
                                                "onLoad": number,
                                                "comment": str}, },
               "entries": {"__required__": {"startedDateTime": str,
                                            "time": number,
                                            "request": {},
                                            "response": {},
                                            "cache": {},
                                            "timings": {}, },
                           "__optional__": {"pageref": str,
                                            "serverIPAddress": str,
                                            "connection": str,
                                            "comment": str}, },
               "request": {"__required__": {"method": str,
                                            "url": str,
                                            "httpVersion": str,
                                            "cookies": [],
                                            "headers": [],
                                            "queryString": [],
                                            "headersSize": number,
                                            "bodySize": number, },
                           "__optional__": {"postData": {},
                                            "comment": str}, },
               "response": {"__required__": {"status": number,
                                             "statusText": str,
                                             "httpVersion": str,
                                             "cookies": [],
                                             "headers": [],
                                             "content": {},
                                             "redirectURL": str,
                                             "headersSize": number,
                                             "bodySize": number, },
                            "__optional__": {"comment": str}, },
               "cookies": {"__required__": {"name": str,
                                            "value": str, },
                           "__optional__": {"path": str,
                                            "domain": str,
                                            "expires": str,
                                            "httpOnly": bool,
                                            "secure": bool,
                                            "comment": str}, },
               "headers": {"__required__": {"name": str,
                                            "value": str, },
                           "__optional__": {"comment": str}, },
               "queryString": {"__required__": {"name": str,
                                                "value": str, },
                               "__optional__": {"comment": str}, },
               "postData": {"__required__": {"mimeType": str, },
                            "__required_exclusives__": {"params": [],
                                                        "text": str, },
                            "__optional__": {"comment": str}, },
               "params": {"__required__": {"name": str, },
                          "__optional__": {"value": str,
                                           "fileName": str,
                                           "contentType": str,
                                           "comment": str}, },
               "content": {"__required__": {"size": number,
                                            "mimeType": str, },
                           "__optional__": {"compression": number,
                                            "text": str,
                                            "encoding": str,
                                            "comment": str}, },
               "cache": {"__required__": {},
                         "__optional__": {"beforeRequest": {},
                                          "afterRequest": {},
                                          "comment": str}, },
               "beforeRequest": {"__required__": {"lastAccess": str,
                                                  "eTag": str,
                                                  "hitCount": number, },
                                 "__optional__": {"expires": str,
                                                  "comment": str, }, },
               "afterRequest": {"__required__": {"lastAccess": str,
                                                 "eTag": str,
                                                 "hitCount": number, },
                                "__optional__": {"expires": str,
                                                 "comment": str, }, },
               "timings": {"__required__": {"send": number,
                                            "wait": number,
                                            "receive": number, },
                           "__optional__": {"blocked": number,
                                            "dns": number,
                                            "connect": number,
                                            "ssl": number,
                                            "comment": str, }, }}

    def __init__(self) -> None:
        """
            Exposes the classes mapped from __map__ extending HAREncodable as a
            MutableMapping, dict like object.
        """
        self.__classes__: dict[str, type[HAREncodable]] = {
            name: type(name, (HAREncodable, ), self.__map__[name]) for name in self.__map__}

    def __getattr__(self, item: str) -> type[HAREncodable]:
        """
            Exposes __getitem__ keys as attributes.
        """
        return self[item]

    def __getitem__(self, key: str) -> type[HAREncodable]:
        """
            Directly exposes self.__classes__.__getitem__
        """
        return self.__classes__[key]

    def __setitem__(self, key: str, value: type[HAREncodable]) -> None:
        """
            Directly exposes self.__classes__.__setitem__
        """
        self.__classes__[key] = value

    def __delitem__(self, key: str) -> None:
        """
            Directly exposes self.__classes__.__delitem__
        """
        del self.__classes__[key]

    def __iter__(self) -> Iterator[str]:
        """
            Directly exposes self.__classes__.__iter__
        """
        return iter(self.__classes__)

    def __len__(self) -> int:
        """
            Directly exposes self.__classes__.__len__
        """
        return len(self.__classes__)


# Make an instance of _HAR available as HAR. If required one can
# instantiate another object from _HAR to avoid interference with
# other peoples code.
HAR = _HAR()
