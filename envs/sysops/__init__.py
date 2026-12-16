from .hypr_config_graph import HyprConfigGraphEnv
from .systemd_service_mesh import SystemdServiceMeshEnv
from .xdg_mime_portal_stack import XdgMimePortalStackEnv
from .shell_env_path_recovery import ShellEnvPathRecoveryEnv

SYSOPS_ENVS = [HyprConfigGraphEnv(), SystemdServiceMeshEnv(),
               XdgMimePortalStackEnv(), ShellEnvPathRecoveryEnv()]
