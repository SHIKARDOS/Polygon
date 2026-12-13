"""Validate POLYGON's run-passport document, without third-party packages."""
import argparse
import json
import re
from datetime import datetime
from pathlib import Path

SCHEMA = Path(__file__).resolve().with_name("schemas") / "run-passport.schema.json"
MAX_BYTES = 128 * 1024


def read_json(path):
    def unique(entries):
        result = {}
        for key, value in entries:
            if key in result:
                raise ValueError(f"duplicate JSON key: {key}")
            result[key] = value
        return result

    def reject_constant(value):
        raise ValueError(f"non-JSON value: {value}")

    with path.open("rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("JSON exceeds the supported 128 KiB size")
    return json.loads(raw, object_pairs_hook=unique, parse_constant=reject_constant)


def shape(value, schema, at="$"):
    """Evaluate only the vocabulary used by the bundled, versioned schema."""
    supported = {"$schema", "title", "description", "type", "required", "properties",
                 "additionalProperties", "const", "enum", "anyOf", "minLength",
                 "maxLength", "pattern", "minimum", "maximum"}
    if set(schema) - supported:
        raise RuntimeError(f"unsupported bundled schema keys at {at}")
    if "anyOf" in schema:
        for candidate in schema["anyOf"]:
            try:
                shape(value, candidate, at)
                return
            except ValueError:
                continue
        raise ValueError(f"{at}: value does not match an allowed shape")
    if "const" in schema and value != schema["const"]:
        raise ValueError(f"{at}: unexpected constant")
    if "enum" in schema and value not in schema["enum"]:
        raise ValueError(f"{at}: value is outside the allowed enum")
    types = {"object": dict, "string": str, "integer": int, "boolean": bool, "null": type(None)}
    kind = schema.get("type")
    if kind is not None and type(value) is not types[kind]:
        raise ValueError(f"{at}: expected {kind}")
    if kind == "object":
        missing = set(schema.get("required", ())) - value.keys()
        fields = schema.get("properties", {})
        extra = set(value) - fields.keys()
        if missing or (extra and not schema.get("additionalProperties", True)):
            raise ValueError(f"{at}: missing {sorted(missing)}, unexpected {sorted(extra)}")
        for key, child in fields.items():
            if key in value:
                shape(value[key], child, f"{at}.{key}")
    if kind == "string":
        if not schema.get("minLength", 0) <= len(value) <= schema.get("maxLength", 2**32):
            raise ValueError(f"{at}: invalid string length")
        if "pattern" in schema and not re.fullmatch(schema["pattern"], value):
            raise ValueError(f"{at}: invalid string format")
    if kind == "integer" and not schema["minimum"] <= value <= schema["maximum"]:
        raise ValueError(f"{at}: integer outside range")


def validate(record):
    shape(record, read_json(SCHEMA))
    try:
        datetime.fromisoformat(record["started_utc"].removesuffix("Z") + "+00:00")
    except ValueError as error:
        raise ValueError("$.started_utc: invalid calendar time") from error

    setup, capture, artifacts = (record[k] for k in ("setup", "capture", "artifacts"))
    cmp, answer = record["comparison"], record["path_result"]["verdict"]
    fmt, point = setup["format"], setup["point"]
    if fmt and fmt["significant_bits"] > fmt["container_bits"]:
        raise ValueError("significant bits exceed container bits")
    if capture["completeness"] == "LOST" and capture["status"] == "VALID":
        raise ValueError("a capture with known loss cannot be VALID")
    if capture["independent_hardware"] and (point != "P3" or setup["kind"] != "DEVICE"):
        raise ValueError("independent hardware applies only to a real P3 capture")

    if answer in {"PASS_SW", "PASS_WIRE", "CRITERION_MET", "FAIL"}:
        needed = "FAIL" if answer == "FAIL" else "PASS"
        if capture["status"] != "VALID" or cmp["verdict"] != needed:
            raise ValueError("a path verdict needs a valid capture and a compatible comparison verdict")
        if setup["kind"] != "DEVICE" or point in {"P0", "UNKNOWN"}:
            raise ValueError("path verdict needs a known device and a known observation point, not a synthetic control")
        if not all((setup["player_build"], setup["device_model"], setup["route"], fmt,
                    capture["method"], artifacts["capture_sha256"], artifacts["comparison_json_sha256"])):
            raise ValueError("path verdict lacks build, route, format, capture method or artifact hashes")
        if (capture["positive_control"], capture["negative_control"]) != ("PASS", "PASS"):
            raise ValueError("path verdict needs both controls to pass")
        if point == "P3" and not (capture["independent_hardware"] and capture["completeness"] == "VERIFIED"
                                  and artifacts["raw_capture_sha256"]):
            raise ValueError("P3 conclusion needs independent hardware, verified completeness and raw-capture hash")

    if answer == "PASS_SW" and point not in {"P1", "P2", "LOOPBACK"}:
        raise ValueError("PASS_SW is restricted to a named software point")
    if answer == "PASS_WIRE" and (point != "P3" or record["protocol"] != "PURE-001"):
        raise ValueError("PASS_WIRE is reserved for P3 with PURE-001")
    if answer == "CRITERION_MET" and record["protocol"] == "PURE-001":
        raise ValueError("use PASS_SW or PASS_WIRE for a supported PURE conclusion")
    if answer in {"PASS_SW", "PASS_WIRE"} and record["protocol"] != "PURE-001":
        raise ValueError("use CRITERION_MET for a non-PURE comparison")
    if answer in {"PASS_SW", "PASS_WIRE", "FAIL"} and record["protocol"] == "PURE-001":
        if cmp["reference"] != "MATCHES_SELECTED_MANIFEST" or not artifacts["reference_sha256"]:
            raise ValueError("a PURE path verdict requires a manifest-checked reference and its hash")
    if answer in {"CRITERION_MET", "FAIL"} and record["protocol"] == "JOINT-001":
        if cmp["reference"] != "HASH_CHECKED" or not artifacts["reference_sha256"]:
            raise ValueError("a JOINT path verdict requires a hash-checked independent reference")


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("passport", type=Path, help="run-passport JSON file")
    args = cli.parse_args(argv)
    try:
        record = read_json(args.passport)
        validate(record)
    except (OSError, ValueError, RecursionError) as error:
        print(json.dumps({"validation": "INVALID", "reason": str(error)}))
        return 2
    print(json.dumps({"validation": "VALID", "run_id": record["run_id"],
                      "scope": "document consistency only; physical evidence is not verified"}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
