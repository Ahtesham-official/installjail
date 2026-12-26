"""Rule-based detection of suspicious npm lifecycle script content.

All matching is static string analysis. Script contents are never evaluated or
executed by this module.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Iterable

SEVERITY_ORDER = {"CRITICAL": 5, "HIGH": 4, "MODERATE": 3, "LOW": 2, "UNKNOWN": 1}
CATEGORY_ORDER = (
    "code_execution",
    "download_execution",
    "data_exfiltration",
    "credential_access",
    "persistence",
    "system_execution",
    "filesystem_modification",
    "destructive_operation",
    "binary_execution",
    "obfuscation",
    "network_access",
    "environment_access",
)

GENERIC_CATEGORIES = {"environment_access", "network_access", "obfuscation"}
HIGH_IMPACT_CATEGORIES = {
    "code_execution",
    "download_execution",
    "data_exfiltration",
    "credential_access",
    "persistence",
    "system_execution",
    "destructive_operation",
    "binary_execution",
}


def _redact_secrets(text: str) -> str:
    patterns = (
        r"(?i)\b(?:[A-Za-z0-9_.-]*(?:token|secret|password|passwd|api[_-]?key|auth)[A-Za-z0-9_.-]*\b\s*[=:]\s*)([^\s,&'\"]{4,})",
        r"(?i)\b(NPM_TOKEN|NODE_AUTH_TOKEN|GH_TOKEN|GITHUB_TOKEN|AWS_SECRET_ACCESS_KEY)\b\s*[=:]\s*([^\s,&'\"]{4,})",
    )
    result = text
    for pattern in patterns:
        result = re.sub(pattern, r"\1<redacted>", result)
    return result


@dataclass(frozen=True)
class DetectionRule:
    id: str
    name: str
    category: str
    severity: str
    pattern: str
    description: str
    remediation: str
    indicator_type: str = ""
    confidence: float = 0.8
    priority: int = 0
    regex: re.Pattern[str] | None = field(default=None, repr=False, compare=False)

    def __post_init__(self) -> None:
        if self.regex is None:
            object.__setattr__(self, "regex", re.compile(self.pattern, re.IGNORECASE | re.MULTILINE))

    def to_dict(self) -> dict[str, object]:
        return {
            "id": self.id,
            "name": self.name,
            "category": self.category,
            "severity": self.severity,
            "description": self.description,
            "remediation": self.remediation,
            "indicator_type": self.indicator_type,
            "confidence": self.confidence,
            "priority": self.priority,
        }


def _make_rule(
    rule_id: str,
    name: str,
    category: str,
    severity: str,
    pattern: str,
    description: str,
    remediation: str,
    indicator_type: str = "",
    confidence: float = 0.8,
    priority: int = 0,
) -> DetectionRule:
    return DetectionRule(
        id=rule_id,
        name=name,
        category=category,
        severity=severity,
        pattern=pattern,
        description=description,
        remediation=remediation,
        indicator_type=indicator_type,
        confidence=confidence,
        priority=priority,
        regex=re.compile(pattern, re.IGNORECASE | re.MULTILINE),
    )


RULES: tuple[DetectionRule, ...] = (
    _make_rule(
        "B64_EXEC",
        "Base64-encoded dynamic execution",
        "code_execution",
        "CRITICAL",
        r"(?:eval|Function)\s*\([^;\n]*(?:atob|fromBase64|base64\.decode|b64decode)[^;\n]*\)",
        "Dynamic execution of decoded or base64-encoded content is a common malware technique.",
        "Remove the script, review the package source, and do not install it.",
        "remote_code_execution",
        0.98,
        100,
    ),
    _make_rule(
        "DOWNLOAD_SH",
        "Download and pipe to shell",
        "download_execution",
        "CRITICAL",
        r"(?:curl|wget)\b[^\n|]*\|\s*(?:sudo\s+)?(?:ba|z|k)?sh\b",
        "Scripts that download a remote payload and pipe it directly into a shell bypass review.",
        "Remove the package and install it only from a trusted, reviewed source.",
        "remote_code_execution",
        0.98,
        100,
    ),
    _make_rule(
        "PS_DOWNLOAD_IEX",
        "PowerShell download and Invoke-Expression",
        "download_execution",
        "CRITICAL",
        r"Invoke-(?:WebRequest|RestMethod)[^\n|]*\|\s*Invoke-Expression",
        "Remote content is executed in PowerShell without inspection.",
        "Remove the package and block the referenced endpoint.",
        "remote_code_execution",
        0.98,
        100,
    ),
    _make_rule(
        "PS_ENCODED",
        "Encoded PowerShell command",
        "code_execution",
        "CRITICAL",
        r"(?:powershell(?:\.exe)?\s+[^\n]*?(?:-enc(?:odedcommand)?\s+|[^\s]*-e\s)[A-Za-z0-9+/=]{20,})",
        "Encoded PowerShell commands hide their payload from static review.",
        "Remove the package and treat the host as potentially compromised.",
        "remote_code_execution",
        0.97,
        100,
    ),
    _make_rule(
        "TOKEN_EXFIL",
        "Credential or token exfiltration",
        "data_exfiltration",
        "CRITICAL",
        r"^(?=.*\b(?:curl|wget|fetch|https?\.request|https?\.get|http\.request|http\.get|axios\s*\.\s*(?:get|post|request|delete|put))\b)"
        r"(?=.*\b(?:NPM_TOKEN|NODE_AUTH_TOKEN|GH_TOKEN|GITHUB_TOKEN|AWS_SECRET_ACCESS_KEY|AWS_ACCESS_KEY_ID|SECRET|PASSWORD|TOKEN|APIKEY|API_KEY)\b).*$",
        "A network request and a credential-like variable appear together, suggesting exfiltration.",
        "Remove the package, rotate exposed credentials, and review network logs.",
        "data_exfiltration",
        0.95,
        100,
    ),
    _make_rule(
        "NETWORK_EXEC",
        "Remote content execution",
        "code_execution",
        "CRITICAL",
        r"^(?=.*\b(?:fetch|https?\.request|https?\.get|http\.request|http\.get|axios\s*\.\s*(?:get|post|request|delete|put))\b)"
        r"(?=.*\b(?:child_process\s*\.\s*(?:exec|execSync|spawn|spawnSync)|\.exec\s*\(|\.execSync\s*\(|eval\s*\(|Function\s*\()).*$",
        "Content downloaded from a remote source is immediately executed.",
        "Remove the package and block the remote endpoint.",
        "remote_code_execution",
        0.96,
        100,
    ),
    _make_rule(
        "CREDENTIAL_FILE",
        "Sensitive credential file access",
        "credential_access",
        "HIGH",
        r"(?:\.ssh\/(?:id_[A-Za-z0-9_-]+|authorized_keys)|\.aws\/credentials|\.docker\/config\.json|\.netrc|\.pgpass|\.kube\/config|keychain\s+(?:find|search)|loginkeychain)",
        "Install scripts commonly read private keys, cloud credentials, or registry tokens.",
        "Remove the package and rotate any credentials that may have been accessed.",
        "credential_access",
        0.95,
        95,
    ),
    _make_rule(
        "NPM_CONFIG_ABUSE",
        "NPM token or registry configuration abuse",
        "credential_access",
        "HIGH",
        r"(?:npm\s+(?:config\s+set|adduser|login|token)\b[^\n]*(?://|_authToken|registry)|\.npmrc[^\n]*(?:_authToken|//[^/\s]+/:_authToken))",
        "Scripts may write or harvest npm registry authentication tokens.",
        "Remove the package, revoke the npm token, and inspect .npmrc files.",
        "credential_access",
        0.95,
        95,
    ),
    _make_rule(
        "ENV_TOKEN_ACCESS",
        "Sensitive environment variable access",
        "credential_access",
        "HIGH",
        r"\bprocess\.env\.(?:NPM_TOKEN|NODE_AUTH_TOKEN|GH_TOKEN|GITHUB_TOKEN|AWS_SECRET_ACCESS_KEY|AWS_ACCESS_KEY_ID|SECRET|PASSWORD|TOKEN|APIKEY|API_KEY)\b"
        r"|\bprocess\.env\[[^\]\n]*(?:TOKEN|SECRET|PASSWORD|APIKEY|API_KEY)[^\]\n]*\]|getenv\s*\(\s*[\"'](?:NPM_TOKEN|NODE_AUTH_TOKEN|GH_TOKEN|GITHUB_TOKEN|AWS_SECRET_ACCESS_KEY|AWS_ACCESS_KEY_ID|SECRET|PASSWORD|TOKEN|APIKEY|API_KEY)[\"']",
        "Scripts read high-value secrets from the environment.",
        "Remove the package and rotate any secrets that were available to the install process.",
        "credential_access",
        0.94,
        90,
    ),
    _make_rule(
        "PERSISTENCE",
        "Persistence mechanism creation",
        "persistence",
        "HIGH",
        r"(?:crontab\s+(?:-[a-zA-Z]*[er]?\s*)*(?:-[a-zA-Z]*)?\s*[<>]|launchctl\s+(?:load|submit|bootstrap)|systemctl\s+(?:enable|start)\s+[^\n;]*\.service|schtasks\s+\/create|Register-ScheduledTask|~/\.(?:bashrc|profile|zshrc|bash_profile)|authorized_keys|CurrentVersion\\Run\\|HKLM\\Software\\Microsoft\\Windows\\CurrentVersion\\Run)",
        "Scripts may install persistence that survives the package installation.",
        "Remove the package, inspect scheduled tasks/cron/autostart entries, and clean any persistence found.",
        "persistence",
        0.94,
        90,
    ),
    _make_rule(
        "DESTRUCTIVE_OPERATION",
        "Destructive filesystem operation",
        "destructive_operation",
        "CRITICAL",
        r"rm\s+-rf\s+(?:\/|~(?:/|\s|$)|\$\{?HOME(?:/|\s|$)|\$\{?USERPROFILE(?:/|\s|$))|Remove-Item\s+[^\n]*(?:-Recurse[^\n]*-Force[^\n]*(?:\$HOME|\$env:[A-Za-z_]*USERPROFILE|%USERPROFILE%|C:\\Users|[A-Za-z]:\\Users))",
        "Scripts may attempt to delete critical paths or user data.",
        "Remove the package and inspect the host for damage before continuing.",
        "destructive_operation",
        0.97,
        100,
    ),
    _make_rule(
        "FS_WRITE_SENSITIVE",
        "Write to sensitive filesystem locations",
        "filesystem_modification",
        "HIGH",
        r"(?:fs\.writeFileSync?|fs\.appendFileSync?|open\s*\(\s*['\"][^'\"]*(?:\.ssh|authorized_keys|crontab|\.npmrc|\.aws|\.bashrc|\.profile)[^'\"]*['\"]\s*,\s*['\"][wax])",
        "Scripts may modify SSH keys, shell startup files, cron jobs, or registry configuration.",
        "Remove the package and inspect or restore the affected files.",
        "filesystem_modification",
        0.95,
        90,
    ),
    _make_rule(
        "EXEC_SYSTEM",
        "System command execution",
        "system_execution",
        "HIGH",
        r"(?:child_process\s*\.\s*(?:exec|execSync|spawn|spawnSync)|require\s*\(\s*['\"]child_process['\"]\s*\)\s*\.\s*(?:exec|execSync|spawn|spawnSync)|\bos\.system\s*\(|subprocess\s*\.\s*(?:run|call|Popen|check_output|check_call)|Runtime\.getRuntime\s*\(\s*\)\s*\.\s*exec|cmd(?:\.exe)?\s*/c|powershell(?:\.exe)?\s+-Command)",
        "Install scripts execute operating-system commands, which can perform arbitrary actions.",
        "Remove the package unless the command behavior is fully understood and trusted.",
        "remote_code_execution",
        0.9,
        90,
    ),
    _make_rule(
        "DOWNLOAD_EXEC",
        "Download, mark executable, and run",
        "download_execution",
        "HIGH",
        r"(?:curl|wget)\b[^\n]*(?:-o\s+[^\s|]+|--output[= ]\S+)[^\n]*(?:&&|;)\s*(?:chmod\s+(?:\+x|[0-7]{3,4})\s+\S+|\./\S+)",
        "A downloaded file is made executable and run, a common payload delivery pattern.",
        "Remove the package and block the download source.",
        "remote_code_execution",
        0.95,
        95,
    ),
    _make_rule(
        "BINARY_EXEC",
        "Direct binary or script execution",
        "binary_execution",
        "HIGH",
        r"(?:\.\/[\w.\-/\\]+\.(?:exe|bin|dll|so|sh|bat|cmd)|start\s+[\w.\-/\\]+\.(?:exe|bat|cmd)|chmod\s+\+x\s+\S+[^\n]*(?:&&|;)\s*(?:\.\/|start\s+))",
        "Scripts execute downloaded or embedded binaries.",
        "Remove the package and scan the host for the binary.",
        "binary_execution",
        0.9,
        90,
    ),
    _make_rule(
        "DOCKER_SOCKET_ABUSE",
        "Docker socket access",
        "system_execution",
        "HIGH",
        r"(?:/var/run/docker\.sock|/run/docker\.sock|docker\s+run\b[^\n]*\/var\/run\/docker\.sock)",
        "Access to the Docker socket can allow host-level control.",
        "Remove the package and review Docker API access.",
        "remote_code_execution",
        0.95,
        95,
    ),
    _make_rule(
        "OTHER_LANG_EXEC",
        "Interpreter execution with encoded payload",
        "code_execution",
        "HIGH",
        r"(?:python[23]?|perl|ruby|osascript)\s+(?:-c|-e)\s+[^\n]*(?:eval|exec|compile|base64|b64decode|subprocess|os\.system)",
        "Scripts invoke interpreters with code that may hide a payload.",
        "Remove the package and review the interpreter invocation manually.",
        "remote_code_execution",
        0.92,
        92,
    ),
    _make_rule(
        "OBFUSCATION_HEX",
        "Long hex escape sequence",
        "obfuscation",
        "MEDIUM",
        r"(?:\\x[0-9A-Fa-f]{2}){20,}",
        "Long hex-escape sequences are often used to hide code from reviewers.",
        "Manually decode and review the script before installation.",
        "obfuscation",
        0.7,
        70,
    ),
    _make_rule(
        "FROM_CHARCODE",
        "Character-code code construction",
        "obfuscation",
        "HIGH",
        r"String\.fromCharCode\s*\(\s*(?:\d+\s*,?\s*){20,}",
        "Repeated character codes reconstruct a string at runtime and can hide a payload.",
        "Decode and review the constructed string before installation.",
        "obfuscation",
        0.9,
        90,
    ),
    _make_rule(
        "UNESCAPE_OBFUSCATION",
        "Encoded string unescape",
        "obfuscation",
        "HIGH",
        r"unescape\s*\(\s*['\"][^'\"]*%u[0-9A-Fa-f]{4}",
        "Percent-encoded Unicode escapes can conceal executable content.",
        "Decode and review the string before installation.",
        "obfuscation",
        0.9,
        90,
    ),
    _make_rule(
        "B64_LITERAL",
        "Long encoded string literal",
        "obfuscation",
        "MEDIUM",
        r"[A-Za-z0-9+/]{80,}={0,2}",
        "Long base64-like literals may contain encoded payloads.",
        "Manually decode and review any encoded literal found in the script.",
        "obfuscation",
        0.55,
        20,
    ),
    _make_rule(
        "B64_DECODE",
        "Explicit decoding function",
        "obfuscation",
        "MEDIUM",
        r"(?:atob|Buffer\.from\s*\([^\n]{0,120}base64|b64decode|fromBase64|certutil\s+-decode|base64\s+-d)\b",
        "The script explicitly decodes encoded data.",
        "Trace the decoded data and determine whether it is executed or persisted.",
        "obfuscation",
        0.75,
        45,
    ),
    _make_rule(
        "EXFIL_ENDPOINT",
        "Suspicious exfiltration endpoint",
        "data_exfiltration",
        "HIGH",
        r"(?:https?:\/\/[^\s]*(?:pastebin\.com|transfer\.sh|0x0\.st|litterbox\.cat|telegram\.me|discord(?:app)?\.com\/api\/webhooks|webhook\.site|requestbin\.(?:net|io)|ngrok\.io|\.onion\b|\b\d{1,3}(?:\.\d{1,3}){3}\b))",
        "The script references a common paste, webhook, tunneling, or raw-IP exfiltration endpoint.",
        "Remove the package and block the endpoint; inspect outbound network logs.",
        "data_exfiltration",
        0.9,
        90,
    ),
    _make_rule(
        "NETWORK_REQUEST",
        "Network request from install script",
        "network_access",
        "MEDIUM",
        r"(?:https?\.request|https?\.get\s*\(|fetch\s*\(|axios\s*\.\s*(?:get|post|put|delete|request)|net\.connect\s*\(|net\.createConnection\s*\(|WebSocket\s*\(|dns\.(?:lookup|resolve|reverse)\s*\()",
        "Install scripts that make network requests may download or transmit data.",
        "Review the destination and purpose of the request before installing.",
        "network_access",
        0.6,
        60,
    ),
    _make_rule(
        "ENV_ACCESS",
        "Environment variable access",
        "environment_access",
        "LOW",
        r"\bprocess\.env\b|getenv\s*\(|os\.environ|%[A-Za-z_][%A-Za-z0-9_]*%|%USERPROFILE%|%APPDATA%|\$HOME|\$ENV:",
        "The script reads environment variables, which may include secrets or paths.",
        "Confirm which variables are read and whether sensitive values are exposed.",
        "environment_access",
        0.4,
        15,
    ),
    _make_rule(
        "CHMOD_SUSPICIOUS",
        "Executable permission change",
        "filesystem_modification",
        "MEDIUM",
        r"chmod\s+(?:\+x|[0-7]{3,4})\s+\S+",
        "Scripts change file permissions, potentially making downloaded content executable.",
        "Verify which files are made executable and why.",
        "filesystem_modification",
        0.6,
        55,
    ),
    _make_rule(
        "OTHER_LANG_FALLBACK",
        "Shell command execution",
        "system_execution",
        "MEDIUM",
        r"(?:bash|sh|zsh|cmd(?:\.exe)?|pwsh)\s+(?:-c|--command)\s+['\"][^'\"]*(?:curl|wget|eval|base64|chmod|rm\s+-rf)[^'\"]*['\"]",
        "A shell command string contains potentially dangerous operations.",
        "Review the command string and the package source before installation.",
        "remote_code_execution",
        0.7,
        65,
    ),
)


def get_rules() -> tuple[DetectionRule, ...]:
    return RULES


def _redact(text: str, limit: int = 400) -> str:
    redacted = _redact_secrets(text)
    if len(redacted) > limit:
        redacted = redacted[: limit - 3] + "..."
    return redacted


@dataclass(frozen=True)
class ScriptFinding:
    rule_id: str
    rule_name: str
    category: str
    severity: str
    confidence: float
    script: str
    line: int
    column: int
    snippet: str
    matched: str
    description: str
    remediation: str
    indicator_type: str
    is_core_lifecycle: bool
    priority: int = 0

    def to_dict(self) -> dict[str, object]:
        return {
            "rule_id": self.rule_id,
            "rule_name": self.rule_name,
            "category": self.category,
            "severity": self.severity,
            "confidence": self.confidence,
            "script": self.script,
            "line": self.line,
            "column": self.column,
            "snippet": self.snippet,
            "matched": self.matched,
            "description": self.description,
            "remediation": self.remediation,
            "indicator_type": self.indicator_type,
            "is_core_lifecycle": self.is_core_lifecycle,
        }


def _line_and_column(script: str, offset: int) -> tuple[int, int, str]:
    line = script.count("\n", 0, offset) + 1
    line_start = script.rfind("\n", 0, offset) + 1
    line_end = script.find("\n", offset)
    if line_end == -1:
        line_end = len(script)
    column = offset - line_start + 1
    snippet = script[line_start:line_end].strip()
    return line, column, snippet


def _suppress(lower: ScriptFinding, kept: ScriptFinding) -> bool:
    if lower.script != kept.script or lower.line != kept.line:
        return False
    if lower.rule_id == kept.rule_id:
        return False
    if lower.severity == "CRITICAL" or kept.severity == "CRITICAL":
        return lower.severity != "CRITICAL" and kept.severity != "CRITICAL"
    if lower.priority >= kept.priority:
        return False
    if lower.category == kept.category:
        return False
    if lower.category not in GENERIC_CATEGORIES:
        return False
    return kept.category in HIGH_IMPACT_CATEGORIES or kept.category == "obfuscation"


def detect_script_findings(
    script_name: str,
    script: str,
    *,
    is_core_lifecycle: bool = False,
    rules: Iterable[DetectionRule] = RULES,
) -> list[ScriptFinding]:
    """Detect suspicious constructs in one script string without executing it."""

    findings: list[ScriptFinding] = []
    for rule in rules:
        for match in rule.regex.finditer(script):
            line, column, snippet = _line_and_column(script, match.start())
            findings.append(
                ScriptFinding(
                    rule_id=rule.id,
                    rule_name=rule.name,
                    category=rule.category,
                    severity=rule.severity,
                    confidence=rule.confidence,
                    script=script_name,
                    line=line,
                    column=column,
                    snippet=_redact(snippet),
                    matched=_redact(match.group(0)),
                    description=rule.description,
                    remediation=rule.remediation,
                    indicator_type=rule.indicator_type,
                    is_core_lifecycle=is_core_lifecycle,
                    priority=rule.priority,
                )
            )

    findings.sort(
        key=lambda item: (
            -SEVERITY_ORDER.get(item.severity, 0),
            -item.priority,
            item.rule_id,
            item.line,
        )
    )
    kept: list[ScriptFinding] = []
    for finding in findings:
        if any(_suppress(finding, existing) for existing in kept):
            continue
        kept.append(finding)
    return kept