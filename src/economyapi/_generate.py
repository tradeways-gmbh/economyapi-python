"""Build a typed client from the OpenAPI operations visible to a single key."""

from __future__ import annotations

import keyword
import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any


def identifier(name: str, *, allow_keyword: bool = False) -> str:
    if not re.fullmatch("[A-Za-z][A-Za-z0-9_]*", name) or (
        not allow_keyword and keyword.iskeyword(name)
    ):
        raise ValueError("Invalid Python identifier in API document")
    return name


HEADER = "# Generated; do not edit.\n"
REFS = "#/components/schemas/"

Json = dict[str, Any]

# What a schema may say beside its type. None of it is checked here: the API checks its answers.
CONSTRAINTS = {
    *("minLength", "maxLength", "pattern", "minItems", "maxItems", "description", "default"),
    *("minimum", "maximum", "exclusiveMinimum", "exclusiveMaximum"),
}
# A resource may have a field `date`, so the type goes by its module.
FORMATS = {"date": "dt.date", "date-time": "Instant", "uri": "str", "uuid": "str"}
NUMBERS = {
    r"^-?(?:0|[1-9]\d*)(?:\.\d+)?$",
    r"^(?:0|[1-9]\d*)$",
    r"^(?:0|-?[1-9]\d*)$",
}
"""The patterns of the API's exact numbers, which it writes as strings."""
MEDIA = {"events": "text/event-stream"}
"""What an answer is where it is no JSON; bytes state their own types."""
OF_KIND = {"kind", "data"}
"""The fields that differ between the kinds of one resource."""


@dataclass
class Class:
    """A class to be written: what it derives from, and each field with its type."""

    name: str
    bases: list[str]
    fields: dict[str, str]

    def __str__(self) -> str:
        lines = [f"    {name}: {kind}" for name, kind in self.fields.items()] or ["    pass"]
        return "\n".join([f"class {self.name}({', '.join(self.bases)}):", *lines])


@dataclass
class ReadEntry:
    """A line of the read registry."""

    name: str
    item: str
    arguments: list[str]

    def __str__(self) -> str:
        return f"{self.name} = Read({', '.join(self.arguments)})"


