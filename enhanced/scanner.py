"""Authorized loopback-only TCP checks for a local teaching lab."""
import socket
import ipaddress

def scan(host, start, end):
    ip = ipaddress.ip_address(host)
    if ip.version != 4 or not ip.is_loopback:
        raise ValueError('Only IPv4 loopback targets are permitted')
    if not 1 <= start <= end <= 65535 or end-start >= 128:
        raise ValueError('Choose a valid range of at most 128 ports')
    results = []
    for port in range(start, end+1):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.settimeout(.5)
            try:
                status = 'open' if sock.connect_ex((str(ip), port)) == 0 else 'closed_or_filtered'
            except OSError:
                status = 'unknown'
        results.append((str(ip), port, status))
    return results
