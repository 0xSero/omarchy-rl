from .ipc_daemon_protocol import IpcDaemonProtocolEnv
from .qml_reactive_component import QmlReactiveComponentEnv
from .restraint_triage_gym import RestraintTriageGymEnv
from .theme_token_compiler import ThemeTokenCompilerEnv

PLUGINS_APPS_ENVS = [
    QmlReactiveComponentEnv(),
    ThemeTokenCompilerEnv(),
    IpcDaemonProtocolEnv(),
    RestraintTriageGymEnv(),
]
