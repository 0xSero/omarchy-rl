from .backup_snapshot_integrity import BackupSnapshotIntegrityEnv
from .container_compose_sandbox import ContainerComposeSandboxEnv
from .nftables_firewall_policy import NftablesFirewallPolicyEnv
from .ssh_tls_hardening_stack import SshTlsHardeningStackEnv

SECURITY_NET_ENVS = [
    NftablesFirewallPolicyEnv(), SshTlsHardeningStackEnv(),
    ContainerComposeSandboxEnv(), BackupSnapshotIntegrityEnv(),
]
