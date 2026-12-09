#!/usr/bin/env python3
"""Merge Network as Code YAML files into one JSON document on stdout.

Usage: merge_yaml.py <dir-or-file> [<dir-or-file> ...]

Files are read in sorted order. Dicts merge recursively. Lists are joined, and list items that
have the same `name` are merged together. This approximates how data split across *.nac.yaml
files is combined; it does NOT resolve templates, variables or inheritance. Custom YAML tags such
as !env are kept as plain text and never resolved. Requires PyYAML.
"""
import json
import pathlib
import sys

import yaml


class Loader(yaml.SafeLoader):
    pass


def _custom_tag(loader, suffix, node):
    if isinstance(node, yaml.ScalarNode):
        return f"!{suffix} {loader.construct_scalar(node)}"
    return None


Loader.add_multi_constructor("!", _custom_tag)


def merge(a, b):
    if isinstance(a, dict) and isinstance(b, dict):
        out = dict(a)
        for key, value in b.items():
            out[key] = merge(out[key], value) if key in out else value
        return out
    if isinstance(a, list) and isinstance(b, list):
        out = list(a)
        for item in b:
            if isinstance(item, dict) and "name" in item:
                for i, existing in enumerate(out):
                    if isinstance(existing, dict) and existing.get("name") == item["name"]:
                        out[i] = merge(existing, item)
                        break
                else:
                    out.append(item)
            else:
                out.append(item)
        return out
    return b


def yaml_files(paths):
    for p in paths:
        path = pathlib.Path(p)
        if path.is_dir():
            yield from sorted(f for f in path.rglob("*") if f.suffix in (".yaml", ".yml"))
        else:
            yield path


def main(paths):
    merged = {}
    for f in yaml_files(paths):
        with open(f) as fh:
            for doc in yaml.load_all(fh, Loader=Loader):
                if doc:
                    merged = merge(merged, doc)
    json.dump(merged, sys.stdout, indent=2, default=str)
    sys.stdout.write("\n")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    main(sys.argv[1:])
