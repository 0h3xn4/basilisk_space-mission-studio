#
#  SpaceMissionStudio
#
#  Licensor: 0h3xn4 (https://github.com/0h3xn4)
#
#  Licensed under the EUPL
#
#  SPDX-License-Identifier: EUPL-1.2
#
#  The European Union Public Licence v. 1.2 is in the files LICENSE
#  (English) and LICENSE.de (German) of the SpaceMissionStudio folder and
#  of every package. Third-party components, each under its own licence,
#  are listed in THIRD_PARTY_NOTICES.
#
#
#
#
"""Named parameters and project configuration files (transparency audit,
Phase 3): :mod:`.registry` declares and serves the values, :mod:`.files`
reads and writes the YAML files."""

from types import ModuleType

from . import models, registry


def _declare() -> None:
    """The app's parameters (declared when ``parameters`` is imported) and,
    once, the installed plugins' parameters, rules and models (Phase 6c).
    Each read of a parameter comes here, so the imports are made once."""
    global _plugins
    if _plugins is None:
        from . import parameters as _declared  # noqa: F401 -- declares them on first use
        from .. import plugins

        _plugins = plugins
    _plugins.load()


_plugins: ModuleType | None = None  # set when the app's parameters are declared


# The wiring of the registry and the models lives here, so that neither of them
# imports the other, nor the parameters or the plugins (audit CQ-04). Python runs
# this file before any module of this package.
registry.on_first_use(_declare)
models.bind(registry.value, registry.default)
