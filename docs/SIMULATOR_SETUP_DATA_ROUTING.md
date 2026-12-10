# Hosted simulator setup data routing

## User decision

The hosted electrical lane needs the exact authored ngspice version before it
can run simulation cases. A matching installed executable can be used directly;
otherwise setup may build only from the reviewed, digest-pinned public archive.
The probe result must explain why setup selected that fallback.

## Probe route

| Stage                      | Owner                                                                                               | Evidence and meaning                                                                                                                                                                                                                                |
| -------------------------- | --------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Executable lookup          | `simulator_setup.probe_exact_executable`                                                            | `NOT_FOUND` means no executable was located; no command was run.                                                                                                                                                                                    |
| Version command            | `simulator_setup.probe_exact_executable`                                                            | `MATCHED`, `VERSION_MISMATCH`, and `COMMAND_FAILED` retain the command's actual return code and output.                                                                                                                                             |
| Timeout or startup failure | `simulator_setup.probe_exact_executable` and `command_evidence_models.command_evidence_for_timeout` | `TIMED_OUT` retains code 124 and partial streams; `STARTUP_FAILED` retains code 127 and the `OSError` detail.                                                                                                                                       |
| Fallback decision          | `simulator_setup.ensure`                                                                            | Every non-match records a `simulator-probe` `FALLBACK` event before checking build prerequisites or downloading. A match records `PASS` and uses the resolved path.                                                                                 |
| Source build               | `simulator_setup.ensure` and the hosted `SetupLog`                                                  | The selected archive must match the reviewed SHA-256 pin; configure, make, and install commands remain logged by the existing hosted runner. The installed result is probed again and is accepted only when it reports the exact requested version. |

`ExactExecutableProbe` carries the requested version, typed status, candidate
path when lookup succeeded, and optional `CommandEvidence`. The
`exact_executable()` compatibility adapter keeps its former path-or-`None`
contract; hosted setup uses the typed probe directly. The probe confirms the
version string reported by the executable. It does not authenticate the
executable binary.

`HostedLog.command` appends the full `CommandEvidence` as a nested typed record
in `events.jsonl`; its console summary prints only the return code. A later
source build therefore does not erase the reason the installed tool was
rejected, and probe streams are not echoed into the CI console. No electrical
analysis report, CLI/MCP operation, source policy, archive pin, or schema
changed. `tests/test_simulator_setup.py` covers missing tools, wrong versions,
command failures, timeout output, startup errors, and fallback-event contents.
