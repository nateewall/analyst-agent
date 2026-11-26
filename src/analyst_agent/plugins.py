"""Load a plug-in from an import string, so internal components plug in without edits.

An import string names a callable as ``"package.module:attribute"``. The callable is
called with the settings and returns the component: a chat model, the engines, or a
log sink. Internal packages installed into the environment can then supply any of
them without a change to this repository.
"""

from collections.abc import Callable
from importlib import import_module
from typing import Any


class PluginError(RuntimeError):
    """A configured plug-in could not be loaded."""


def is_import_string(value: str) -> bool:
    return ":" in value and not value.startswith(":") and not value.endswith(":")


def load_object(spec: str) -> Any:
    """Import ``"package.module:attribute"`` and return the attribute."""
    if not is_import_string(spec):
        raise PluginError(f"{spec!r} is not an import string of the form 'package.module:name'")
    module_name, _, attribute = spec.partition(":")
    try:
        module = import_module(module_name)
    except ImportError as error:
        raise PluginError(f"cannot import {module_name!r} for plug-in {spec!r}: {error}") from error
    target: Any = module
    for part in attribute.split("."):
        try:
            target = getattr(target, part)
        except AttributeError:
            raise PluginError(f"{module_name!r} has no attribute {attribute!r}") from None
    return target


def load_factory(spec: str) -> Callable[..., Any]:
    factory = load_object(spec)
    if not callable(factory):
        raise PluginError(f"plug-in {spec!r} is not callable")
    return factory
