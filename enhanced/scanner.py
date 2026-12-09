
"""Authorized loopback-only TCP checks for a local teaching lab."""

import ipaddress
import socket

# Scanner configuration
MAX_PORTS = 128
CONNECTION_TIMEOUT = 0.5


def validate_target(host: str) -> str:
    """Validate and normalize an authorized IPv4 loopback address."""
    ip = ipaddress.ip_address(host)

    if ip.version != 4 or not ip.is_loopback:
        raise ValueError(
            "Only IPv4 loopback targets are permitted"
        )

    return str(ip)


def validate_port_range(start: int, end: int) -> None:
    """Validate port boundaries and maximum scan size."""
    if type(start) is not int or type(end) is not int:
        raise ValueError("Port numbers must be integers")

    if not 1 <= start <= end <= 65535:
        raise ValueError("Choose a valid port range")

    if end - start + 1 > MAX_PORTS:
        raise ValueError(
            f"Choose a range of at most {MAX_PORTS} ports"
        )


def check_port(host: str, port: int) -> str:
    """Check the TCP connection status of one authorized port."""
    host = validate_target(host)
    validate_port_range(port, port)

    try:
        with socket.socket(
            socket.AF_INET, socket.SOCK_STREAM
        ) as sock:
            sock.settimeout(CONNECTION_TIMEOUT)
            result = sock.connect_ex((host, port))

            if result == 0:
                return "open"

            return "closed_or_filtered"

    except OSError:
        return "unknown"


def scan(
    host: str,
    start: int,
    end: int
) -> list[tuple[str, int, str]]:
    """Scan an authorized target and return port observations."""
    host = validate_target(host)
    validate_port_range(start, end)

    results = []

    for port in range(start, end + 1):
        status = check_port(host, port)
        results.append((host, port, status))

    return results