class Models:
    """Collects a class for every resource and every object inside one."""

    def __init__(self, schemas: Json) -> None:
        self.schemas = schemas
        self.classes: dict[str, Class] = {}

    def resource(self, name: str) -> str:
        identifier(name)
        if name not in self.classes:
            self.classes[name] = Class(name, [], {})  # Its place, should it contain itself.
            self._write(name, self.schemas[name])
        return name

    def _write(self, name: str, schema: Json) -> None:
        if "oneOf" in schema:
            return self._write_kinds(name, schema)
        refuse_unknown(schema, {"type", "properties", "required"}, name)
        required = set(schema.get("required", []))
        fields = {}
        for field, value in schema["properties"].items():
            identifier(field, allow_keyword=True)
            kind = self.type_of(value, name + pascal(field))
            # A field named list shadows the built-in in the class's other annotations.
            if "list" in schema["properties"] and kind.startswith("list["):
                kind = f"builtins.{kind}"
            if field not in required:
                kind = f"{kind.removesuffix(' | None')} | None = None"
            if keyword.iskeyword(field):
                if field not in required:
                    raise ValueError(f"{name}: no rule for the optional field {field}")
                fields[f"{field}_"] = f"{kind} = Field(alias={field!r})"
            else:
                fields[field] = kind
        self._add(Class(name, ["Model"], fields))

    def _write_kinds(self, name: str, schema: Json) -> None:
        """A resource whose `kind` decides what its `data` holds: a base with the fields every kind
        has, which a kind of a later release stays, and a subclass for each kind."""
        refuse_unknown(schema, {"oneOf"}, name)
        branches = {
            branch["$ref"].removeprefix(REFS): self.schemas[branch["$ref"].removeprefix(REFS)]
            for branch in schema["oneOf"]
        }
        first, *others = branches.values()
        shared = first["properties"]
        for branch in branches.values():
            refuse_unknown(branch, {"type", "properties", "required"}, name)
        if any(
            other["properties"].keys() != shared.keys()
            or set(other["required"]) != set(first["required"])
            or any(other["properties"][field] != shared[field] for field in shared.keys() - OF_KIND)
            for other in others
        ) or not OF_KIND <= shared.keys() == set(first["required"]):
            raise ValueError(f"{name}: no rule for kinds that differ in more than their data")
        of_kind = {"kind": "str", "data": "Any"}
        fields = {
            field: of_kind.get(field) or self.type_of(value, name)
            for field, value in shared.items()
        }
        for field in fields:
            identifier(field)
        self._add(Class(name, ["Kind"], fields))
        for branch, own in branches.items():
            identifier(branch)
            data = self.type_of(own["properties"]["data"], f"{branch}Data")
            kind = f"Literal[{own['properties']['kind']['const']!r}]"
            self._add(Class(branch, [name], {"kind": kind, "data": data}))

    def _add(self, written: Class) -> None:
        # Written after the classes it uses.
        self.classes.pop(written.name, None)
        self.classes[written.name] = written

    def type_of(self, schema: Json, name: str) -> str:
        """The Python type of a value; an object inside a resource becomes a class called `name`."""
        if "$ref" in schema:
            return self.resource(schema["$ref"].removeprefix(REFS))
        if "anyOf" in schema:
            refuse_unknown(schema, {"anyOf"}, name)
            branches = [branch for branch in schema["anyOf"] if branch != {"type": "null"}]
            if len(branches) != 1:
                raise ValueError(f"{name}: no rule for a union of {len(branches)} types")
            return f"{self.type_of(branches[0], name)} | None"
        kind = schema.get("type")
        if isinstance(kind, list):
            [inner] = [one for one in kind if one != "null"]
            return f"{self.type_of({**schema, 'type': inner}, name)} | None"
        if kind == "object" and "additionalProperties" in schema:
            refuse_unknown(schema, {"type", "propertyNames", "additionalProperties"}, name)
            return f"dict[str, {self.type_of(schema['additionalProperties'], singular(name))}]"
        if kind == "object":
            if name in self.classes:
                raise ValueError(f"{name}: two objects would have this name")
            self._write(name, schema)
            return name
        refuse_unknown(schema, {"type", "format", "enum", "const", "items"}, name)
        if kind == "array":
            return f"list[{self.type_of(schema['items'], singular(name))}]"
        if kind == "string":
            values = schema.get("enum", [schema["const"]] if "const" in schema else None)
            if values is not None:
                # A value this release does not know is still a string.
                return f"Literal[{', '.join(map(repr, values))}] | str"
            if schema.get("pattern") in NUMBERS:
                return "Decimal"
            return FORMATS[schema["format"]] if "format" in schema else "str"
        if kind == "number" and isinstance(schema.get("const"), int):
            return "int"
        simple = {"integer": "int", "boolean": "bool"}
        if kind not in simple:
            raise ValueError(f"{name}: no rule for the type {kind}")
        return simple[kind]


def refuse_unknown(schema: Json, known: set[str], name: str) -> None:
    if unknown := schema.keys() - known - CONSTRAINTS:
        raise ValueError(f"{name}: no rule for {', '.join(sorted(unknown))}")


def pascal(name: str) -> str:
    return "".join(part.capitalize() for part in name.split("_"))


def singular(name: str) -> str:
    if name.endswith("ies") and not name.endswith("Series"):
        return f"{name[:-3]}y"
    return name if name.endswith("Series") else name.removesuffix("s")


def range_of(operation: Json) -> str | None:
    """The longest range of a read and where one without `to` ends."""
    if (limits := operation.get("x-range")) is None:
        return None
    unit = limits["unit"]
    if unit not in ("date", "instant"):
        raise ValueError(f"{operation['operationId']}: no rule for a range of {unit}s")
    fields = [repr(limits["longest_days"]), repr(unit)]
    if "x-order" in operation and operation["x-order"][0]["descending"]:
        fields.append("newest_first=True")
    if limits["days_ahead"]:
        fields.append(f"days_ahead={limits['days_ahead']!r}")
    return f"Range({', '.join(fields)})"


