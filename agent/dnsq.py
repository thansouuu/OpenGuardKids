import socket, sys
from dnslib import DNSRecord

port = 10053
for name in sys.argv[1:]:
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.settimeout(5)
    s.sendto(DNSRecord.question(name).pack(), ("127.0.0.1", port))
    r = DNSRecord.parse(s.recvfrom(4096)[0])
    ips = [str(x.rdata) for x in r.rr]
    print(f"{name:35} -> {ips or 'không có bản ghi A'}")
