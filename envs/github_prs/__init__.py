"""PR regressions. Registry discovery registers each class in its defining module."""

from .cli_path_error_triage import CliPathErrorTriage
from .hooks import CompatShim, HardwareMigration
from .scoped_process_env_isolation import ScopedProcessEnvIsolation
from .sysfs_scoped_override import SysfsScopedOverride
from .systemd_user_env_import import SystemdUserEnvImport
from .themes import ThemeFallback, ThemeToml

__all__ = [
    "CliPathErrorTriage",
    "CompatShim",
    "HardwareMigration",
    "ScopedProcessEnvIsolation",
    "SysfsScopedOverride",
    "SystemdUserEnvImport",
    "ThemeFallback",
    "ThemeToml",
]