def file_item(name: str, contents: Json) -> str:
    """What is made of an answer in bytes."""
    return "Binary" if contents.keys() == {"application/octet-stream"} else "File"


def reads_of(
    document: Json, models: Models, bytes_item: Callable[[str, Json], str] = file_item
) -> list[ReadEntry]:
    """Every read of the document; its resources are then in ``models``."""
    entries = []
    for path, methods in document["paths"].items():
        operation = methods["get"]
        name = identifier(operation["operationId"])
        answers = operation["x-answer"]
        if answers not in ("one", "list", "log", "events", "bytes"):
            raise ValueError(f"{name}: no rule for an answer of the kind {answers}")
        # Events are live alone, bytes and a single resource can be; everything else has a past.
        live = not operation["x-takes-as-of"]
        if live != (answers == "events") and not (live and answers in ("one", "bytes")):
            raise ValueError(f"{name}: no rule for this answer with or without as_of")
        contents = operation["responses"]["200"]["content"]
        if answers == "bytes":
            item = bytes_item(name, contents)
        else:
            [(media, content)] = contents.items()
            if media != MEDIA.get(answers, "application/json"):
                raise ValueError(f"{name}: no rule for {answers} as {media}")
            data = content["schema"]
            if answers != "events":
                data = data["properties"]["data"]
            rows = answers in ("list", "log")
            item = f"models.{models.type_of(data['items'] if rows else data, pascal(name))}"
        fields = [repr(path), item]
        if answers in ("list", "log"):
            fields.append(f"max_page={operation['x-page-size']['maximum']!r}")
        if (limits := range_of(operation)) is not None:
            fields.append(f"range={limits}")
        if live:
            fields.append("live=True")
        entries.append(ReadEntry(name.upper(), item, fields))
    return entries


READ_IMPORTS = """from . import models
from economyapi._files import Binary, File
from economyapi._read import Range, Read
"""

MODEL_IMPORTS = '''"""The resources the API answers with."""

from __future__ import annotations

import builtins
import datetime as dt
from decimal import Decimal
from typing import Any, Literal

from pydantic import Field

from economyapi._model import Instant, Kind, Model
'''


def parameter_type(name: str, schema: Json) -> str:
    if schema.get("format") == "date-time":
        return "AsOf"
    if schema.get("format") == "date" or name == "quarter_end_date":
        return "Day"
    if "anyOf" in schema:
        return " | ".join(dict.fromkeys(parameter_type(name, part) for part in schema["anyOf"]))
    return {
        "array": "Many",
        "string": "str",
        "integer": "int",
        "boolean": "bool",
        "number": "float",
    }[schema["type"]]


def method_source(
    method: str, operation: Json, read: ReadEntry, domain: dict[str, ReadEntry], prefix: str
) -> str:
    answer = operation["x-answer"]
    signature = ["self"]
    values = []
    for arg in operation["x-python"]["args"]:
        identifier(arg)
        kind = {"version": "int", "event_id": "int | str"}.get(arg, "str")
        if read.item == "Binary" and kind == "str":
            kind = "int | str"
        signature.append(f"{arg}: {kind}")
        values.append(arg if kind == "str" else f"str({arg})")
    query = []
    for param in operation["parameters"]:
        name = param["name"]
        if param["in"] != "query" or (name == "cursor" and answer == "list"):
            continue
        arg = identifier({"from": "from_", "class": "class_", "limit": "page_size"}.get(name, name))
        kind = parameter_type(name, param["schema"])
        optional = "" if param["required"] else " | None = None"
        query.append(f"{arg}: {kind}{optional}")
        values.append(f"{arg}={arg}")
    if query:
        signature.extend(["*", *query])
    args = [f"reads.{read.name}", *values]
    deferred = answer in ("list", "log", "events")
    if answer == "list":
        result = f"{prefix}Pager[{read.item}]"
        call = "self._transport.rows"
    elif answer in ("one", "bytes"):
        result = read.item
        call = "self._transport.one" if answer == "one" else "self._transport.file"
        if result == "Binary":
            call = "self._transport.binary"
    else:
        if answer == "log":
            call = f"{prefix}UpdateLog"
        elif "cursor=cursor" in values:
            call = f"{prefix}UpdateStream"
        else:
            call = f"{prefix}FeedStream"
            args.insert(0, f"reads.{domain['list'].name}")
        args.insert(0, "self._transport")
        result = f"{call}[{read.item}]"
    asynchronous = bool(prefix) and not deferred
    title = operation["summary"].replace("\u2019", "'")
    return (
        f"    {'async ' if asynchronous else ''}def {method}({', '.join(signature)}) -> {result}:\n"
        f"        {title!r}\n"
        f"        return {'await ' if asynchronous else ''}{call}({', '.join(args)})"
    )


