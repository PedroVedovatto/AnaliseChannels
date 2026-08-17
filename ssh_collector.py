import re

import paramiko

TOTAL_RE = re.compile(r"(\d+)\s*total", re.IGNORECASE)


class CollectError(Exception):
    pass


def _run_fs_cli_command(ssh, command):
    full_command = f'fs_cli -q -x "{command}"'
    stdin, stdout, stderr = ssh.exec_command(full_command)
    output = stdout.read().decode(errors="replace")
    err = stderr.read().decode(errors="replace")
    exit_status = stdout.channel.recv_exit_status()

    if exit_status != 0:
        raise CollectError(f"comando '{full_command}' falhou (exit {exit_status}): {err.strip() or output.strip()}")

    match = TOTAL_RE.search(output)
    if not match:
        raise CollectError(f"nao foi possivel extrair o total da saida de '{command}': {output!r}")

    return int(match.group(1))


def collect_calls_and_channels(host, port, user, password, timeout=10):
    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    try:
        ssh.connect(hostname=host, port=port, username=user, password=password, timeout=timeout)
        calls = _run_fs_cli_command(ssh, "show calls")
        channels = _run_fs_cli_command(ssh, "show channels")
        return calls, channels
    finally:
        ssh.close()
