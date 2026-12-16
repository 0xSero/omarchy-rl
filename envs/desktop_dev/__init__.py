"""Procedural desktop development projects."""

from .audio_media_pipeline_gym import AudioMediaPipelineGymEnv
from .git_history_conflict_lab import GitHistoryConflictLabEnv
from .i18n_packaging_build_gym import I18nPackagingBuildGymEnv
from .terminal_mux_profile_stack import TerminalMuxProfileStackEnv

DESKTOP_DEV_ENVS = (
    GitHistoryConflictLabEnv(),
    TerminalMuxProfileStackEnv(),
    AudioMediaPipelineGymEnv(),
    I18nPackagingBuildGymEnv(),
)