def client_source(
    document: Json, reads: list[ReadEntry], prefix: str, custom: dict[str, str]
) -> str:
    module = "_async" if prefix else "_sync"
    imports = f"""from __future__ import annotations

from economyapi.{module}.client import {prefix}BaseClient, {prefix}Resource
from economyapi.{module}.transport import {prefix}Pager, {prefix}Transport
from economyapi.{module}.updates import (
    {prefix}UpdateLog, {prefix}UpdateStream, {prefix}SeriesFollower
)
from economyapi.{module}.feed import {prefix}FeedStream
from economyapi._files import Binary, File
from economyapi._read import AsOf, Day, Many
from .. import _reads as reads, models
"""
    domains: dict[str, dict[str, ReadEntry]] = {}
    operations = {}
    for path, read in zip(document["paths"].values(), reads, strict=True):
        operation = path["get"]
        domain, method = map(identifier, operation["x-python"]["method"].split("."))
        if method in domains.setdefault(domain, {}):
            raise ValueError("Duplicate method in API document")
        domains[domain][method] = read
        operations[read.name] = operation
    definitions = []
    assignments = []
    for domain, entries in domains.items():
        resource = prefix + pascal(domain) + "Reads"
        if domain in custom:
            imports += f"from .{custom[domain]} import {resource}\n"
        else:
            methods = [
                method_source(method, operations[read.name], read, entries, prefix)
                for method, read in entries.items()
            ]
            if (
                domain == "series"
                and "versions" in entries
                and "list" in domains.get("observations", {})
                and "list" in domains.get("updates", {})
            ):
                rows = domains["observations"]["list"]
                log = domains["updates"]["list"]
                methods.append(f'''    def follow(
        self, series: Many, *, versions: bool = False, from_: Day | None = None,
        cursor: str | None = None, as_of: AsOf | None = None
    ) -> {prefix}SeriesFollower[{rows.item}]:
        """Load the series, then use the cursor to read just what changed."""
        return {prefix}SeriesFollower(self._transport, reads.{log.name}, reads.{rows.name},
            reads.{entries["versions"].name}, series, versions=versions, from_=from_,
            cursor=cursor, as_of=as_of)''')
            definitions.append(f"class {resource}({prefix}Resource):\n" + "\n\n".join(methods))
        assignments.append(f"        self.{domain} = {resource}(transport)")
    definitions.append(
        f"""class {prefix}EconomyApi({prefix}BaseClient):
    __doc__ = {prefix}BaseClient.__doc__

    def _add_reads(self, transport: {prefix}Transport) -> None:
"""
        + "\n".join(assignments)
    )
    return "\n\n\n".join([imports, *definitions]) + "\n"


def render(
    document: Json,
    *,
    custom: dict[str, str] | None = None,
    bytes_item: Callable[[str, Json], str] = file_item,
    extra_imports: str = "",
) -> dict[str, str]:
    """Generate from the reachable schemas only, using fixed file names."""
    models = Models(document["components"]["schemas"])
    reads = reads_of(document, models, bytes_item)
    if not reads:
        raise ValueError("No operations in the API document")
    return {
        "models.py": HEADER
        + "\n\n\n".join([MODEL_IMPORTS, *map(str, models.classes.values())])
        + "\n",
        "_reads.py": HEADER + "\n".join([READ_IMPORTS + extra_imports, *map(str, reads), ""]),
        "_async/resources.py": HEADER + client_source(document, reads, "Async", custom or {}),
        "_sync/resources.py": HEADER + client_source(document, reads, "", custom or {}),
    }
